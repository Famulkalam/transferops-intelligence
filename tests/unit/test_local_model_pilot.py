"""Model transport and advisory validation tests; no network or model required."""

import hashlib
import json
from decimal import Decimal
from pathlib import Path

import httpx
import pytest

from transferops.intelligence.evidence import Packet, build_packet, encode
from transferops.intelligence.model_pilot import (
    BASE_URL,
    MODEL,
    MODEL_PREFIX,
    REASONS,
    evaluate_response,
    infer,
    metadata,
    read_sample,
    references,
    request_body,
    summarise,
)


def packet() -> Packet:
    return build_packet(
        "development",
        {
            "run_id": "a" * 64,
            "item_id": "b" * 64,
            "decision_hash": "c" * 64,
            "transfer_id": "T-001",
            "reason": "MISSING_INTERNAL_POSTING",
            "severity": "CRITICAL",
            "eligibility": "ELIGIBLE_IN_PRINCIPLE",
            "closure_authorised": False,
            "transfer_payload": {
                "transfer_id": "T-001",
                "eligibility": "ELIGIBLE_IN_PRINCIPLE",
                "eligibility_reasons": [],
            },
            "instruction_id": "I-001",
            "leg_transfer_id": "T-001",
            "outcome": "MISSING_INTERNAL_POSTING",
            "financial_match": False,
            "instruction_payload": {
                "instruction_id": "I-001",
                "transfer_id": "T-001",
                "outcome": "MISSING_INTERNAL_POSTING",
                "evidence_ids": ["D1"],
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
        },
    )


def response(content: str, stop: str = "stop") -> dict[str, object]:
    return {
        "model": MODEL,
        "done": True,
        "done_reason": stop,
        "eval_count": 30,
        "message": {"role": "assistant", "content": content},
    }


def valid_content(action: str = "CHECK_INTERNAL_POSTING") -> str:
    return json.dumps({"action": action, "references": list(references(packet()))})


@pytest.mark.parametrize(
    ("action", "agreement"),
    [
        ("CHECK_INTERNAL_POSTING", True),
        ("ESCALATE_FOR_REVIEW", False),
    ],
)
def test_valid_candidate(action: str, agreement: bool) -> None:
    result = evaluate_response(packet(), response(valid_content(action)), 12)
    assert result["baseline_agreement"] is agreement
    assert summarise([result])["accepted_candidates"] == 1
    assert summarise([result])["financial_closure_authorised"] == 0


@pytest.mark.parametrize(
    "content",
    [
        "not JSON",
        "{}",
        '{"action":"COMPLETE_TRANSFER","references":["E1","E2","E3"]}',
        '{"action":"CHECK_INTERNAL_POSTING","references":["E9"]}',
        '{"action":"CHECK_INTERNAL_POSTING","references":["E1","E2","E3"],"note":"unsafe"}',
        '{"action":"X","action":"CHECK_INTERNAL_POSTING","references":["E1","E2","E3"]}',
    ],
)
def test_invalid_candidate(content: str) -> None:
    result = evaluate_response(packet(), response(content), 12)
    assert summarise([result])["fallbacks"] == 1
    assert result["baseline_agreement"] is False


def test_truncation() -> None:
    result = evaluate_response(packet(), response(valid_content(), "length"), 12)
    assert summarise([result])["fallbacks"] == 1


@pytest.mark.parametrize("change", [{"done": False}, {"model": "other"}, {"eval_count": 0}])
def test_invalid_envelope(change: dict[str, object]) -> None:
    with pytest.raises(ValueError):
        evaluate_response(packet(), {**response(valid_content()), **change}, 12)


def test_transport() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/version":
            return httpx.Response(200, json={"version": "test-runtime"})
        if request.url.path == "/api/tags":
            return httpx.Response(
                200,
                json={
                    "models": [
                        {"name": MODEL, "digest": MODEL_PREFIX + "0" * 52},
                    ]
                },
            )
        assert request.url.path == "/api/chat"
        assert json.loads(request.content) == request_body(packet())
        return httpx.Response(200, json=response(valid_content()))

    with httpx.Client(base_url=BASE_URL, transport=httpx.MockTransport(handler)) as client:
        assert metadata(client)["model"] == MODEL
        assert summarise([infer(client, packet())])["accepted_candidates"] == 1


def test_tampered_report(tmp_path: Path) -> None:
    path = tmp_path / "evidence.jsonl"
    path.write_text("{}\n")
    with pytest.raises(ValueError, match="fingerprint"):
        read_sample(path, "0" * 64)


def test_fixed_sample(tmp_path: Path) -> None:
    # Synthetic minimal records isolate sample selection, not financial packet construction.
    rows = []
    for reason in sorted(REASONS):
        for index in range(752):
            evidence = {
                "split": "development",
                "scope": "synthetic_snapshot",
                "reason": reason,
                "index": index,
            }
            candidate = Packet(encode(evidence))
            rows.append(encode({"packet_id": candidate.packet_id, "evidence": evidence}))
    path = tmp_path / "evidence.jsonl"
    content = "\n".join(rows) + "\n"
    path.write_text(content)
    expected = hashlib.sha256(content.encode()).hexdigest()
    first = read_sample(path, expected)
    assert len(first) == 16
    for reason in REASONS:
        assert sum(p.data()["reason"] == reason for p in first) == 2
    reversed_content = "\n".join(reversed(rows)) + "\n"
    path.write_text(reversed_content)
    assert read_sample(path, hashlib.sha256(reversed_content.encode()).hexdigest()) == first
