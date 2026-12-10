"""Generation reproducibility and independent dataset controls."""

import csv
import hashlib
import json
from decimal import Decimal
from pathlib import Path

import pytest

from transferops.data_generation.generator import generate_split
from transferops.data_generation.validation import verify

ROOT = Path(__file__).resolve().parents[2]
POLICIES = ROOT / "configs/transfer_eligibility.csv"
pytestmark = pytest.mark.unit


def test_reference_arithmetic() -> None:
    with (ROOT / "tests/fixtures/reconciliation_reference.csv").open() as file:
        rows = list(csv.DictReader(file))
    assert len(rows) == 12
    for row in rows:
        expected = Decimal(row["expected"])
        external = sum((Decimal(v) for v in row["external_legs"].split(";") if v), Decimal(0))
        internal = sum(
            (Decimal(v) for v in row["internal_signed_legs"].split(";") if v), Decimal(0)
        )
        if row["direction"] == "OUTBOUND":
            internal = -internal
        assert (expected - external, expected - internal, external - internal) == tuple(
            Decimal(row[k]) for k in ("residual_external", "residual_internal", "residual_cross")
        )


def test_generation_and_validation(tmp_path: Path) -> None:
    generate_split(tmp_path, "development", 11, 120, 40)
    summary = verify(tmp_path, POLICIES)
    assert summary["counts"]["transfers"] == 120
    assert summary["counts"]["accounts"] == 80
    assert sum(summary["scenarios"].values()) == summary["counts"]["instructions"]
    assert len(summary["scenarios"]) >= 8
    assert not (tmp_path / "operational/labels.csv").exists()


def test_reproducibility(tmp_path: Path) -> None:
    left, right = tmp_path / "a", tmp_path / "b"
    generate_split(left, "validation", 22, 40, 20)
    generate_split(right, "validation", 22, 40, 20)
    assert (left / "manifest.json").read_bytes() == (right / "manifest.json").read_bytes()


def test_bad_population(tmp_path: Path) -> None:
    with pytest.raises(ValueError):
        generate_split(tmp_path, "development", 1, 2, 3)


def test_changed_data_rejected(tmp_path: Path) -> None:
    generate_split(tmp_path, "development", 1, 20, 10)
    path = tmp_path / "operational/instructions.csv"
    path.write_text(path.read_text() + "\n")
    with pytest.raises(ValueError, match="Hash mismatch"):
        verify(tmp_path, POLICIES)


def test_incorrect_label_even_with_updated_hash(tmp_path: Path) -> None:
    generate_split(tmp_path, "development", 1, 20, 10)
    path = tmp_path / "evaluation/labels.csv"
    with path.open(newline="") as file:
        reader = csv.DictReader(file)
        fields = reader.fieldnames or []
        rows = list(reader)
    rows[0]["expected_residual_external"] = "999"
    with path.open("w", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    manifest_path = tmp_path / "manifest.json"
    manifest = json.loads(manifest_path.read_text())
    manifest["sha256"]["evaluation/labels.csv"] = hashlib.sha256(path.read_bytes()).hexdigest()
    manifest_path.write_text(json.dumps(manifest))
    with pytest.raises(ValueError, match="Independent amount disagreement"):
        verify(tmp_path, POLICIES)


@pytest.mark.parametrize("fault", ["wrong_account", "conflicting_replay"])
def test_evidence_identity_even_with_updated_hash(tmp_path: Path, fault: str) -> None:
    generate_split(tmp_path, "development", 1, 20, 10)
    path = tmp_path / "operational/settlement_events.csv"
    with path.open(newline="") as file:
        reader = csv.DictReader(file)
        fields = reader.fieldnames or []
        rows = list(reader)
    if fault == "wrong_account":
        rows[0]["account_id"] = "WRONG_ACCOUNT"
        message = "Evidence identity mismatch"
    else:
        duplicate = {**rows[0], "delivery_id": "EXTRA_DELIVERY", "value": "9999"}
        rows.append(duplicate)
        message = "Conflicting replay"
    with path.open("w", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    manifest_path = tmp_path / "manifest.json"
    manifest = json.loads(manifest_path.read_text())
    manifest["sha256"]["operational/settlement_events.csv"] = hashlib.sha256(
        path.read_bytes()
    ).hexdigest()
    manifest["counts"]["settlement_events"] = len(rows)
    manifest_path.write_text(json.dumps(manifest))
    with pytest.raises(ValueError, match=message):
        verify(tmp_path, POLICIES)
