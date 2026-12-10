"""Pure, fail-closed policy and lifecycle decisions; no database state mutation."""

import csv
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path


@dataclass(frozen=True)
class Route:
    source: str
    destination: str
    direction: str
    method: str
    extent: str


@dataclass(frozen=True)
class Eligibility:
    decision: str
    policy_id: str
    reasons: tuple[str, ...]


def route_policy(path: Path, route: Route) -> tuple[str, str]:
    values = (route.source, route.destination, route.direction, route.method, route.extent)
    valid = ({"INVEST", "STOCKS_ISA", "CASH_ISA"},) * 2 + (
        {"INBOUND", "OUTBOUND"},
        {"IN_SPECIE", "CASH", "MIXED"},
        {"FULL", "PARTIAL"},
    )
    if any(value not in allowed for value, allowed in zip(values, valid, strict=True)):
        raise ValueError("Unsupported route")
    keys = ("source_account", "destination_account", "direction", "transfer_method", "extent")
    with path.open(newline="", encoding="utf-8") as file:
        rows = [
            r
            for r in csv.DictReader(file)
            if all(r[k] in {"ANY", v} for k, v in zip(keys, values, strict=True))
        ]
    if len(rows) != 1 or rows[0]["decision"] not in {"ALLOW", "REJECT"}:
        raise ValueError("Missing or ambiguous policy")
    return rows[0]["policy_id"], rows[0]["decision"]


def eligibility(
    policy: Path,
    route: Route,
    *,
    ownership: bool,
    authorised: bool,
    provider_capability: bool,
    positions_valid: bool,
    asset_profile_valid: bool,
    complete_portfolio_evidence: bool,
) -> Eligibility:
    policy_id, decision = route_policy(policy, route)
    if decision == "REJECT":
        return Eligibility("REJECT", policy_id, ("PROHIBITED_ROUTE",))
    if not ownership or not asset_profile_valid:
        return Eligibility("REJECT", policy_id, ("OWNERSHIP_OR_ASSET_PROFILE_INVALID",))
    reasons = []
    for passed, reason in (
        (authorised, "AUTHORISATION_MISSING"),
        (provider_capability, "PROVIDER_CAPABILITY_UNKNOWN"),
        (positions_valid, "POSITION_EVIDENCE_INSUFFICIENT"),
        (route.extent != "FULL" or complete_portfolio_evidence, "FULL_PORTFOLIO_EVIDENCE_MISSING"),
    ):
        if not passed:
            reasons.append(reason)
    return Eligibility("REVIEW" if reasons else "ELIGIBLE_IN_PRINCIPLE", policy_id, tuple(reasons))


def automatic_approval(
    notified_at: datetime | None,
    now: datetime,
    *,
    enabled: bool,
    disputed: bool,
    other_guards_valid: bool,
) -> bool:
    return (
        enabled
        and not disputed
        and other_guards_valid
        and notified_at is not None
        and notified_at.utcoffset() is not None
        and now.utcoffset() is not None
        and now.astimezone(UTC) >= notified_at.astimezone(UTC) + timedelta(hours=24)
    )


@dataclass(frozen=True)
class GuardEvidence:
    request_recorded: bool = False
    eligible: bool = False
    authorised: bool = False
    rejection_confirmed: bool = False
    provider_accepted: bool = False
    approval_valid: bool = False
    settlement_authorised: bool = False
    cancellation_window_confirmed: bool = False
    movements_exist: bool = False
    partial_delivery_valid: bool = False
    financial_controls_valid: bool = False
    administrative_controls_valid: bool = False
    reversal_valid: bool = False
    material_new_evidence: bool = False

    def permits(self, guard: str) -> bool:
        checks = {
            "REQUEST_RECORDED": self.request_recorded,
            "ELIGIBILITY_AND_AUTHORISATION_VALID": self.eligible and self.authorised,
            "CONFIRMED_REJECTION_REASON": self.rejection_confirmed,
            "PROVIDER_AND_APPROVAL_EVIDENCE_VALID": (
                self.eligible and self.authorised and self.provider_accepted and self.approval_valid
            ),
            "AUTHORISED_SETTLEMENT": (
                self.eligible
                and self.authorised
                and self.provider_accepted
                and self.approval_valid
                and self.settlement_authorised
            ),
            "CANCELLATION_ELIGIBLE": (
                self.cancellation_window_confirmed and not self.movements_exist
            ),
            "VALID_PARTIAL_DELIVERY": self.partial_delivery_valid,
            "ALL_FINANCIAL_CONTROLS_VALID": self.financial_controls_valid,
            "VALID_REVERSAL_REMOVES_PARTIAL_DELIVERY": self.reversal_valid,
            "ALL_ADMINISTRATIVE_CONTROLS_VALID": (
                self.financial_controls_valid and self.administrative_controls_valid
            ),
            "MATERIAL_NEW_EVIDENCE": self.material_new_evidence,
        }
        return checks.get(guard, False)


@dataclass(frozen=True)
class Transition:
    transition_id: str
    previous: str
    resulting: str
    event: str


def transition(path: Path, state: str, event: str, evidence: GuardEvidence) -> Transition:
    with path.open(newline="", encoding="utf-8") as file:
        rows = [r for r in csv.DictReader(file) if r["from_state"] == state and r["event"] == event]
    if len(rows) != 1:
        raise ValueError("Illegal or ambiguous state-event transition")
    row = rows[0]
    if not evidence.permits(row["guard"]):
        raise ValueError(f"Transition guard failed: {row['guard']}")
    return Transition(row["transition_id"], state, row["to_state"], event)
