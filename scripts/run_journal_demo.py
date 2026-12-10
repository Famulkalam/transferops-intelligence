"""Persist and verify three independently specified synthetic demonstration cases."""

import argparse
import json
from datetime import timedelta
from decimal import Decimal
from pathlib import Path

from sqlalchemy import text

from transferops.database.settings import make_engine
from transferops.operations.advanced import Evidence
from transferops.operations.journal import (
    START,
    Command,
    append,
    fixture_instructions,
    read_history,
    register,
)
from transferops.operations.reconciliation import Movement

ROOT = Path(__file__).resolve().parents[1]


def delivery(
    case_id: str,
    fixture: str,
    name: str,
    amount: str,
    *,
    external: bool = True,
    reference: bool = True,
    reversal: str | None = None,
) -> Command:
    inst = fixture_instructions(case_id, fixture)[0]
    stream = (
        "settlement_events"
        if external
        else ("cash_movements" if inst.currency else "custody_movements")
    )
    effective = START + timedelta(days=3 if reversal else 1)
    movement = Movement(
        name,
        stream,
        inst.counterparty_id if external else stream.upper(),
        name,
        inst.instruction_id if reference else "",
        inst.account_id,
        inst.direction,
        inst.instrument_id,
        inst.currency,
        Decimal(amount),
        effective,
        effective + timedelta(hours=1),
    )
    return Command("DELIVERY", Evidence(movement, reversal_of=reversal))


def examples() -> list[tuple[str, str, list[Command], str]]:
    security = "DEMO-SECURITY-001"
    ambiguous = "DEMO-AMBIGUOUS-001"
    cash = "DEMO-CASH-001"
    return [
        (
            security,
            "SECURITY",
            [
                delivery(security, "SECURITY", "E1", "100"),
                delivery(security, "SECURITY", "I1", "100", external=False, reference=False),
                Command("DOCUMENT", document_id=f"{security}-DOC"),
                delivery(security, "SECURITY", "E2", "-25", reversal="E1"),
                delivery(security, "SECURITY", "I2", "-25", external=False, reversal="I1"),
            ],
            "PARTIALLY_SETTLED",
        ),
        (
            ambiguous,
            "AMBIGUOUS",
            [
                delivery(ambiguous, "AMBIGUOUS", "E1", "100", reference=False),
            ],
            "IN_SETTLEMENT",
        ),
        (
            cash,
            "CASH",
            [
                delivery(cash, "CASH", "E1", "100.25"),
                delivery(cash, "CASH", "I1", "-100.25", external=False),
                Command("DOCUMENT", document_id=f"{cash}-DOC"),
            ],
            "COMPLETED",
        ),
    ]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--verify-only", action="store_true")
    group.add_argument("--require-replay", action="store_true")
    args = parser.parse_args()
    engine = make_engine(ROOT)
    output: dict[str, object] = {}
    try:
        with engine.begin() as conn:
            for case_id, fixture, commands, expected in examples():
                inserted = 0
                if not args.verify_only:
                    register(conn, case_id, fixture, ROOT)
                    for n, command in enumerate(commands, 1):
                        created, _ = append(conn, case_id, str(n), command, ROOT)
                        inserted += int(created)
                if args.require_replay and inserted:
                    raise ValueError("Demo replay created new journal commands")
                stored_fixture, stored, result = read_history(conn, case_id, ROOT)
                if stored_fixture != fixture or stored != commands or result["state"] != expected:
                    raise ValueError("Demo case read-back mismatch")
                output[case_id] = {
                    "state": expected,
                    "commands": len(stored),
                    "inserted": inserted,
                    "review_required": result["review_required"],
                }
            revision = conn.execute(text("SELECT version_num FROM alembic_version")).scalar_one()
            if revision != "0003_ops_journal":
                raise ValueError("Unexpected journal migration")
    finally:
        engine.dispose()
    print(json.dumps(output, indent=2, sort_keys=True))
    print("ALL SYNTHETIC JOURNAL DEMONSTRATION CONTROLS PASSED")


if __name__ == "__main__":
    main()
