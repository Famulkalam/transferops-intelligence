"""Build exact, run-scoped evidence and constrain advisory recommendations."""

import hashlib
import json
import re
from collections.abc import Mapping
from dataclasses import dataclass
from decimal import Decimal

POLICY_VERSION = "advisory-actions-v1"
ESCALATE = "ESCALATE_FOR_REVIEW"
RULES: dict[str, tuple[str, str, str]] = {
    "MISSING_EXTERNAL_EVIDENCE": ("CRITICAL", "REQUEST_EXTERNAL_CONFIRMATION", ESCALATE),
    "MISSING_INTERNAL_POSTING": ("CRITICAL", "CHECK_INTERNAL_POSTING", ESCALATE),
    "QUANTITY_OR_AMOUNT_MISMATCH": ("CRITICAL", "COMPARE_SETTLEMENT_RECORDS", ESCALATE),
    "OVER_DELIVERY": ("CRITICAL", "INVESTIGATE_OVER_DELIVERY", ESCALATE),
    "IDENTITY_MISMATCH": ("CRITICAL", "VERIFY_EVIDENCE_IDENTITY", ESCALATE),
    "CONFLICTING_EVENT": ("CRITICAL", "INVESTIGATE_CONFLICTING_EVENT", ESCALATE),
    "OVERDUE_PARTIAL": ("HIGH", "CHASE_OUTSTANDING_SETTLEMENT", ESCALATE),
    "OVERDUE_NO_SETTLEMENT": ("HIGH", "CHASE_OUTSTANDING_SETTLEMENT", ESCALATE),
    "AWAITING_SETTLEMENT": ("MONITOR", "MONITOR_NEXT_CHECK", "CHECK_SETTLEMENT_PROGRESS"),
    "PARTIALLY_SETTLED": ("MONITOR", "MONITOR_NEXT_CHECK", "CHECK_SETTLEMENT_PROGRESS"),
    "ELIGIBILITY_REVIEW": ("REVIEW", "VERIFY_ELIGIBILITY_EVIDENCE", ESCALATE),
    "ELIGIBILITY_REJECT": ("REVIEW", "REVIEW_REJECTION_BASIS", ESCALATE),
}
ACTIONS = {
    "REQUEST_EXTERNAL_CONFIRMATION": "Request independent counterparty settlement evidence.",
    "CHECK_INTERNAL_POSTING": "Check the internal custody or cash posting and its source records.",
    "COMPARE_SETTLEMENT_RECORDS": "Compare the expected, external and internal records.",
    "INVESTIGATE_OVER_DELIVERY": "Investigate excess delivery without booking an adjustment.",
    "VERIFY_EVIDENCE_IDENTITY": "Verify account, instrument, currency and source identities.",
    "INVESTIGATE_CONFLICTING_EVENT": "Investigate conflicting source events; retain both records.",
    "CHASE_OUTSTANDING_SETTLEMENT": "Chase the outstanding instruction settlement evidence.",
    "MONITOR_NEXT_CHECK": "Monitor the instruction at the next operational check.",
    "CHECK_SETTLEMENT_PROGRESS": "Check settlement progress without assuming completion.",
    "VERIFY_ELIGIBILITY_EVIDENCE": "Obtain the missing eligibility evidence and reassess.",
    "REVIEW_REJECTION_BASIS": "Review the documented rejection basis; do not override it.",
    ESCALATE: "Escalate to an authorised analyst for independent investigation.",
}
AMOUNTS = (
    "expected",
    "external",
    "internal",
    "residual_external",
    "residual_internal",
    "residual_cross",
)


def encode(value: object) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def digest(value: object) -> str:
    return hashlib.sha256(encode(value).encode()).hexdigest()


def string(row: Mapping[str, object], name: str) -> str:
    value = row.get(name)
    if not isinstance(value, str) or not value:
        raise ValueError(f"Missing string: {name}")
    return value


def identity(row: Mapping[str, object], name: str) -> str:
    value = string(row, name)
    if not re.fullmatch(r"[0-9a-f]{64}", value):
        raise ValueError(f"Invalid fingerprint: {name}")
    return value


def string_list(value: object) -> list[str]:
    if not isinstance(value, list):
        raise ValueError("Expected evidence list")
    result: list[str] = []
    for entry in value:
        if not isinstance(entry, str) or not entry or entry in result:
            raise ValueError("Invalid or duplicate evidence entry")
        result.append(entry)
    return sorted(result)


def exact_amounts(row: Mapping[str, object], cash: bool) -> dict[str, str]:
    amounts: dict[str, Decimal] = {}
    quantum = Decimal("0.01") if cash else Decimal(1)
    for name in AMOUNTS:
        value = row.get(name)
        if (
            not isinstance(value, Decimal)
            or not value.is_finite()
            or abs(value) >= Decimal("1000000000000000")
            or value != value.quantize(quantum)
        ):
            raise ValueError(f"Invalid exact amount: {name}")
        amounts[name] = value
    e, x, i = (amounts[name] for name in AMOUNTS[:3])
    if (
        e <= 0
        or x < 0
        or i < 0
        or tuple(amounts[name] for name in AMOUNTS[3:])
        != (
            e - x,
            e - i,
            x - i,
        )
    ):
        raise ValueError("Residual conservation failure")
    return {name: format(value, ".2f" if cash else ".0f") for name, value in amounts.items()}


@dataclass(frozen=True)
class Packet:
    """Canonical JSON is immutable; a proposal is bound to its exact fingerprint."""

    canonical: str

    @property
    def packet_id(self) -> str:
        return hashlib.sha256(self.canonical.encode()).hexdigest()

    def data(self) -> dict[str, object]:
        result: dict[str, object] = json.loads(self.canonical)
        return result


def build_packet(split: str, row: Mapping[str, object]) -> Packet:
    if split not in {"development", "validation"}:
        raise ValueError("Unsupported operational split")
    run, item, decision = (identity(row, name) for name in ("run_id", "item_id", "decision_hash"))
    reason, severity = (string(row, name) for name in ("reason", "severity"))
    rule = RULES.get(reason)
    if rule is None or severity != rule[0]:
        raise ValueError("Unknown reason or inconsistent severity")
    tid = string(row, "transfer_id")
    eligibility = string(row, "eligibility")
    if eligibility not in {"ELIGIBLE_IN_PRINCIPLE", "REVIEW", "REJECT"}:
        raise ValueError("Unknown eligibility")
    if row.get("closure_authorised") is not False:
        raise ValueError("Unexpected closure authority")
    payload = row.get("transfer_payload")
    if not isinstance(payload, dict) or payload.get("transfer_id") != tid:
        raise ValueError("Transfer assessment identity mismatch")
    if payload.get("eligibility") != eligibility:
        raise ValueError("Eligibility evidence mismatch")
    refs = [f"investigation:{item}", f"transfer-assessment:{tid}"]
    facts: dict[str, object] = {
        "eligibility": eligibility,
        "eligibility_reasons": string_list(payload.get("eligibility_reasons")),
        "deadline_clock_status": "MISSING_CLOCK_EVIDENCE",
        "official_transfer_due": None,
    }
    # The frozen baseline contains no evidenced transfer deadline clocks.
    # Instruction settlement due dates are a distinct concept.
    iid = row.get("instruction_id")
    if iid is None:
        if reason not in {"ELIGIBILITY_REVIEW", "ELIGIBILITY_REJECT"} or reason != (
            "ELIGIBILITY_" + eligibility
        ):
            raise ValueError("Eligibility investigation mismatch")
    else:
        if (
            not isinstance(iid, str)
            or not iid
            or row.get("leg_transfer_id") != tid
            or row.get("outcome") != reason
            or row.get("financial_match") is not False
            or reason.startswith("ELIGIBILITY_")
        ):
            raise ValueError("Instruction investigation mismatch")
        leg = row.get("instruction_payload")
        if (
            not isinstance(leg, dict)
            or leg.get("instruction_id") != iid
            or leg.get("transfer_id") != tid
            or leg.get("outcome") != reason
        ):
            raise ValueError("Instruction assessment identity mismatch")
        asset_type = string(row, "asset_type")
        instrument, currency = row.get("instrument_id"), row.get("currency")
        cash = asset_type == "CASH"
        if cash:
            if instrument is not None or currency != "GBP":
                raise ValueError("Invalid cash identity")
        elif (
            asset_type not in {"EQUITY", "ETF"}
            or not isinstance(instrument, str)
            or not instrument
            or currency is not None
        ):
            raise ValueError("Invalid security identity")
        refs.append(f"instruction-assessment:{iid}")
        facts["instruction"] = {
            "instruction_id": iid,
            "asset_type": asset_type,
            "instrument_id": instrument,
            "currency": currency,
            "unit": "GBP" if cash else "shares",
            "outcome": reason,
            "amounts": exact_amounts(row, cash),
            "source_delivery_ids": string_list(leg.get("evidence_ids")),
            "issues": string_list(leg.get("issues")),
        }
    return Packet(
        encode(
            {
                "scope": "synthetic_snapshot",
                "policy_version": POLICY_VERSION,
                "split": split,
                "run_id": run,
                "decision_hash": decision,
                "item_id": item,
                "transfer_id": tid,
                "reason": reason,
                "severity": severity,
                "facts": facts,
                "evidence_ids": refs,
                "allowed_actions": list(rule[1:]),
                "financial_closure_authorised": False,
            }
        )
    )


def baseline_proposal(packet: Packet) -> dict[str, object]:
    data = packet.data()
    return {
        "packet_id": packet.packet_id,
        "action": RULES[string(data, "reason")][1],
        "evidence_ids": data["evidence_ids"],
    }


def validate_proposal(packet: Packet, candidate: object) -> dict[str, object]:
    """Only accept a closed action vocabulary and the exact evidence scope; no model prose."""
    data = packet.data()
    if not isinstance(candidate, dict) or set(candidate) != {"packet_id", "action", "evidence_ids"}:
        raise ValueError("Invalid advisory output schema")
    action = candidate.get("action")
    rule = RULES[string(data, "reason")]
    if (
        candidate.get("packet_id") != packet.packet_id
        or not isinstance(action, str)
        or action not in rule[1:]
        or candidate.get("evidence_ids") != data["evidence_ids"]
    ):
        raise ValueError("Unsupported action or evidence reference")
    return {
        "packet_id": packet.packet_id,
        "action": action,
        "evidence_ids": data["evidence_ids"],
        "recommendation": ACTIONS[action],
        "reason": data["reason"],
        "severity": data["severity"],
        "advisory_only": True,
        "financial_closure_authorised": False,
    }


def evaluate_candidate(packet: Packet, candidate: object) -> dict[str, object]:
    """Fallback is explicitly recorded and never counted as accepted model output."""
    try:
        result = validate_proposal(packet, candidate)
    except ValueError:
        return {
            "candidate_accepted": False,
            "mode": "deterministic_fallback",
            "advice": validate_proposal(packet, baseline_proposal(packet)),
        }
    return {"candidate_accepted": True, "mode": "validated_candidate", "advice": result}
