"""Fail-closed matching and linked reversal pilot; no lifecycle writes."""

from collections import defaultdict
from dataclasses import dataclass, replace
from datetime import datetime
from decimal import Decimal

from transferops.operations.reconciliation import (
    ZERO,
    Assessment,
    Instruction,
    Movement,
    assess,
    aware,
    classify,
    exact,
)


@dataclass(frozen=True)
class Evidence:
    movement: Movement
    external_reference: str | None = None
    reversal_of: str | None = None

    @property
    def payload(self) -> tuple[object, ...]:
        return (*self.movement.payload, self.external_reference, self.reversal_of)


@dataclass(frozen=True)
class Decision:
    delivery_id: str
    outcome: str
    instruction_id: str | None
    candidates: tuple[str, ...] = ()


@dataclass(frozen=True)
class PilotResult:
    assessments: tuple[Assessment, ...]
    decisions: tuple[Decision, ...]
    review_required: bool
    # No approval/position/documentation history in the pilot.
    closure_authorised: bool = False


def compatible(inst: Instruction, event: Movement) -> bool:
    stream = "cash_movements" if inst.currency else "custody_movements"
    source_ok = (
        event.source_system == inst.counterparty_id
        if event.stream == "settlement_events"
        else event.stream == stream and event.source_system == stream.upper()
    )
    return (
        source_ok
        and event.account_id == inst.account_id
        and event.direction == inst.direction
        and event.instrument_id == inst.instrument_id
        and event.currency == inst.currency
        and inst.requested_at <= event.effective_at
    )


def normalized(event: Movement) -> Decimal:
    if event.stream != "settlement_events" and event.direction == "OUTBOUND":
        return -event.value
    return event.value


def run_pilot(
    instructions: list[Instruction],
    evidence: list[Evidence],
    reference_index: dict[tuple[str, str, str], tuple[str, ...]],
    *,
    effective_cutoff: datetime,
    ingestion_cutoff: datetime,
) -> PilotResult:
    """Resolve explicit, registered external, then unique composite references.

    The composite uses identity and event time, never an amount-only match.
    Unknown or contradictory references do not fall back. Any unresolved visible
    evidence blocks pilot-level clearance. Valid reversals reduce only their
    linked original, within the same stream and source. No state writes occur.
    """
    by_id = {inst.instruction_id: inst for inst in instructions}
    if not instructions or len(by_id) != len(instructions):
        raise ValueError("Empty or duplicate instruction population")
    if not aware(effective_cutoff) or not aware(ingestion_cutoff):
        raise ValueError("Timezone-aware cutoffs required")
    for inst in instructions:
        assess(inst, [], effective_cutoff, ingestion_cutoff)
    delivery_ids = {e.movement.delivery_id for e in evidence}
    if len(delivery_ids) != len(evidence) or "" in delivery_ids:
        raise ValueError("Empty or duplicate delivery identity")
    decisions: dict[str, Decision] = {}
    groups: dict[tuple[str, str, str], list[Evidence]] = defaultdict(list)
    accepted: dict[tuple[str, str, str], tuple[Evidence, Instruction]] = {}
    remaining: dict[tuple[str, str, str], Decimal] = {}
    issues: dict[str, set[str]] = defaultdict(set)
    global_review = False

    def reject(item: Evidence, reason: str, candidates: tuple[str, ...] = ()) -> None:
        nonlocal global_review
        global_review = True
        decisions[item.movement.delivery_id] = Decision(
            item.movement.delivery_id,
            reason,
            None,
            candidates,
        )
        for iid in candidates:
            if iid in by_id:
                issues[iid].add(reason)

    for item in evidence:
        ev = item.movement
        if not aware(ev.effective_at) or not aware(ev.ingested_at):
            reject(item, "INVALID_TIMESTAMP")
        elif ev.effective_at > effective_cutoff or ev.ingested_at > ingestion_cutoff:
            decisions[ev.delivery_id] = Decision(ev.delivery_id, "OUTSIDE_CUTOFF", None)
        elif ev.ingested_at < ev.effective_at or not ev.source_event_id:
            reject(item, "INVALID_EVENT")
        else:
            groups[ev.identity].append(item)

    canonical: list[Evidence] = []
    duplicates: dict[str, list[Evidence]] = {}
    for items in groups.values():
        ordered = sorted(items, key=lambda item: item.movement.delivery_id)
        first = ordered[0]
        if any(item.payload != first.payload for item in ordered[1:]):
            for item in ordered:
                candidates = tuple(
                    sorted(i.instruction_id for i in instructions if compatible(i, item.movement))
                )
                reject(item, "CONFLICTING_EVENT", candidates)
        else:
            canonical.append(first)
            duplicates[first.movement.delivery_id] = ordered[1:]

    def route(item: Evidence) -> tuple[Instruction | None, str, tuple[str, ...]]:
        ev = item.movement
        candidates = tuple(sorted(i.instruction_id for i in instructions if compatible(i, ev)))
        registered = None
        if item.external_reference is not None:
            key = ev.stream, ev.source_system, item.external_reference
            registered = reference_index.get(key, ())
        if ev.instruction_ref:
            iid = ev.instruction_ref
            if iid not in candidates or (registered is not None and registered != (iid,)):
                return None, "REFERENCE_CONFLICT", tuple(sorted(set(candidates) | {iid}))
            return by_id[iid], "EXPLICIT_REFERENCE", (iid,)
        if registered is not None:
            if len(registered) != 1 or registered[0] not in candidates:
                return None, "REFERENCE_CONFLICT", candidates
            return by_id[registered[0]], "EXTERNAL_REFERENCE", registered
        if len(candidates) == 1:
            return by_id[candidates[0]], "UNIQUE_COMPOSITE", candidates
        return None, "AMBIGUOUS_MATCH" if candidates else "UNMATCHED_EVIDENCE", candidates

    originals = [item for item in canonical if item.reversal_of is None]
    for item in originals:
        ev = item.movement
        candidate_inst, reason, candidates = route(item)
        if candidate_inst is None:
            reject(item, reason, candidates)
            continue
        inst = candidate_inst
        # Reuse the baseline's full explicit-reference contract for original movements.
        checked = assess(
            inst,
            [replace(ev, instruction_ref=inst.instruction_id)],
            effective_cutoff,
            ingestion_cutoff,
        )
        if checked.issues:
            reject(item, "INVALID_ORIGINAL", candidates)
            continue
        accepted[ev.identity] = (item, inst)
        remaining[ev.identity] = normalized(ev)
        decisions[ev.delivery_id] = Decision(ev.delivery_id, reason, inst.instruction_id)

    reversal_ids: dict[str, list[str]] = defaultdict(list)
    reversals = sorted(
        (item for item in canonical if item.reversal_of is not None),
        key=lambda item: (
            item.movement.effective_at,
            item.movement.ingested_at,
            item.movement.delivery_id,
        ),
    )
    for item in reversals:
        ev = item.movement
        link = ev.stream, ev.source_system, item.reversal_of or ""
        original = accepted.get(link)
        if original is None:
            reject(item, "REVERSAL_ORIGINAL_MISSING")
            continue
        old, inst = original
        old_event = old.movement
        iid = inst.instruction_id
        # A reversal inherits the established original assignment, never amount matching.
        registered = reference_index.get(
            (ev.stream, ev.source_system, item.external_reference or ""), ()
        )
        valid = (
            compatible(inst, ev)
            and (not ev.instruction_ref or ev.instruction_ref == iid)
            and (item.external_reference is None or registered == (iid,))
            and ev.effective_at >= old_event.effective_at
            and ev.ingested_at >= old_event.ingested_at
            and exact(ev.value, inst.currency is not None)
            and normalized(ev) < ZERO
        )
        if not valid:
            reject(item, "REVERSAL_IDENTITY_OR_SIGN_INVALID", (iid,))
            continue
        amount = -normalized(ev)
        if amount > remaining[link]:
            reject(item, "OVER_REVERSAL", (iid,))
            continue
        remaining[link] -= amount
        reversal_ids[iid].append(ev.delivery_id)
        decisions[ev.delivery_id] = Decision(ev.delivery_id, "REVERSAL_APPLIED", iid)

    # Preserve each observed delivery in the decision ledger, including replays.
    for first_id, items in duplicates.items():
        original_decision = decisions[first_id]
        for item in items:
            ev = item.movement
            decisions[ev.delivery_id] = Decision(
                ev.delivery_id,
                "IDENTICAL_REPLAY",
                original_decision.instruction_id,
                original_decision.candidates,
            )
    totals: dict[str, tuple[Decimal, Decimal]] = defaultdict(lambda: (ZERO, ZERO))
    used: dict[str, list[str]] = defaultdict(list)
    for key, (item, inst) in accepted.items():
        iid = inst.instruction_id
        ext, internal = totals[iid]
        if item.movement.stream == "settlement_events":
            ext += remaining[key]
        else:
            internal += remaining[key]
        totals[iid] = ext, internal
        used[iid].append(item.movement.delivery_id)
    results: list[Assessment] = []
    for iid, inst in sorted(by_id.items()):
        ext, internal = totals[iid]
        flags = tuple(sorted(issues[iid]))
        outcome = (
            "REVIEW_REQUIRED"
            if flags
            else classify(
                inst.expected,
                ext,
                internal,
                effective_cutoff < inst.due_at,
            )
        )
        results.append(
            Assessment(
                iid,
                inst.expected,
                ext,
                internal,
                inst.expected - ext,
                inst.expected - internal,
                ext - internal,
                outcome,
                tuple(sorted(used[iid] + reversal_ids[iid])),
                flags,
            )
        )
    if set(decisions) != delivery_ids:
        raise RuntimeError("Delivery decision population not conserved")
    return PilotResult(
        tuple(results),
        tuple(decisions[i] for i in sorted(decisions)),
        global_review,
    )
