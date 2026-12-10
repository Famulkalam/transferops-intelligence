"""Reference arithmetic and fail-closed lifecycle/matching controls."""

import csv
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from itertools import product
from pathlib import Path

import pytest

from transferops.operations.lifecycle import (
    GuardEvidence,
    Route,
    automatic_approval,
    eligibility,
    route_policy,
    transition,
)
from transferops.operations.reconciliation import Instruction, Movement, assess

ROOT = Path(__file__).resolve().parents[2]
POLICY = ROOT / "configs/transfer_eligibility.csv"
TRANSITIONS = ROOT / "configs/lifecycle_transitions.csv"
NOW = datetime(2026, 1, 1, tzinfo=UTC)


def instruction(cash: bool = False, outbound: bool = False) -> Instruction:
    return Instruction(
        "I",
        "A",
        "OUTBOUND" if outbound else "INBOUND",
        None if cash else "SYN",
        "GBP" if cash else None,
        "CP",
        Decimal(100),
        NOW,
        NOW + timedelta(days=10),
        NOW + timedelta(days=14),
    )


def event(inst: Instruction, value: str, external: bool, index: int = 0) -> Movement:
    stream = (
        "settlement_events"
        if external
        else ("cash_movements" if inst.currency else "custody_movements")
    )
    name = f"{stream}-{index}"
    return Movement(
        name,
        stream,
        "CP" if external else stream.upper(),
        name,
        inst.instruction_id,
        inst.account_id,
        inst.direction,
        inst.instrument_id,
        inst.currency,
        Decimal(value),
        NOW + timedelta(days=1),
        NOW + timedelta(days=2),
    )


with (ROOT / "tests/fixtures/reconciliation_reference.csv").open(newline="") as file:
    REFERENCES = list(csv.DictReader(file))


@pytest.mark.parametrize("row", REFERENCES, ids=[row["case_id"] for row in REFERENCES])
def test_independent_reference(row: dict[str, str]) -> None:
    inst = replace(
        instruction(row["unit"] == "GBP", row["direction"] == "OUTBOUND"),
        expected=Decimal(row["expected"]),
        observation_at=NOW + timedelta(days=7 if row["before_due"] == "true" else 14),
    )
    events = [
        event(inst, value, external, index)
        for external, field in ((True, "external_legs"), (False, "internal_signed_legs"))
        for index, value in enumerate(row[field].split(";"))
        if value
    ]
    result = assess(inst, events)
    assert result.outcome == row["expected_outcome"]
    assert result.residual_external == Decimal(row["residual_external"])
    assert result.residual_internal == Decimal(row["residual_internal"])
    assert result.residual_cross == Decimal(row["residual_cross"])


def test_replay_and_conflict() -> None:
    inst = instruction()
    ext, internal = event(inst, "100", True), event(inst, "100", False)
    duplicate = replace(ext, delivery_id="z")
    assert assess(inst, [ext, duplicate, internal]).financial_match
    conflict = replace(duplicate, value=Decimal(99))
    assert assess(inst, [ext, conflict, internal]).outcome == "CONFLICTING_EVENT"


@pytest.mark.parametrize(
    "attribute,value",
    [
        ("account_id", "WRONG"),
        ("instruction_ref", "WRONG"),
        ("instrument_id", "WRONG"),
        ("direction", "OUTBOUND"),
        ("source_system", "WRONG"),
        ("currency", "GBP"),
        ("source_event_id", ""),
        ("value", Decimal("100.1")),
        ("value", Decimal(-100)),
    ],
)
def test_invalid_evidence(attribute: str, value: object) -> None:
    inst = instruction()
    base = event(inst, "100", True)
    if attribute == "value":
        assert isinstance(value, Decimal)
        ext = replace(base, value=value)
    else:
        assert isinstance(value, str)
        match attribute:
            case "account_id":
                ext = replace(base, account_id=value)
            case "instruction_ref":
                ext = replace(base, instruction_ref=value)
            case "instrument_id":
                ext = replace(base, instrument_id=value)
            case "direction":
                ext = replace(base, direction=value)
            case "source_system":
                ext = replace(base, source_system=value)
            case "currency":
                ext = replace(base, currency=value)
            case "source_event_id":
                ext = replace(base, source_event_id=value)
            case _:
                raise AssertionError(f"Unexpected test attribute: {attribute}")
    assert not assess(inst, [ext, event(inst, "100", False)]).financial_match


def test_cutoffs_and_deadline_boundary() -> None:
    inst = instruction()
    ext, internal = event(inst, "60", True), event(inst, "60", False)
    cutoff = NOW + timedelta(days=1, hours=12)
    assert assess(inst, [ext, internal], ingestion_cutoff=cutoff).outcome == "OVERDUE_NO_SETTLEMENT"
    assert assess(inst, [ext, internal], effective_cutoff=cutoff).outcome == "PARTIALLY_SETTLED"
    assert assess(inst, [ext, internal], effective_cutoff=inst.due_at).outcome == "OVERDUE_PARTIAL"
    assert assess(inst, [ext, internal], effective_cutoff=NOW).outcome == "AWAITING_SETTLEMENT"


def test_invalid_instruction() -> None:
    with pytest.raises(ValueError, match="Invalid instruction"):
        assess(replace(instruction(), expected=Decimal(0)), [])
    with pytest.raises(ValueError, match="Timezone"):
        assess(instruction(), [], effective_cutoff=NOW.replace(tzinfo=None))


def test_all_routes() -> None:
    accounts = ("INVEST", "STOCKS_ISA", "CASH_ISA")
    allowed = rejected = 0
    for src, dst, direction, method, extent in product(
        accounts,
        accounts,
        ("INBOUND", "OUTBOUND"),
        ("IN_SPECIE", "CASH", "MIXED"),
        ("FULL", "PARTIAL"),
    ):
        _, decision = route_policy(POLICY, Route(src, dst, direction, method, extent))
        if "INVEST" in (src, dst):
            expected = src == dst and method == "IN_SPECIE"
        elif "CASH_ISA" in (src, dst):
            expected = method == "CASH"
        else:
            expected = method == "CASH" or direction == "INBOUND" or extent == "FULL"
        assert (decision == "ALLOW") == expected
        allowed += int(expected)
        rejected += int(not expected)
    assert (allowed, rejected) == (26, 82)


def test_eligibility_requires_evidence() -> None:
    route = Route("STOCKS_ISA", "STOCKS_ISA", "OUTBOUND", "MIXED", "FULL")
    args = dict(
        ownership=True,
        authorised=True,
        provider_capability=True,
        positions_valid=True,
        asset_profile_valid=True,
        complete_portfolio_evidence=False,
    )
    assert eligibility(POLICY, route, **args).decision == "REVIEW"
    args["complete_portfolio_evidence"] = True
    assert eligibility(POLICY, route, **args).decision == "ELIGIBLE_IN_PRINCIPLE"
    args["ownership"] = False
    assert eligibility(POLICY, route, **args).decision == "REJECT"
    assert eligibility(POLICY, replace(route, extent="PARTIAL"), **args).decision == "REJECT"


def test_approval_boundaries() -> None:
    args = dict(enabled=True, disputed=False, other_guards_valid=True)
    assert not automatic_approval(NOW, NOW + timedelta(hours=23, minutes=59), **args)
    assert automatic_approval(NOW, NOW + timedelta(hours=24), **args)
    assert not automatic_approval(None, NOW + timedelta(hours=24), **args)
    args["disputed"] = True
    assert not automatic_approval(NOW, NOW + timedelta(hours=25), **args)


def test_lifecycle_guards() -> None:
    ev = GuardEvidence(
        request_recorded=True,
        eligible=True,
        authorised=True,
        provider_accepted=True,
        approval_valid=True,
        settlement_authorised=True,
    )
    state = "REQUESTED"
    for trigger in (
        "START_VALIDATION",
        "VALIDATION_PASSED",
        "PROVIDER_ACCEPTED",
        "SETTLEMENT_STARTED",
    ):
        state = transition(TRANSITIONS, state, trigger, ev).resulting
    assert state == "IN_SETTLEMENT"
    with pytest.raises(ValueError, match="guard failed"):
        transition(TRANSITIONS, state, "FINANCIAL_CONTROLS_PASSED", ev)
    ev = replace(ev, financial_controls_valid=True)
    state = transition(TRANSITIONS, state, "FINANCIAL_CONTROLS_PASSED", ev).resulting
    with pytest.raises(ValueError, match="guard failed"):
        transition(TRANSITIONS, state, "ADMIN_CLOSURE_PASSED", ev)
    ev = replace(ev, administrative_controls_valid=True)
    assert transition(TRANSITIONS, state, "ADMIN_CLOSURE_PASSED", ev).resulting == "COMPLETED"
    assert (
        transition(
            TRANSITIONS, "COMPLETED", "CLOSURE_INVALIDATED", replace(ev, material_new_evidence=True)
        ).resulting
        == "IN_SETTLEMENT"
    )
    with pytest.raises(ValueError, match="Illegal"):
        transition(TRANSITIONS, "CANCELLED", "SETTLEMENT_STARTED", ev)
    with pytest.raises(ValueError, match="guard failed"):
        transition(
            TRANSITIONS,
            "ACCEPTED",
            "CANCEL_APPROVED",
            replace(ev, cancellation_window_confirmed=True, movements_exist=True),
        )
