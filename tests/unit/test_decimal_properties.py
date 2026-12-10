"""Foundational monetary arithmetic invariant tests."""

from decimal import Decimal

import pytest
from hypothesis import given
from hypothesis import strategies as st

pytestmark = pytest.mark.property

MONEY = st.decimals(
    min_value=Decimal("-1000000000.00"),
    max_value=Decimal("1000000000.00"),
    places=2,
    allow_nan=False,
    allow_infinity=False,
)


@given(amount=MONEY)
def test_identical_amounts_have_zero_difference(
    amount: Decimal,
) -> None:
    """An amount reconciled against itself must produce zero."""
    assert amount - amount == Decimal("0.00")


@given(expected=MONEY, actual=MONEY)
def test_reconciliation_difference_is_reversible(
    expected: Decimal,
    actual: Decimal,
) -> None:
    """Adding the reconciliation difference recovers expected cash."""
    difference = expected - actual

    assert actual + difference == expected


@given(first=MONEY, second=MONEY)
def test_difference_is_antisymmetric(
    first: Decimal,
    second: Decimal,
) -> None:
    """Reversing comparison direction reverses the difference sign."""
    assert first - second == -(second - first)


@given(first=MONEY, second=MONEY)
def test_monetary_addition_is_commutative(
    first: Decimal,
    second: Decimal,
) -> None:
    """The order of adding two monetary amounts must not matter."""
    assert first + second == second + first
