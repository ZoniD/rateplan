"""Beregningsmotoren: fra projektdefinition til rateplan."""

from datetime import date
from decimal import Decimal

from rateplan.domain import (
    DistributionItem,
    Installment,
    Phase,
    ProjectDefinition,
    RatePlan,
    SubConsultant,
)
from rateplan.money import split_by_weights, to_ore


class CalculationError(ValueError):
    """Projektdefinitionen kan ikke omregnes til en gyldig rateplan."""


def add_months(start: date, months: int) -> date:
    """Første dag i måneden `months` måneder efter `start`."""
    index = start.year * 12 + (start.month - 1) + months
    return date(index // 12, index % 12 + 1, 1)


def allocate_distribution(
    phases: tuple[Phase, ...], items: tuple[DistributionItem, ...]
) -> dict[str, Decimal]:
    """Fordel hver fordelingsydelse forholdsmæssigt på sine faser."""
    allocated = {p.name: Decimal("0") for p in phases}
    fees = {p.name: p.fee for p in phases}
    for item in items:
        unknown = [n for n in item.phase_names if n not in fees]
        if unknown:
            raise CalculationError(
                f"'{item.name}' peger på ukendte faser: {unknown}."
                f" Projektets faser er: {list(fees)}"
            )
        weights = [to_ore(fees[n]) for n in item.phase_names]
        if sum(weights) == 0:
            raise CalculationError(f"'{item.name}' kan ikke fordeles på faser uden honorar")
        shares = split_by_weights(item.amount, weights)
        for name, share in zip(item.phase_names, shares, strict=True):
            allocated[name] += share
    return allocated


def calculate_phase_totals(project: ProjectDefinition) -> dict[str, Decimal]:
    """Fasens eget honorar + dens andel af fordelingsydelserne."""
    allocated = allocate_distribution(project.phases, project.distribution_items)
    return {p.name: p.fee + allocated[p.name] for p in project.phases}


def sub_amounts_per_phase(
    sub: SubConsultant, phase_totals: dict[str, Decimal]
) -> dict[str, Decimal]:
    """Underrådgiverens beløb pr. fase (fast beløb eller procentvis fordeling)."""
    if sub.mode == "fixed":
        unknown = [n for n in sub.fixed_amounts if n not in phase_totals]
        if unknown:
            raise CalculationError(
                f"'{sub.name}' peger på ukendte faser: {unknown}."
                f" Projektets faser er: {list(phase_totals)}"
            )
        amounts = {n: sub.fixed_amounts.get(n, Decimal("0")) for n in phase_totals}
    else:
        names = list(phase_totals)
        shares = split_by_weights(sub.total, [to_ore(phase_totals[n]) for n in names])
        amounts = dict(zip(names, shares, strict=True))
    for name, amount in amounts.items():
        if amount > phase_totals[name]:
            raise CalculationError(
                f"'{sub.name}' får {amount} i '{name}', men fasen er kun {phase_totals[name]}"
            )
    return amounts


def build_rate_plan(project: ProjectDefinition) -> RatePlan:
    """Byg hele rateplanen og kontrollér, at den summer til honoraret."""
    if not project.phases:
        raise CalculationError("Et projekt skal have mindst én fase")
    phase_totals = calculate_phase_totals(project)
    subs = {s.name: sub_amounts_per_phase(s, phase_totals) for s in project.sub_consultants}

    installments: list[Installment] = []
    for phase in project.phases:
        rates = split_by_weights(phase_totals[phase.name], phase.weights)
        sub_rates = {
            name: split_by_weights(per_phase[phase.name], phase.weights)
            for name, per_phase in subs.items()
        }
        for i, amount in enumerate(rates):
            installments.append(
                Installment(
                    number=len(installments) + 1,
                    phase_name=phase.name,
                    month=add_months(phase.start_month, i),
                    amount=amount,
                    sub_amounts={name: r[i] for name, r in sub_rates.items()},
                )
            )

    plan = RatePlan(phase_totals=phase_totals, installments=tuple(installments))
    check_plan(project, plan)
    return plan


def check_plan(project: ProjectDefinition, plan: RatePlan) -> None:
    """KONTROL: rateplanen skal summe præcist til det samlede honorar."""
    if plan.total != project.total_fee:
        raise CalculationError(
            f"KONTROL fejlede: rater summer til {plan.total}, honorar er {project.total_fee}"
        )
