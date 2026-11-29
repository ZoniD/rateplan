from decimal import Decimal

import pytest

from rateplan.money import format_kr, split_by_weights, to_money


def test_to_money_rounds_half_up() -> None:
    assert to_money(Decimal("2.345")) == Decimal("2.35")


def test_split_equal_parts_sums_to_total() -> None:
    parts = split_by_weights(Decimal("100"), [1, 1, 1])
    assert parts == [Decimal("33.34"), Decimal("33.33"), Decimal("33.33")]
    assert sum(parts) == Decimal("100")


def test_split_respects_weights() -> None:
    assert split_by_weights(Decimal("300"), [2, 1]) == [Decimal("200.00"), Decimal("100.00")]


@pytest.mark.parametrize("weights", [[1, 2, 2, 2, 2, 1], [7, 3], [1] * 8, [5, 0, 5]])
def test_split_always_sums_exactly(weights: list[int]) -> None:
    total = Decimal("1355172.29")
    assert sum(split_by_weights(total, weights)) == total


@pytest.mark.parametrize("weights", [[], [0, 0], [1, -1]])
def test_split_rejects_bad_weights(weights: list[int]) -> None:
    with pytest.raises(ValueError):
        split_by_weights(Decimal("100"), weights)


def test_format_kr_uses_danish_format() -> None:
    assert format_kr(Decimal("1234567.5")) == "1.234.567,50 kr."
