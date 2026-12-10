"""Test the foundation-plan verifier including deliberate invalid registers."""

import csv
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.unit
ROOT = Path(__file__).resolve().parents[2]
VERIFIER = ROOT / "scripts/verify_foundation_plan.py"


def run_verifier(root: Path) -> subprocess.CompletedProcess[str]:
    """Execute the verifier as an independent process."""
    return subprocess.run(
        [sys.executable, str(VERIFIER), "--root", str(root)],
        capture_output=True,
        text=True,
        check=False,
        timeout=30,
    )


@pytest.fixture
def plan_copy(tmp_path: Path) -> Path:
    """Create isolated mutable copies without touching repository evidence."""
    (tmp_path / "configs").mkdir()
    (tmp_path / "docs").mkdir()
    for name in (
        "scenario_register.csv",
        "risk_register.csv",
        "acceptance_criteria.csv",
        "requirements_traceability.csv",
    ):
        shutil.copy2(ROOT / "configs" / name, tmp_path / "configs" / name)
    for name in ("business_rules.md", "foundation_validation_plan.md"):
        shutil.copy2(ROOT / "docs" / name, tmp_path / "docs" / name)
    return tmp_path


def mutate(path: Path, index: int, field: str, value: str) -> None:
    """Change a single field in a temporary CSV."""
    with path.open(encoding="utf-8", newline="") as file:
        reader = csv.DictReader(file)
        fields = reader.fieldnames
        assert fields is not None
        rows = list(reader)
    rows[index][field] = value
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def test_valid_plan() -> None:
    result = run_verifier(ROOT)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "101" in result.stdout


@pytest.mark.parametrize(
    ("filename", "index", "field", "value", "message"),
    [
        ("scenario_register.csv", 1, "scenario_id", "SCN-001", "duplicate SCN"),
        ("scenario_register.csv", 0, "rule_ids", "BR-999", "Invalid references"),
        (
            "scenario_register.csv",
            11,
            "closure_expectation",
            "CLEAR_IF_GUARDS_PASS",
            "Unsafe critical clearance",
        ),
        ("risk_register.csv", 0, "scenario_ids", "SCN-999", "Invalid references"),
        ("requirements_traceability.csv", 0, "scenario_ids", "SCN-001", "Stale scenario trace"),
        ("acceptance_criteria.csv", 0, "status", "PASSED", "Unevidenced status"),
    ],
)
def test_invalid_plan_rejected(
    plan_copy: Path,
    filename: str,
    index: int,
    field: str,
    value: str,
    message: str,
) -> None:
    mutate(plan_copy / "configs" / filename, index, field, value)
    result = run_verifier(plan_copy)
    assert result.returncode != 0
    assert message in result.stderr
