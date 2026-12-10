"""Exact per-instruction reconciliation of canonical financial evidence."""

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

ZERO = Decimal(0)
CRITICAL = frozenset(
    {
        "QUANTITY_OR_AMOUNT_MISMATCH",
        "OVER_DELIVERY",
        "MISSING_INTERNAL_POSTING",
        "MISSING_EXTERNAL_EVIDENCE",
        "IDENTITY_MISMATCH",
        "CONFLICTING_EVENT",
    }
)


@dataclass(frozen=True)
class Instruction:
    instruction_id: str
    account_id: str
    direction: str
    instrument_id: str | None
    currency: str | None
    counterparty_id: str
    expected: Decimal
    requested_at: datetime
    due_at: datetime
    observation_at: datetime


@dataclass(frozen=True)
class Movement:
    delivery_id: str
    stream: str
    source_system: str
    source_event_id: str
    instruction_ref: str
    account_id: str
    direction: str
    instrument_id: str | None
    currency: str | None
    value: Decimal
    effective_at: datetime
    ingested_at: datetime

    @property
    def identity(self) -> tuple[str, str, str]:
        return self.stream, self.source_system, self.source_event_id

    @property
    def payload(self) -> tuple[object, ...]:
        return (
            self.instruction_ref,
            self.account_id,
            self.direction,
            self.instrument_id,
            self.currency,
            self.value,
            self.effective_at,
            self.ingested_at,
        )


@dataclass(frozen=True)
class Assessment:
    instruction_id: str
    expected: Decimal
    external: Decimal
    internal: Decimal
    residual_external: Decimal
    residual_internal: Decimal
    residual_cross: Decimal
    outcome: str
    evidence_ids: tuple[str, ...]
    issues: tuple[str, ...] = ()

    @property
    def financial_match(self) -> bool:
        return self.outcome == "MATCHED" and not self.issues


def exact(value: Decimal, cash: bool) -> bool:
    if not isinstance(value, Decimal) or not value.is_finite():
        return False
    if abs(value) >= Decimal("1000000000000"):
        return False
    return value == value.quantize(Decimal("0.01") if cash else Decimal(1))


def aware(value: datetime) -> bool:
    return isinstance(value, datetime) and value.utcoffset() is not None


def classify(expected: Decimal, external: Decimal, internal: Decimal, before_due: bool) -> str:
    if external > expected or internal > expected:
        return "OVER_DELIVERY"
    if external == internal == expected:
        return "MATCHED"
    if external == internal == ZERO:
        return "AWAITING_SETTLEMENT" if before_due else "OVERDUE_NO_SETTLEMENT"
    if internal == ZERO:
        return "MISSING_INTERNAL_POSTING"
    if external == ZERO:
        return "MISSING_EXTERNAL_EVIDENCE"
    if external != internal:
        return "QUANTITY_OR_AMOUNT_MISMATCH"
    return "PARTIALLY_SETTLED" if before_due else "OVERDUE_PARTIAL"


def assess(
    instruction: Instruction,
    movements: list[Movement],
    effective_cutoff: datetime | None = None,
    ingestion_cutoff: datetime | None = None,
) -> Assessment:
    """Use explicit reference only; do not grant closure from zero residuals alone."""
    inst = instruction
    cash = inst.currency is not None
    effective = effective_cutoff if effective_cutoff is not None else inst.observation_at
    ingestion = ingestion_cutoff if ingestion_cutoff is not None else inst.observation_at
    if (
        not exact(inst.expected, cash)
        or inst.expected <= ZERO
        or inst.direction not in {"INBOUND", "OUTBOUND"}
        or (cash and (inst.currency != "GBP" or inst.instrument_id is not None))
        or (not cash and not inst.instrument_id)
    ):
        raise ValueError("Invalid instruction contract")
    if not all(
        aware(t)
        for t in (inst.requested_at, inst.due_at, inst.observation_at, effective, ingestion)
    ):
        raise ValueError("Timezone-aware cutoffs required")
    if (
        inst.due_at < inst.requested_at
        or inst.observation_at < inst.requested_at
        or effective < inst.requested_at
        or ingestion < inst.requested_at
        or effective > inst.observation_at
        or ingestion > inst.observation_at
    ):
        raise ValueError("Cutoff outside supported observation window")
    external = internal = ZERO
    seen: dict[tuple[str, str, str], tuple[object, ...]] = {}
    used: list[str] = []
    issues: set[str] = set()
    for event in sorted(movements, key=lambda m: m.delivery_id):
        if not aware(event.effective_at) or not aware(event.ingested_at):
            issues.add("INVALID_TIMESTAMP")
            continue
        if event.effective_at > effective or event.ingested_at > ingestion:
            continue
        if event.effective_at < inst.requested_at or event.ingested_at < event.effective_at:
            issues.add("INVALID_TIMESTAMP")
            continue
        is_external = event.stream == "settlement_events"
        expected_stream = "cash_movements" if cash else "custody_movements"
        if (
            event.instruction_ref != inst.instruction_id
            or event.account_id != inst.account_id
            or event.direction != inst.direction
            or event.instrument_id != inst.instrument_id
            or event.currency != inst.currency
            or not event.delivery_id
            or not event.source_event_id
            or (is_external and event.source_system != inst.counterparty_id)
            or (
                not is_external
                and (
                    event.stream != expected_stream
                    or event.source_system != expected_stream.upper()
                )
            )
        ):
            issues.add("IDENTITY_MISMATCH")
            continue
        if not exact(event.value, cash):
            issues.add("INVALID_AMOUNT")
            continue
        normalised = (
            -event.value if not is_external and inst.direction == "OUTBOUND" else event.value
        )
        if normalised <= ZERO:
            issues.add("UNSUPPORTED_MOVEMENT_SIGN")
            continue
        if event.identity in seen:
            if seen[event.identity] != event.payload:
                issues.add("CONFLICTING_EVENT")
            continue
        seen[event.identity] = event.payload
        used.append(event.delivery_id)
        if is_external:
            external += normalised
        else:
            internal += normalised
    if "CONFLICTING_EVENT" in issues:
        outcome = "CONFLICTING_EVENT"
    elif issues:
        outcome = "IDENTITY_MISMATCH"
    else:
        outcome = classify(inst.expected, external, internal, effective < inst.due_at)
    return Assessment(
        inst.instruction_id,
        inst.expected,
        external,
        internal,
        inst.expected - external,
        inst.expected - internal,
        external - internal,
        outcome,
        tuple(used),
        tuple(sorted(issues)),
    )
