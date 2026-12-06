from dataclasses import replace
from datetime import date
from decimal import Decimal

import pytest

from rateplan.calculator import (
    CalculationError,
    add_months,
    build_rate_plan,
    calculate_phase_totals,
)
from rateplan.domain import DistributionItem, Phase, ProjectDefinition, SubConsultant


def test_add_months_crosses_year() -> None:
    assert add_months(date(2026, 11, 1), 3) == date(2027, 2, 1)


def test_plan_sums_to_total_fee(example_project: ProjectDefinition) -> None:
    plan = build_rate_plan(example_project)
    assert plan.total == Decimal("4790000.00")
    assert len(plan.installments) == 22


def test_distribution_is_fully_allocated(example_project: ProjectDefinition) -> None:
    totals = calculate_phase_totals(example_project)
    assert sum(totals.values()) == example_project.total_fee
    assert totals["As-built"] == Decimal("85000.00")  # får ingen fordelingsydelser


def test_own_share_is_total_minus_sub_consultants(example_project: ProjectDefinition) -> None:
    plan = build_rate_plan(example_project)
    own = sum(i.own_share for i in plan.installments)
    assert own == Decimal("4790000.00") - Decimal("539000.00") - Decimal("300000.00")


def test_installment_months_follow_start_month(example_project: ProjectDefinition) -> None:
    plan = build_rate_plan(example_project)
    months = [i.month for i in plan.installments if i.phase_name == "Projektforslag"]
    assert months == [date(2026, 11, 1), date(2026, 12, 1), date(2027, 1, 1)]


def test_unknown_phase_in_distribution_is_rejected(example_project: ProjectDefinition) -> None:
    bad = replace(
        example_project,
        distribution_items=(DistributionItem("X", Decimal("100"), ("Findes ikke",)),),
    )
    with pytest.raises(CalculationError, match="ukendte faser.*Projektets faser er"):
        build_rate_plan(bad)


def test_sub_consultant_larger_than_phase_is_rejected() -> None:
    project = ProjectDefinition(
        name="P",
        customer_name="K",
        customer_number=1,
        phases=(Phase("A", Decimal("100"), date(2027, 1, 1), (1,)),),
        sub_consultants=(SubConsultant("S", "fixed", fixed_amounts={"A": Decimal("200")}),),
    )
    with pytest.raises(CalculationError, match="men fasen er kun"):
        build_rate_plan(project)
