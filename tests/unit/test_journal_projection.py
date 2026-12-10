"""Independent state and residual expectations for the journal pilot."""

import json
from dataclasses import replace
from datetime import timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from transferops.operations.advanced import Evidence
from transferops.operations.journal import (
    START,
    Command,
    command_data,
    definition,
    fixture_instructions,
    parse_command,
    project,
)
from transferops.operations.persistence import encode
from transferops.operations.reconciliation import Movement

ROOT = Path(__file__).resolve().parents[2]
CASE = "TEST-CASE"


def delivery(
    name: str,
    amount: str,
    *,
    internal: bool = False,
    reversal: str | None = None,
    fixture: str = "SECURITY",
    reference: bool = True,
) -> Command:
    i = fixture_instructions(CASE, fixture)[0]
    stream = (
        ("cash_movements" if i.currency else "custody_movements")
        if internal
        else ("settlement_events")
    )
    effective = START + timedelta(days=3 if reversal else 1)
    m = Movement(
        name,
        stream,
        stream.upper() if internal else i.counterparty_id,
        name,
        i.instruction_id if reference else "",
        i.account_id,
        i.direction,
        i.instrument_id,
        i.currency,
        Decimal(amount),
        effective,
        effective + timedelta(hours=1),
    )
    return Command("DELIVERY", Evidence(m, reversal_of=reversal))


def matched() -> list[Command]:
    return [delivery("E", "100"), delivery("I", "100", internal=True, reference=False)]


def doc() -> Command:
    return Command("DOCUMENT", document_id=f"{CASE}-DOC")


def test_initial_and_document_guard() -> None:
    assert project(CASE, "SECURITY", [], ROOT)["state"] == "IN_SETTLEMENT"
    assert project(CASE, "SECURITY", matched(), ROOT)["state"] == "RECONCILED"
    assert project(CASE, "SECURITY", [*matched(), doc()], ROOT)["state"] == "COMPLETED"
    assert project(CASE, "SECURITY", [doc()], ROOT)["state"] == "IN_SETTLEMENT"


def test_reversal_reopens_and_requires_new_document() -> None:
    commands = [*matched(), doc(), delivery("ER", "-25", reversal="E")]
    assert project(CASE, "SECURITY", commands, ROOT)["state"] == "IN_SETTLEMENT"
    commands.append(delivery("IR", "-25", internal=True, reversal="I"))
    result = project(CASE, "SECURITY", commands, ROOT)
    assert result["state"] == "PARTIALLY_SETTLED"
    assert result["document_recorded"] is False
    assessments = result["assessments"]
    assert isinstance(assessments, list)
    assert assessments[0]["residual_cross"] == Decimal(0)
    assert assessments[0]["residual_external"] == Decimal(25)
    history = result["transitions"]
    assert isinstance(history, list)
    assert any(row["event"] == "CLOSURE_INVALIDATED" for row in history)


def test_ambiguous_evidence_blocks_closure() -> None:
    result = project(
        CASE, "AMBIGUOUS", [delivery("E", "100", fixture="AMBIGUOUS", reference=False)], ROOT
    )
    assert result["review_required"] is True and result["state"] == "IN_SETTLEMENT"
    decisions = result["delivery_decisions"]
    assert isinstance(decisions, list)
    assert decisions[0]["outcome"] == "AMBIGUOUS_MATCH"


def test_outbound_cash_and_exact_residual() -> None:
    commands = [
        delivery("E", "100.25", fixture="CASH"),
        delivery("I", "-100.25", fixture="CASH", internal=True),
        doc(),
    ]
    result = project(CASE, "CASH", commands, ROOT)
    assert result["state"] == "COMPLETED"
    assessments = result["assessments"]
    assert isinstance(assessments, list)
    assert assessments[0]["external"] == Decimal("100.25")
    assert assessments[0]["internal"] == Decimal("100.25")


def test_conflicting_evidence_reopens() -> None:
    original = matched()[0]
    assert original.evidence is not None
    conflict = Command(
        "DELIVERY",
        Evidence(replace(original.evidence.movement, delivery_id="E2", value=Decimal(90))),
    )
    result = project(CASE, "SECURITY", [*matched(), doc(), conflict], ROOT)
    assert result["review_required"] is True and result["state"] == "IN_SETTLEMENT"


def test_roundtrip_commands_and_definition() -> None:
    for command in [*matched(), doc()]:
        assert parse_command(json.loads(encode(command_data(command)))) == command
    assert definition(CASE, "SECURITY", ROOT) == definition(CASE, "SECURITY", ROOT)


@pytest.mark.parametrize(
    "command", [Command("INVALID"), Command("DOCUMENT", document_id="WRONG"), Command("DELIVERY")]
)
def test_invalid_command(command: Command) -> None:
    with pytest.raises(ValueError):
        project(CASE, "SECURITY", [command], ROOT)


def test_duplicate_document_and_unknown_fixture() -> None:
    with pytest.raises(ValueError):
        project(CASE, "SECURITY", [doc(), doc()], ROOT)
    with pytest.raises(ValueError):
        fixture_instructions(CASE, "UNKNOWN")
