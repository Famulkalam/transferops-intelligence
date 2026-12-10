"""Persistent, replay-verifiable synthetic pilot; no posting to baseline ledgers."""

from dataclasses import asdict, dataclass
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path

from sqlalchemy import Connection, text

from transferops.operations.advanced import Evidence, run_pilot
from transferops.operations.lifecycle import GuardEvidence, Route, eligibility, transition
from transferops.operations.persistence import digest, encode
from transferops.operations.reconciliation import Instruction, Movement

START = datetime(2026, 1, 1, tzinfo=UTC)
CUT = START + timedelta(days=10)
DUE = CUT + timedelta(days=1)
FIXTURES = ("SECURITY", "AMBIGUOUS", "CASH")


@dataclass(frozen=True)
class Command:
    kind: str
    evidence: Evidence | None = None
    document_id: str | None = None


def fixture_instructions(case_id: str, fixture: str) -> list[Instruction]:
    if fixture not in FIXTURES or not case_id or len(case_id) > 100:
        raise ValueError("Unknown or invalid synthetic case")
    cash = fixture == "CASH"
    return [
        Instruction(
            f"{case_id}-I{n}",
            f"{case_id}-A",
            "OUTBOUND" if cash else "INBOUND",
            None if cash else "SYN-PILOT",
            "GBP" if cash else None,
            "PILOT-CP",
            Decimal("100.25") if cash else Decimal(100),
            START,
            DUE,
            CUT,
        )
        for n in range(1, 3 if fixture == "AMBIGUOUS" else 2)
    ]


def definition(case_id: str, fixture: str, root: Path) -> dict[str, object]:
    instructions = fixture_instructions(case_id, fixture)
    # Explicitly designed synthetic attestations, not inferred from matched quantities.
    return {
        "fixture": fixture,
        "instructions": [asdict(i) for i in instructions],
        "attestations": {
            name: f"{case_id}-{name}"
            for name in (
                "ownership",
                "authorisation",
                "provider_acceptance",
                "approval",
                "position_snapshot",
                "provider_capability",
                "settlement_authorisation",
            )
        },
        "document_id": f"{case_id}-DOC",
        "policy_hashes": [
            digest((root / "configs" / name).read_text())
            for name in (
                "transfer_eligibility.csv",
                "lifecycle_transitions.csv",
            )
        ],
        "pilot_version": 1,
    }


def command_data(command: Command) -> dict[str, object]:
    return asdict(command)


def parse_command(data: dict[str, object]) -> Command:
    if set(data) != {"kind", "evidence", "document_id"}:
        raise ValueError("Unexpected command fields")
    kind = data["kind"]
    document = data["document_id"]
    if not isinstance(kind, str) or (document is not None and not isinstance(document, str)):
        raise ValueError("Invalid command")
    raw = data["evidence"]
    if raw is None:
        return Command(kind, document_id=document)
    if not isinstance(raw, dict):
        raise ValueError("Invalid evidence")
    m = raw["movement"]
    ev = Movement(
        m["delivery_id"],
        m["stream"],
        m["source_system"],
        m["source_event_id"],
        m["instruction_ref"],
        m["account_id"],
        m["direction"],
        m["instrument_id"],
        m["currency"],
        Decimal(m["value"]),
        datetime.fromisoformat(m["effective_at"]),
        datetime.fromisoformat(m["ingested_at"]),
    )
    return Command(kind, Evidence(ev, raw["external_reference"], raw["reversal_of"]), document)


def project(case_id: str, fixture: str, commands: list[Command], root: Path) -> dict[str, object]:
    instructions = fixture_instructions(case_id, fixture)
    cash = fixture == "CASH"
    route = Route(
        "STOCKS_ISA",
        "STOCKS_ISA",
        "OUTBOUND" if cash else "INBOUND",
        "CASH" if cash else "IN_SPECIE",
        "FULL" if cash else "PARTIAL",
    )
    approved = eligibility(
        root / "configs/transfer_eligibility.csv",
        route,
        ownership=True,
        authorised=True,
        provider_capability=True,
        positions_valid=True,
        asset_profile_valid=True,
        complete_portfolio_evidence=True,
    )
    if approved.decision != "ELIGIBLE_IN_PRINCIPLE":
        raise ValueError("Synthetic fixture is no longer eligible")
    state = "REQUESTED"
    history: list[dict[str, object]] = []

    def advance(event: str, guards: GuardEvidence, sequence: int) -> None:
        nonlocal state
        decision = transition(root / "configs/lifecycle_transitions.csv", state, event, guards)
        history.append({**asdict(decision), "sequence": sequence})
        state = decision.resulting

    # Only the fixed synthetic fixture registry supplies the prerequisite attestations.
    guards = GuardEvidence(
        request_recorded=True,
        eligible=True,
        authorised=True,
        provider_accepted=True,
        approval_valid=True,
        settlement_authorised=True,
    )
    for event in (
        "START_VALIDATION",
        "VALIDATION_PASSED",
        "PROVIDER_ACCEPTED",
        "SETTLEMENT_STARTED",
    ):
        advance(event, guards, 0)
    evidence: list[Evidence] = []
    doc = False
    refs: dict[tuple[str, str, str], tuple[str, ...]] = {
        ("settlement_events", "PILOT-CP", f"{case_id}-REF"): (instructions[0].instruction_id,)
    }
    result = run_pilot(instructions, evidence, refs, effective_cutoff=CUT, ingestion_cutoff=CUT)
    for sequence, command in enumerate(commands, 1):
        if (
            command.kind == "DELIVERY"
            and command.evidence is not None
            and command.document_id is None
        ):
            evidence.append(command.evidence)
        elif (
            command.kind == "DOCUMENT"
            and command.evidence is None
            and command.document_id == f"{case_id}-DOC"
            and not doc
        ):
            doc = True
        else:
            raise ValueError("Unsupported or duplicate synthetic command")
        result = run_pilot(instructions, evidence, refs, effective_cutoff=CUT, ingestion_cutoff=CUT)
        matched = not result.review_required and all(a.financial_match for a in result.assessments)
        partial = (
            not result.review_required
            and all(
                a.outcome
                in {
                    "MATCHED",
                    "PARTIALLY_SETTLED",
                    "AWAITING_SETTLEMENT",
                }
                for a in result.assessments
            )
            and any(a.outcome == "PARTIALLY_SETTLED" for a in result.assessments)
        )
        if state in {"RECONCILED", "COMPLETED"} and not matched:
            advance("CLOSURE_INVALIDATED", GuardEvidence(material_new_evidence=True), sequence)
            doc = False
        elif state == "PARTIALLY_SETTLED" and not partial and not matched:
            # Do not fabricate reversal evidence for discrepancy-only transitions.
            all_zero = all(
                a.external == Decimal(0) and a.internal == Decimal(0) for a in result.assessments
            )
            if (
                all_zero
                and not result.review_required
                and any(d.outcome == "REVERSAL_APPLIED" for d in result.decisions)
            ):
                advance("PARTIAL_REVERSED", GuardEvidence(reversal_valid=True), sequence)
        if state == "IN_SETTLEMENT" and partial:
            advance("PARTIAL_CONFIRMED", GuardEvidence(partial_delivery_valid=True), sequence)
        if state in {"IN_SETTLEMENT", "PARTIALLY_SETTLED"} and matched:
            advance(
                "FINANCIAL_CONTROLS_PASSED", GuardEvidence(financial_controls_valid=True), sequence
            )
        if state == "RECONCILED" and matched and doc:
            advance(
                "ADMIN_CLOSURE_PASSED",
                GuardEvidence(financial_controls_valid=True, administrative_controls_valid=True),
                sequence,
            )
    return {
        "scope": "SYNTHETIC_PILOT_ONLY",
        "state": state,
        "document_recorded": doc,
        "review_required": result.review_required,
        "assessments": [asdict(a) for a in result.assessments],
        "delivery_decisions": [asdict(d) for d in result.decisions],
        "transitions": history,
        "authoritative_ledger_modified": False,
    }


def register(conn: Connection, case_id: str, fixture: str, root: Path) -> None:
    data = definition(case_id, fixture, root)
    fingerprint = digest(data)
    conn.execute(
        text("""INSERT INTO ops_pilot.cases(case_id,fixture,definition_hash,definition)
        VALUES (:id,:fixture,:fingerprint,CAST(:definition AS JSONB))
        ON CONFLICT(case_id) DO NOTHING"""),
        {"id": case_id, "fixture": fixture, "fingerprint": fingerprint, "definition": encode(data)},
    )
    stored = conn.execute(
        text("SELECT definition_hash,definition FROM ops_pilot.cases WHERE case_id=:id FOR UPDATE"),
        {"id": case_id},
    ).one()
    if stored[0] != fingerprint or encode(stored[1]) != encode(data):
        raise ValueError("Conflicting case registration")


def read_history(
    conn: Connection,
    case_id: str,
    root: Path,
) -> tuple[str, list[Command], dict[str, object]]:
    stored = conn.execute(
        text(
            "SELECT fixture,definition_hash,definition FROM ops_pilot.cases "
            "WHERE case_id=:id FOR UPDATE"
        ),
        {"id": case_id},
    ).one()
    fixture = str(stored[0])
    expected = definition(case_id, fixture, root)
    if stored[1] != digest(expected) or encode(stored[2]) != encode(expected):
        raise ValueError("Synthetic case definition changed")
    rows = conn.execute(
        text(
            "SELECT sequence,command,result FROM ops_pilot.journal "
            "WHERE case_id=:id ORDER BY sequence"
        ),
        {"id": case_id},
    )
    commands: list[Command] = []
    result = project(case_id, fixture, commands, root)
    for sequence, row in enumerate(rows, 1):
        if row[0] != sequence:
            raise ValueError("Journal sequence gap")
        commands.append(parse_command(row[1]))
        result = project(case_id, fixture, commands, root)
        if encode(row[2]) != encode(result):
            raise ValueError("Journal result mismatch")
    return fixture, commands, result


def append(
    conn: Connection, case_id: str, command_id: str, command: Command, root: Path
) -> tuple[bool, dict[str, object]]:
    if not command_id or len(command_id) > 100:
        raise ValueError("Invalid command identity")
    fixture, commands, _ = read_history(conn, case_id, root)
    previous = conn.execute(
        text(
            "SELECT command,result FROM ops_pilot.journal "
            "WHERE case_id=:id AND command_id=:command_id"
        ),
        {"id": case_id, "command_id": command_id},
    ).one_or_none()
    data = command_data(command)
    if previous is not None:
        if encode(previous[0]) != encode(data):
            raise ValueError("Conflicting command replay")
        return False, dict(previous[1])
    result = project(case_id, fixture, [*commands, command], root)
    conn.execute(
        text("""INSERT INTO ops_pilot.journal(case_id,sequence,command_id,command,result)
        VALUES (:id,:sequence,:command_id,CAST(:command AS JSONB),CAST(:result AS JSONB))"""),
        {
            "id": case_id,
            "sequence": len(commands) + 1,
            "command_id": command_id,
            "command": encode(data),
            "result": encode(result),
        },
    )
    return True, result
