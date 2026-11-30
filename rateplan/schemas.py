"""Pydantic-modeller: validering af alt, der kommer ind og går ud af API'et."""

from datetime import date
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from rateplan.domain import (
    DistributionItem,
    Installment,
    Phase,
    ProjectDefinition,
    RatePlan,
    SubConsultant,
)


class PhaseIn(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    fee: Decimal = Field(gt=0, decimal_places=2)
    start_month: date
    weights: list[int] = Field(min_length=1, max_length=120)

    @field_validator("weights")
    @classmethod
    def weights_must_be_positive(cls, weights: list[int]) -> list[int]:
        if any(w <= 0 for w in weights):
            raise ValueError("alle vægte skal være positive heltal")
        return weights

    @field_validator("start_month")
    @classmethod
    def first_day_of_month(cls, value: date) -> date:
        return value.replace(day=1)


class DistributionItemIn(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    amount: Decimal = Field(gt=0, decimal_places=2)
    phase_names: list[str] = Field(min_length=1)


class SubConsultantIn(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    mode: Literal["fixed", "percent"]
    total: Decimal = Field(default=Decimal("0"), ge=0, decimal_places=2)
    fixed_amounts: dict[str, Decimal] = {}

    @model_validator(mode="after")
    def check_mode(self) -> "SubConsultantIn":
        if self.mode == "percent" and self.total <= 0:
            raise ValueError("en procent-underrådgiver skal have et samlet beløb over 0")
        if self.mode == "fixed" and not self.fixed_amounts:
            raise ValueError("en fast-beløb-underrådgiver skal have mindst ét beløb")
        if any(a < 0 for a in self.fixed_amounts.values()):
            raise ValueError("faste beløb må ikke være negative")
        return self


class ProjectIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    customer_name: str = Field(min_length=1, max_length=200)
    customer_number: int = Field(gt=0)
    phases: list[PhaseIn] = Field(min_length=1)
    distribution_items: list[DistributionItemIn] = []
    sub_consultants: list[SubConsultantIn] = []

    @model_validator(mode="after")
    def phase_names_unique(self) -> "ProjectIn":
        names = [p.name for p in self.phases]
        if len(names) != len(set(names)):
            raise ValueError("fasenavne skal være unikke")
        return self

    def to_domain(self) -> ProjectDefinition:
        return ProjectDefinition(
            name=self.name,
            customer_name=self.customer_name,
            customer_number=self.customer_number,
            phases=tuple(
                Phase(p.name, p.fee, p.start_month, tuple(p.weights)) for p in self.phases
            ),
            distribution_items=tuple(
                DistributionItem(d.name, d.amount, tuple(d.phase_names))
                for d in self.distribution_items
            ),
            sub_consultants=tuple(
                SubConsultant(s.name, s.mode, s.total, dict(s.fixed_amounts))
                for s in self.sub_consultants
            ),
        )


class LoginIn(BaseModel):
    username: str = Field(min_length=1)
    password: str = Field(min_length=1)


class InstallmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int | None = None
    project_id: int | None = None
    project_name: str | None = None
    number: int
    phase_name: str
    month: date
    amount: Decimal
    own_share: Decimal
    sub_amounts: dict[str, Decimal]
    status: str = "planned"
    invoice_number: str | None = None

    @classmethod
    def from_domain(cls, installment: Installment) -> "InstallmentOut":
        return cls(
            number=installment.number,
            phase_name=installment.phase_name,
            month=installment.month,
            amount=installment.amount,
            own_share=installment.own_share,
            sub_amounts=dict(installment.sub_amounts),
        )


class PlanOut(BaseModel):
    total_fee: Decimal
    phase_totals: dict[str, Decimal]
    installments: list[InstallmentOut]

    @classmethod
    def from_domain(cls, plan: RatePlan) -> "PlanOut":
        return cls(
            total_fee=plan.total,
            phase_totals=dict(plan.phase_totals),
            installments=[InstallmentOut.from_domain(i) for i in plan.installments],
        )


class ProjectSummaryOut(BaseModel):
    id: int
    name: str
    customer_name: str
    total_fee: Decimal
    installment_count: int
    invoiced_count: int


class ProjectOut(BaseModel):
    id: int
    name: str
    customer_name: str
    customer_number: int
    total_fee: Decimal
    installments: list[InstallmentOut]
