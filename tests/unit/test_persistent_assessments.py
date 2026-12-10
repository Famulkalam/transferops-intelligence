"""Independent run identity, investigation routing and financial conservation tests."""

from copy import deepcopy
from decimal import Decimal

import pytest

from transferops.operations.persistence import Snapshot, make_snapshot, project_rows

pytestmark = pytest.mark.unit


def inputs() -> tuple[list[dict[str, object]], list[dict[str, object]]]:
    instructions: list[dict[str, object]] = []
    for iid, tid, value, outcome in (
        ("I1", "T1", "100", "MATCHED"),
        ("I2", "T2", "95", "QUANTITY_OR_AMOUNT_MISMATCH"),
        ("I3", "T2", "0", "MISSING_INTERNAL_POSTING"),
    ):
        e, x, i = Decimal(100), Decimal(100), Decimal(value)
        instructions.append(
            {
                "instruction_id": iid,
                "transfer_id": tid,
                "expected": e,
                "external": x,
                "internal": i,
                "residual_external": e - x,
                "residual_internal": e - i,
                "residual_cross": x - i,
                "outcome": outcome,
                "financial_match": outcome == "MATCHED",
                "issues": (),
                "evidence_ids": ("E1", "E2"),
            }
        )
    transfers: list[dict[str, object]] = [
        {
            "transfer_id": "T1",
            "instruction_count": 1,
            "all_instructions_matched": True,
            "eligibility": "ELIGIBLE_IN_PRINCIPLE",
            "financial_closure_authorised": False,
        },
        {
            "transfer_id": "T2",
            "instruction_count": 2,
            "all_instructions_matched": False,
            "eligibility": "REVIEW",
            "financial_closure_authorised": False,
        },
    ]
    return instructions, transfers


def build(instructions: list[dict[str, object]], transfers: list[dict[str, object]]) -> Snapshot:
    return make_snapshot("development", "a" * 64, "b" * 64, "c" * 64, instructions, transfers)


def test_independent_queue_counts() -> None:
    snapshot = build(*inputs())
    assert snapshot.audit["instructions"] == 3
    assert snapshot.audit["investigation_items"] == 3
    assert snapshot.audit["severity"] == {"CRITICAL": 2, "REVIEW": 1}
    assert snapshot.audit["closure_authorised"] == 0
    assert {item["reason"] for item in snapshot.items} == {
        "QUANTITY_OR_AMOUNT_MISMATCH",
        "MISSING_INTERNAL_POSTING",
        "ELIGIBILITY_REVIEW",
    }
    rows = project_rows(snapshot)
    assert len(rows["instruction_assessments"]) == 3
    assert len(rows["assessment_audit"]) == 1
    assert rows["instruction_assessments"][1]["residual_cross"] == Decimal(5)


def test_reordered_input_same_identity() -> None:
    ins, trs = inputs()
    assert build(ins, trs) == build(list(reversed(ins)), list(reversed(trs)))
    a = build(ins, trs)
    b = make_snapshot("validation", "a" * 64, "b" * 64, "c" * 64, ins, trs)
    assert a.run_id != b.run_id
    c = make_snapshot("development", "a" * 64, "b" * 64, "d" * 64, ins, trs)
    assert a.run_id != c.run_id


@pytest.mark.parametrize(
    "case",
    [
        "residual",
        "closure",
        "orphan",
        "duplicate",
        "flag",
        "aggregation",
        "unsafe_match",
        "type",
        "empty",
        "status",
    ],
)
def test_invalid_projection(case: str) -> None:
    ins, trs = inputs()
    if case == "residual":
        ins[1]["residual_cross"] = Decimal(4)
    elif case == "closure":
        trs[0]["financial_closure_authorised"] = True
    elif case == "orphan":
        ins[1]["transfer_id"] = "UNKNOWN"
    elif case == "duplicate":
        ins.append(deepcopy(ins[0]))
    elif case == "flag":
        ins[1]["financial_match"] = True
    elif case == "aggregation":
        trs[0]["all_instructions_matched"] = False
    elif case == "unsafe_match":
        ins[0]["issues"] = ("BAD_IDENTITY",)
    elif case == "type":
        ins[0]["expected"] = "100"
    elif case == "empty":
        ins.clear()
    else:
        trs[0]["eligibility"] = "UNKNOWN"
    with pytest.raises(ValueError):
        build(ins, trs)


def test_invalid_scope_and_hash() -> None:
    ins, trs = inputs()
    with pytest.raises(ValueError, match="split"):
        make_snapshot("locked", "a" * 64, "b" * 64, "c" * 64, ins, trs)
    with pytest.raises(ValueError, match="fingerprint"):
        make_snapshot("development", "x", "b" * 64, "c" * 64, ins, trs)
