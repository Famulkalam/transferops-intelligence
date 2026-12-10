"""Independently specified matching and reversal scenarios."""

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest

from transferops.operations.advanced import Evidence, PilotResult, run_pilot
from transferops.operations.reconciliation import Instruction, Movement

NOW = datetime(2026, 1, 1, tzinfo=UTC)
CUT = NOW + timedelta(days=10)


def instruction(iid: str = "I1", *, outbound: bool = False, cash: bool = False) -> Instruction:
    return Instruction(
        iid,
        "A",
        "OUTBOUND" if outbound else "INBOUND",
        None if cash else "SYN",
        "GBP" if cash else None,
        "CP",
        Decimal(100),
        NOW,
        CUT,
        CUT,
    )


def event(i: Instruction, name: str, value: str, *, external: bool = True) -> Movement:
    stream = (
        "settlement_events"
        if external
        else ("cash_movements" if i.currency else "custody_movements")
    )
    return Movement(
        name,
        stream,
        "CP" if external else stream.upper(),
        name,
        i.instruction_id,
        i.account_id,
        i.direction,
        i.instrument_id,
        i.currency,
        Decimal(value),
        NOW + timedelta(days=1),
        NOW + timedelta(days=2),
    )


def run(
    inst: list[Instruction],
    items: list[Evidence],
    refs: dict[tuple[str, str, str], tuple[str, ...]] | None = None,
) -> PilotResult:
    return run_pilot(inst, items, refs or {}, effective_cutoff=CUT, ingestion_cutoff=CUT)


def test_explicit_and_unique_composite() -> None:
    i = instruction()
    a = event(i, "ext", "100")
    b = replace(event(i, "int", "100", external=False), instruction_ref="")
    r = run([i], [Evidence(a), Evidence(b)])
    assert r.assessments[0].financial_match
    assert [d.outcome for d in r.decisions] == ["EXPLICIT_REFERENCE", "UNIQUE_COMPOSITE"]
    assert not r.review_required and not r.closure_authorised


def test_external_reference_disambiguates() -> None:
    i, j = instruction(), instruction("I2")
    m = replace(event(i, "ext", "100"), instruction_ref="")
    r = run([i, j], [Evidence(m, "R")], {(m.stream, "CP", "R"): ("I1",)})
    assert r.decisions[0].outcome == "EXTERNAL_REFERENCE"
    assert r.assessments[0].external == 100 and r.assessments[1].external == 0


def test_ambiguous_amount_does_not_disambiguate() -> None:
    i, j = instruction(), replace(instruction("I2"), expected=Decimal(200))
    m = replace(event(i, "ext", "100"), instruction_ref="")
    r = run([i, j], [Evidence(m)])
    assert r.decisions[0].outcome == "AMBIGUOUS_MATCH"
    assert r.decisions[0].candidates == ("I1", "I2")
    assert all(a.external == 0 and not a.financial_match for a in r.assessments)
    assert r.review_required


@pytest.mark.parametrize(
    "case",
    ["bad_explicit", "unknown_external", "contradictory", "unknown_account"],
)
def test_no_unsafe_fallback(case: str) -> None:
    i = instruction()
    m = event(i, "ext", "100")
    refs: dict[tuple[str, str, str], tuple[str, ...]] = {}
    external_ref: str | None = None
    if case == "bad_explicit":
        m = replace(m, instruction_ref="missing")
    elif case == "unknown_external":
        m = replace(m, instruction_ref="")
        external_ref = "unknown"
    elif case == "contradictory":
        external_ref = "R"
        refs[(m.stream, "CP", "R")] = ("I2",)
    else:
        m = replace(m, account_id="wrong", instruction_ref="")
    r = run([i], [Evidence(m, external_ref)], refs)
    assert r.review_required and not r.closure_authorised
    assert r.assessments[0].external == 0
    assert r.decisions[0].outcome == (
        "UNMATCHED_EVIDENCE" if case == "unknown_account" else "REFERENCE_CONFLICT"
    )


def test_identical_and_conflicting_replays() -> None:
    i = instruction()
    a = event(i, "ext", "100")
    b = event(i, "int", "100", external=False)
    replay = replace(a, delivery_id="z")
    r = run([i], [Evidence(a), Evidence(b), Evidence(replay)])
    assert r.assessments[0].financial_match and r.assessments[0].external == 100
    assert r.decisions[-1].outcome == "IDENTICAL_REPLAY"
    conflict = replace(replay, value=Decimal(90))
    r = run([i], [Evidence(a), Evidence(b), Evidence(conflict)])
    assert r.review_required and r.assessments[0].external == 0
    assert not r.assessments[0].financial_match
    assert sum(d.outcome == "CONFLICTING_EVENT" for d in r.decisions) == 2


@pytest.mark.parametrize(
    "outbound,cash",
    [(False, False), (True, False), (True, True), (False, True)],
)
def test_linked_reversal(outbound: bool, cash: bool) -> None:
    i = instruction(outbound=outbound, cash=cash)
    a = event(i, "ext", "100")
    b = event(i, "int", "-100" if outbound else "100", external=False)
    amount = "30.25" if cash else "30"
    ext_rev = event(i, "rev-ext", f"-{amount}")
    int_rev = event(i, "rev-int", amount if outbound else f"-{amount}", external=False)
    items = [
        Evidence(a),
        Evidence(b),
        Evidence(ext_rev, reversal_of="ext"),
        Evidence(int_rev, reversal_of="int"),
    ]
    r = run([i], items)
    net = Decimal(100) - Decimal(amount)
    result = r.assessments[0]
    assert (result.external, result.internal, result.residual_cross) == (net, net, Decimal(0))
    assert result.residual_external == result.residual_internal == Decimal(amount)
    assert result.outcome == "OVERDUE_PARTIAL"
    assert sum(d.outcome == "REVERSAL_APPLIED" for d in r.decisions) == 2
    assert run([i], list(reversed(items))) == r


def test_reversal_replay_and_cumulative_excess() -> None:
    i = instruction()
    a = event(i, "ext", "100")
    r1 = Evidence(event(i, "rev1", "-60"), reversal_of="ext")
    replay = replace(r1, movement=replace(r1.movement, delivery_id="z"))
    r2 = Evidence(event(i, "rev2", "-41"), reversal_of="ext")
    r = run([i], [Evidence(a), r1, replay, r2])
    assert r.assessments[0].external == 40 and r.review_required
    assert {d.outcome for d in r.decisions} == {
        "EXPLICIT_REFERENCE",
        "REVERSAL_APPLIED",
        "OVER_REVERSAL",
        "IDENTICAL_REPLAY",
    }


@pytest.mark.parametrize(
    "fault",
    ["missing", "wrong_identity", "wrong_sign", "before_original", "chain"],
)
def test_invalid_reversal(fault: str) -> None:
    i = instruction()
    a = event(i, "ext", "100")
    rev = event(i, "rev", "-20")
    link = "ext"
    if fault == "missing":
        link = "missing"
    elif fault == "wrong_identity":
        rev = replace(rev, account_id="wrong")
    elif fault == "wrong_sign":
        rev = replace(rev, value=Decimal(20))
    elif fault == "before_original":
        rev = replace(rev, effective_at=NOW, ingested_at=NOW)
    else:
        link = "rev"
    r = run([i], [Evidence(a), Evidence(rev, reversal_of=link)])
    assert r.review_required and r.assessments[0].external == 100
    assert not r.closure_authorised
    assert r.decisions[1].outcome.startswith("REVERSAL_")


def test_cutoff_ignores_future_reversal_until_visible() -> None:
    i = instruction()
    a = event(i, "ext", "100")
    b = event(i, "int", "100", external=False)
    rev = replace(event(i, "rev", "-50"), ingested_at=CUT + timedelta(days=1))
    items = [Evidence(a), Evidence(b), Evidence(rev, reversal_of="ext")]
    r = run([i], items)
    assert r.assessments[0].financial_match
    assert r.decisions[-1].outcome == "OUTSIDE_CUTOFF"
    assert not r.closure_authorised


def test_invalid_population() -> None:
    i = instruction()
    with pytest.raises(ValueError, match="duplicate instruction"):
        run([i, i], [])
    a = Evidence(event(i, "x", "100"))
    with pytest.raises(ValueError, match="duplicate delivery"):
        run([i], [a, a])


def test_full_linked_reversal_conserves_quantity() -> None:
    i = instruction()
    a = event(i, "ext", "100")
    b = event(i, "int", "100", external=False)
    r = run(
        [i],
        [
            Evidence(a),
            Evidence(b),
            Evidence(event(i, "rev1", "-100"), reversal_of="ext"),
            Evidence(event(i, "rev2", "-100", external=False), reversal_of="int"),
        ],
    )
    result = r.assessments[0]
    assert (result.external, result.internal) == (Decimal(0), Decimal(0))
    assert result.residual_external == result.residual_internal == Decimal(100)
    assert result.outcome == "OVERDUE_NO_SETTLEMENT"
    assert not r.closure_authorised


def test_invalid_timestamps_and_source_events() -> None:
    i = instruction()
    invalid = replace(event(i, "x", "100"), effective_at=NOW.replace(tzinfo=None))
    absent_id = replace(event(i, "y", "100"), source_event_id="")
    bad_amount = event(i, "z", "100.1")
    r = run([i], [Evidence(invalid), Evidence(absent_id), Evidence(bad_amount)])
    assert r.review_required and r.assessments[0].external == 0
    assert [d.outcome for d in r.decisions] == [
        "INVALID_TIMESTAMP",
        "INVALID_EVENT",
        "INVALID_ORIGINAL",
    ]
    with pytest.raises(ValueError, match="Timezone-aware"):
        run_pilot([i], [], {}, effective_cutoff=NOW.replace(tzinfo=None), ingestion_cutoff=CUT)
