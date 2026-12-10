"""Tests for the initial application foundation."""

import sys
from decimal import Decimal
from importlib.metadata import version

import pytest

from transferops.cli import (
    APPLICATION_NAME,
    DISTRIBUTION_NAME,
    get_version,
    main,
)

pytestmark = pytest.mark.unit


def test_supported_python_version() -> None:
    """The application must execute on the supported Python series."""
    assert sys.version_info[:2] == (3, 12)


def test_minimum_python_patch_version() -> None:
    """The interpreter must satisfy the minimum project requirement."""
    assert sys.version_info[:3] >= (3, 12, 16)


def test_application_name() -> None:
    """The application identity must remain consistent."""
    assert APPLICATION_NAME == "TransferOps Intelligence"


def test_distribution_name() -> None:
    """The installed distribution must use the expected name."""
    assert DISTRIBUTION_NAME == "transferops-intelligence"


def test_version_matches_package_metadata() -> None:
    """The application version must match installed package metadata."""
    assert get_version() == version(DISTRIBUTION_NAME)


def test_command_line_output(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """The command-line entry point must report its identity."""
    main()

    output = capsys.readouterr().out

    assert f"TransferOps Intelligence v{get_version()}" in output
    assert "Project foundation" in output


def test_exact_decimal_addition() -> None:
    """Decimal arithmetic must preserve exact monetary values."""
    assert Decimal("0.1") + Decimal("0.2") == Decimal("0.3")


def test_cash_reconciliation_difference() -> None:
    """Expected and actual cash values must reconcile exactly."""
    expected = Decimal("12500.00")
    actual = Decimal("12450.00")

    assert expected - actual == Decimal("50.00")


def test_zero_reconciliation_difference() -> None:
    """Identical financial amounts must produce a zero difference."""
    expected = Decimal("12500.00")
    actual = Decimal("12500.00")

    assert expected - actual == Decimal("0.00")


def test_exact_monetary_aggregation() -> None:
    """Aggregating monetary values must preserve precision."""
    amounts = [
        Decimal("100.25"),
        Decimal("200.50"),
        Decimal("300.75"),
    ]

    assert sum(amounts, Decimal("0.00")) == Decimal("601.50")
