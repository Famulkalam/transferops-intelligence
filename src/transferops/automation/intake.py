"""Bounded synthetic event intake; baseline financial ledgers are never written."""

import secrets
from datetime import timedelta
from decimal import Decimal
from pathlib import Path
from threading import Lock
from typing import Annotated, Literal, Protocol

from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import Connection, Engine
from sqlalchemy.exc import NoResultFound, SQLAlchemyError

from transferops.operations.advanced import Evidence
from transferops.operations.journal import START, Command, append, read_history, register
from transferops.operations.reconciliation import Movement

CASE = "WF02-PILOT-001"
ROUTE = "/pilot/settlement"


class Delivery(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    command_id: str = Field(pattern=r"^[A-Za-z0-9-]{1,64}$")
    stream: Literal["settlement_events", "custody_movements"]
    source_event_id: str = Field(pattern=r"^[A-Za-z0-9-]{1,64}$")
    quantity: str = Field(pattern=r"^[1-9][0-9]{0,8}$")


def command(case_id: str, body: Delivery) -> Command:
    effective = START + timedelta(days=1)
    source = "PILOT-CP" if body.stream == "settlement_events" else "CUSTODY_MOVEMENTS"
    return Command(
        "DELIVERY",
        Evidence(
            Movement(
                body.command_id,
                body.stream,
                source,
                body.source_event_id,
                f"{case_id}-I1",
                f"{case_id}-A",
                "INBOUND",
                "SYN-PILOT",
                None,
                Decimal(body.quantity),
                effective,
                effective + timedelta(hours=1),
            )
        ),
    )


def submit(
    conn: Connection, case_id: str, body: Delivery, root: Path
) -> tuple[bool, dict[str, object]]:
    register(conn, case_id, "SECURITY", root)
    return append(conn, case_id, body.command_id, command(case_id, body), root)


class Intake(Protocol):
    def deliver(self, body: Delivery) -> tuple[bool, dict[str, object]]: ...
    def status(self) -> dict[str, object]: ...


class JournalIntake:
    def __init__(self, engine: Engine, root: Path) -> None:
        self.engine = engine
        self.root = root

    def deliver(self, body: Delivery) -> tuple[bool, dict[str, object]]:
        with self.engine.begin() as conn:
            return submit(conn, CASE, body, self.root)

    def status(self) -> dict[str, object]:
        with self.engine.begin() as conn:
            try:
                _, commands, result = read_history(conn, CASE, self.root)
            except NoResultFound:
                return {"commands": 0, "state": "NOT_REGISTERED"}
            return {"commands": len(commands), "state": result["state"], "result": result}


def add_intake(app: FastAPI, service: Intake, token: str, *, inject_failure: bool = False) -> None:
    """Expose only the synthetic case; optional failure is for the isolated test server."""
    if len(token) < 32 or not token.isascii():
        raise ValueError("Local token required")
    lock = Lock()
    attempts: dict[str, int] = {}
    failures = 0

    def authenticate(value: str) -> None:
        if not secrets.compare_digest(value.encode(), token.encode()):
            raise HTTPException(401, "Authentication required")

    @app.post(ROUTE)
    def deliver(
        body: Delivery, x_transferops_token: Annotated[str, Header()] = ""
    ) -> dict[str, object]:
        nonlocal failures
        authenticate(x_transferops_token)
        try:
            inserted, result = service.deliver(body)
        except ValueError as exc:
            raise HTTPException(409, "Conflicting or invalid evidence") from exc
        except SQLAlchemyError as exc:
            raise HTTPException(503, "Journal unavailable") from exc
        # Transaction has already committed. The retry must replay the same command.
        with lock:
            count = attempts.get(body.command_id, 0) + 1
            attempts[body.command_id] = count
            if inject_failure and body.command_id == "external-1" and count == 1:
                failures += 1
                raise HTTPException(503, "Synthetic post-commit response failure")
        return {
            "case_id": CASE,
            "command_id": body.command_id,
            "inserted": inserted,
            "state": result["state"],
            "authoritative_ledger_modified": False,
        }

    @app.get(ROUTE + "/status")
    def status(x_transferops_token: Annotated[str, Header()] = "") -> dict[str, object]:
        authenticate(x_transferops_token)
        try:
            current = service.status()
        except (ValueError, SQLAlchemyError) as exc:
            raise HTTPException(503, "Journal unavailable") from exc
        # Return only summary metadata; full journal is checked independently by the runner.
        with lock:
            return {
                "commands": current["commands"],
                "state": current["state"],
                "attempts": dict(attempts),
                "injected_failures": failures,
            }
