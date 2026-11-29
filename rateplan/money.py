"""Pengeberegning med Decimal og øre-præcis fordeling."""

from collections.abc import Sequence
from decimal import ROUND_HALF_UP, Decimal

ORE = Decimal("0.01")


def to_money(value: Decimal | int | str) -> Decimal:
    """Rund et beløb til hele ører (2 decimaler) med almindelig afrunding."""
    return Decimal(value).quantize(ORE, rounding=ROUND_HALF_UP)


def to_ore(amount: Decimal) -> int:
    """Kroner (Decimal) -> øre (int). 1234.56 -> 123456."""
    return int(to_money(amount) * 100)


def from_ore(ore: int) -> Decimal:
    """Øre (int) -> kroner (Decimal). 123456 -> Decimal('1234.56')."""
    return (Decimal(ore) / 100).quantize(ORE)


def format_kr(value: Decimal | str) -> str:
    """Decimal('1234567.5') -> '1.234.567,50 kr.' (dansk talformat)."""

    text = f"{Decimal(value):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"{text} kr."


def split_by_weights(total: Decimal, weights: Sequence[int]) -> list[Decimal]:
    """Fordel `total` efter `weights`, så delene ALTID summer præcist til `total`."""
    if not weights:
        raise ValueError("weights må ikke være tom")
    if any(w < 0 for w in weights):
        raise ValueError("weights må ikke være negative")
    weight_sum = sum(weights)
    if weight_sum == 0:
        raise ValueError("summen af weights må ikke være 0")

    total_ore = to_ore(total)
    floors = [total_ore * w // weight_sum for w in weights]
    remainders = [total_ore * w % weight_sum for w in weights]
    missing = total_ore - sum(floors)

    order = sorted(range(len(weights)), key=lambda i: remainders[i], reverse=True)
    for i in order[:missing]:
        floors[i] += 1

    return [from_ore(f) for f in floors]
