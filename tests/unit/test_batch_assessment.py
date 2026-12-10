"""Direct batch orchestration tests independent of the live database."""

from collections import Counter
from pathlib import Path

import pytest

from transferops.data_generation.generator import generate_split
from transferops.database.contracts import Tables, read_population
from transferops.operations.batch import assess_tables

ROOT = Path(__file__).resolve().parents[2]
POLICY = ROOT / "configs/transfer_eligibility.csv"


@pytest.fixture
def tables(tmp_path: Path) -> Tables:
    generate_split(tmp_path / "data/generated/stage1/development", "development", 1234, 100, 20)
    population = read_population(tmp_path, "development")
    result = population.tables
    by_delivery = {r["delivery_id"]: r for r in result["raw_evidence"]}
    result["canonical_evidence"] = [
        by_delivery[r["first_delivery_id"]] for r in result["canonical_events"]
    ]
    # The operational reader and batch have no dependency on construction labels.
    (tmp_path / "data/generated/stage1/development/evaluation/labels.csv").unlink()
    return result


def test_batch_population_and_order(tables: Tables) -> None:
    a, b = assess_tables(tables, POLICY)
    assert len(a) == len(tables["instructions"]) and len(b) == 100
    assert len({r["instruction_id"] for r in a}) == len(a)
    assert all(r["financial_closure_authorised"] is False for r in b)
    assert sum(Counter(str(r["outcome"]) for r in a).values()) == len(a)
    reversed_tables = {name: list(reversed(rows)) for name, rows in tables.items()}
    assert assess_tables(reversed_tables, POLICY) == (a, b)


@pytest.mark.parametrize(
    "fault,reason",
    [
        ("duplicate", "Repeated identity"),
        ("orphan_event", "Orphan evidence"),
        ("orphan_instruction", "Orphan evidence"),
        ("wrong_type", "Unexpected field type"),
        ("wrong_optional", "Unexpected identity field"),
    ],
)
def test_batch_rejects_corrupt_input(tables: Tables, fault: str, reason: str) -> None:
    if fault == "duplicate":
        tables["accounts"].append(tables["accounts"][0].copy())
    elif fault == "orphan_event":
        tables["canonical_evidence"][0]["instruction_ref"] = "orphan"
    elif fault == "orphan_instruction":
        tables["instructions"][0]["transfer_id"] = "orphan"
    elif fault == "wrong_type":
        tables["transfers"][0]["direction"] = True
    else:
        tables["instructions"][0]["instrument_id"] = True
    with pytest.raises(ValueError, match=reason):
        assess_tables(tables, POLICY)


def test_missing_positions_fail_closed(tables: Tables) -> None:
    tables["source_positions"] = []
    _, transfers = assess_tables(tables, POLICY)
    assert all(r["eligibility"] != "ELIGIBLE_IN_PRINCIPLE" for r in transfers)
    assert all(r["financial_closure_authorised"] is False for r in transfers)
