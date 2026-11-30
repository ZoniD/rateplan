"""Domænemodellen: rene dataklasser uden afhængighed af web eller database."""

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from typing import Literal

SubMode = Literal["fixed", "percent"]


@dataclass(frozen=True)
class Phase:
    name: str
    fee: Decimal
    start_month: date
    weights: tuple[int, ...]


@dataclass(frozen=True)
class DistributionItem:
    name: str
    amount: Decimal
    phase_names: tuple[str, ...]


@dataclass(frozen=True)
class SubConsultant:
    name: str
    mode: SubMode
    total: Decimal = Decimal("0")
    fixed_amounts: Mapping[str, Decimal] = field(default_factory=dict)


@dataclass(frozen=True)
class ProjectDefinition:
    name: str
    customer_name: str
    customer_number: int
    phases: tuple[Phase, ...]
    distribution_items: tuple[DistributionItem, ...] = ()
    sub_consultants: tuple[SubConsultant, ...] = ()

    @property
    def total_fee(self) -> Decimal:
        phases = sum((p.fee for p in self.phases), Decimal("0"))
        distribution = sum((d.amount for d in self.distribution_items), Decimal("0"))
        return phases + distribution


@dataclass(frozen=True)
class Installment:
    number: int
    phase_name: str
    month: date
    amount: Decimal
    sub_amounts: Mapping[str, Decimal]

    @property
    def own_share(self) -> Decimal:
        return self.amount - sum(self.sub_amounts.values(), Decimal("0"))


@dataclass(frozen=True)
class RatePlan:
    phase_totals: Mapping[str, Decimal]
    installments: tuple[Installment, ...]

    @property
    def total(self) -> Decimal:
        return sum((i.amount for i in self.installments), Decimal("0"))
