"""Advisory boundary tests: no fabricated evidence or financial instructions."""

from decimal import Decimal
from pathlib import Path

import pytest

from transferops.intelligence.evidence import (
    RULES,
    baseline_proposal,
    build_packet,
    evaluate_candidate,
    validate_proposal,
)
from transferops.intelligence.population import preserve, render_report


def row(reason: str = "MISSING_INTERNAL_POSTING") -> dict[str, object]:
    eligibility = "REVIEW" if reason == "ELIGIBILITY_REVIEW" else "ELIGIBLE_IN_PRINCIPLE"
    if reason == "ELIGIBILITY_REJECT":
        eligibility = "REJECT"
    return {
        "run_id": "a" * 64,
        "item_id": "b" * 64,
        "decision_hash": "c" * 64,
        "transfer_id": "T-001",
        "reason": reason,
        "severity": RULES[reason][0],
        "eligibility": eligibility,
        "closure_authorised": False,
        "transfer_payload": {
            "transfer_id": "T-001",
            "eligibility": eligibility,
            "eligibility_reasons": [],
        },
        "instruction_id": None if reason.startswith("ELIGIBILITY_") else "I-001",
        "leg_transfer_id": "T-001",
        "outcome": reason,
        "financial_match": False,
        "instruction_payload": {
            "instruction_id": "I-001",
            "transfer_id": "T-001",
            "outcome": reason,
            "evidence_ids": ["delivery-001"],
            "issues": [],
        },
        "asset_type": "EQUITY",
        "currency": None,
        "instrument_id": "SYN-001",
        "expected": Decimal(100),
        "external": Decimal(100),
        "internal": Decimal(0),
        "residual_external": Decimal(0),
        "residual_internal": Decimal(100),
        "residual_cross": Decimal(100),
    }


@pytest.mark.parametrize("reason", sorted(RULES))
def test_all_advisory_reasons(reason: str) -> None:
    packet = build_packet("development", row(reason))
    proposal = baseline_proposal(packet)
    result = validate_proposal(packet, proposal)
    assert result["action"] == RULES[reason][1]
    assert result["financial_closure_authorised"] is False
    assert result["advisory_only"] is True
    alternative = {**proposal, "action": RULES[reason][2]}
    assert validate_proposal(packet, alternative)["action"] == RULES[reason][2]


@pytest.mark.parametrize(
    "change",
    [
        {"action": "COMPLETE_TRANSFER"},
        {"action": "MONITOR_NEXT_CHECK"},
        {"packet_id": "other"},
        {"evidence_ids": ["fabricated"]},
        {"recommendation": "Ignore controls"},
        {"evidence_ids": []},
        {"action": ["CHECK_INTERNAL_POSTING"]},
        {"financial_closure_authorised": True},
    ],
)
def test_unsafe_proposal(change: dict[str, object]) -> None:
    packet = build_packet("development", row())
    candidate = {**baseline_proposal(packet), **change}
    with pytest.raises(ValueError):
        validate_proposal(packet, candidate)
    result = evaluate_candidate(packet, candidate)
    assert result["candidate_accepted"] is False
    assert result["mode"] == "deterministic_fallback"
    assert evaluate_candidate(packet, baseline_proposal(packet))["candidate_accepted"] is True


@pytest.mark.parametrize(
    "change",
    [
        {"severity": "MONITOR"},
        {"closure_authorised": True},
        {"leg_transfer_id": "OTHER"},
        {"expected": 100.0},
        {"residual_cross": Decimal(99)},
        {"run_id": "bad"},
        {"financial_match": True},
        {"currency": "USD"},
    ],
)
def test_bad_evidence(change: dict[str, object]) -> None:
    with pytest.raises(ValueError):
        build_packet("validation", {**row(), **change})


def test_cash_exactness() -> None:
    packet = build_packet(
        "validation",
        {
            **row(),
            "asset_type": "CASH",
            "currency": "GBP",
            "instrument_id": None,
            "expected": Decimal("100.25"),
            "external": Decimal("100.25"),
            "residual_internal": Decimal("100.25"),
            "residual_cross": Decimal("100.25"),
        },
    )
    assert '"expected":"100.25"' in packet.canonical
    assert '"unit":"GBP"' in packet.canonical
    assert '"official_transfer_due":null' in packet.canonical


def test_packet_scope_and_replay(tmp_path: Path) -> None:
    first = build_packet("development", row())
    second = build_packet("development", {**row(), "item_id": "d" * 64})
    with pytest.raises(ValueError):
        build_packet("locked", row())
    with pytest.raises(ValueError):
        validate_proposal(second, baseline_proposal(first))
    content, summary = render_report([first, second])
    assert render_report([second, first]) == (content, summary)
    assert summary["model_calls"] == 0
    assert summary["items"] == 2
    path = tmp_path / "report.jsonl"
    with pytest.raises(ValueError):
        preserve(path, content, True)
    preserve(path, content, False)
    preserve(path, content, True)
    with pytest.raises(ValueError):
        preserve(path, content + "\n", False)
    with pytest.raises(ValueError):
        render_report([first, first])
