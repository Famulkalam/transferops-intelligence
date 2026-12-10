"""Exact financial contract and source-event identity tests without PostgreSQL."""

import json
from decimal import Decimal
from pathlib import Path

import pytest

from transferops.data_generation.generator import generate_split
from transferops.database.contracts import (
    EVIDENCE,
    canonicalise,
    exact_amount,
    exact_time,
    read_population,
    read_table,
)

pytestmark = pytest.mark.unit


@pytest.mark.parametrize(
    "raw",
    ["1.001", "NaN", "Infinity", "1e2", " 1.00", "-0.00", "1000000000000.00"],
)
def test_invalid_amount(raw: str) -> None:
    with pytest.raises(ValueError):
        exact_amount(raw, True)


def test_exact_values() -> None:
    assert exact_amount("0.10", True) + exact_amount("0.20", True) == Decimal("0.30")
    assert exact_amount("-17", False) == Decimal(-17)
    with pytest.raises(ValueError):
        exact_amount("2.5", False)
    with pytest.raises(ValueError):
        exact_time("2026-01-01T12:00:00")
    assert exact_time("2026-01-01T12:00:00+01:00").hour == 11


@pytest.fixture
def dataset(tmp_path: Path) -> Path:
    root = tmp_path / "data/generated/stage1/development"
    generate_split(root, "development", 1234, 100, 20)
    return tmp_path


def test_operational_reader_never_needs_labels(dataset: Path) -> None:
    root = dataset / "data/generated/stage1/development"
    (root / "evaluation/labels.csv").unlink()
    population = read_population(dataset, "development")
    assert len(population.tables["transfers"]) == 100
    assert "labels" not in population.tables
    assert len(population.tables["providers"]) == 11
    assert len(population.tables["raw_evidence"]) > len(population.tables["canonical_events"])


def test_locked_input_rejected(dataset: Path) -> None:
    with pytest.raises(ValueError, match="Locked or unknown"):
        read_population(dataset, "locked")


def test_hash_change_rejected(dataset: Path) -> None:
    root = dataset / "data/generated/stage1/development/operational/instructions.csv"
    with root.open("a", encoding="utf-8") as file:
        file.write("altered\n")
    with pytest.raises(ValueError, match="Hash mismatch"):
        read_population(dataset, "development")


def test_conflicting_replay_rejected(dataset: Path) -> None:
    root = dataset / "data/generated/stage1/development/operational"
    tables = {
        name: read_table(root / f"{name}.csv", name)
        for name in (
            "instructions",
            "transfers",
            *EVIDENCE,
        )
    }
    original = tables["settlement_events"][0]
    value = original["value"]
    assert isinstance(value, Decimal)
    tables["settlement_events"].append({**original, "delivery_id": "extra", "value": value + 1})
    with pytest.raises(ValueError, match="Conflicting event identity"):
        canonicalise(tables)


def test_manifest_count_change_rejected(dataset: Path) -> None:
    manifest = dataset / "data/generated/stage1/development/manifest.json"
    content = json.loads(manifest.read_text())
    content["counts"]["instructions"] += 1
    manifest.write_text(json.dumps(content))
    with pytest.raises(ValueError, match="Population mismatch"):
        read_population(dataset, "development")
