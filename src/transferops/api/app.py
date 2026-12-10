"""Authenticated loopback API; financial arithmetic remains in the existing engine."""

import json
import secrets
from typing import Annotated, Literal, Protocol

from fastapi import Depends, FastAPI, Header, HTTPException, Query
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.exc import SQLAlchemyError

from transferops.api.service import Scope


class Service(Protocol):
    def scope(self, split: str) -> Scope: ...

    def detail(self, split: str, transfer_id: str) -> dict[str, object]: ...

    def review(
        self, split: str, run_id: str, item_id: str, command_id: str, action: str, note: str
    ) -> bool: ...


class ReviewRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    run_id: str = Field(pattern=r"^[0-9a-f]{64}$")
    command_id: str = Field(min_length=1, max_length=128)
    action: Literal["ACKNOWLEDGE", "ESCALATE"]
    note: str = Field(min_length=1, max_length=1000)


def response(value: object) -> JSONResponse:
    # Decimal values stay exact JSON strings, never float conversions.
    return JSONResponse(json.loads(json.dumps(value, default=str, allow_nan=False)))


def create_app(service: Service, token: str) -> FastAPI:
    if len(token) < 32 or not token.isascii():
        raise ValueError("A local API token of at least 32 ASCII characters is required")
    app = FastAPI(
        title="TransferOps Intelligence",
        version="0.1.0",
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
    )

    def authenticate(x_transferops_token: Annotated[str, Header()] = "") -> None:
        if not secrets.compare_digest(x_transferops_token.encode(), token.encode()):
            raise HTTPException(401, "Authentication required")

    def scope_for(split: str) -> Scope:
        try:
            return service.scope(split)
        except KeyError as exc:
            raise HTTPException(404, "Unknown operational population") from exc

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ready", "mode": "synthetic-local", "scope": "startup_snapshot"}

    @app.get("/v1/{split}/overview", dependencies=[Depends(authenticate)])
    def overview(split: str) -> JSONResponse:
        scope = scope_for(split)
        return response(
            {
                "run_id": scope.run_id,
                "decision_hash": scope.decision_hash,
                "scope": "synthetic_snapshot",
                **scope.summary,
            }
        )

    @app.get("/v1/{split}/investigations", dependencies=[Depends(authenticate)])
    def investigations(
        split: str,
        offset: Annotated[int, Query(ge=0)] = 0,
        limit: Annotated[int, Query(ge=1, le=200)] = 50,
        severity: Literal["CRITICAL", "HIGH", "REVIEW", "MONITOR"] | None = None,
    ) -> JSONResponse:
        scope = scope_for(split)
        rows = [
            row
            for row in scope.reports["ranked_investigations"]
            if severity is None or row["severity"] == severity
        ]
        return response(
            {
                "run_id": scope.run_id,
                "total": len(rows),
                "offset": offset,
                "limit": limit,
                "items": rows[offset : offset + limit],
            }
        )

    @app.get("/v1/{split}/alerts", dependencies=[Depends(authenticate)])
    def alerts(
        split: str,
        offset: Annotated[int, Query(ge=0)] = 0,
        limit: Annotated[int, Query(ge=1, le=200)] = 50,
    ) -> JSONResponse:
        scope = scope_for(split)
        rows = scope.reports["corporate_action_alerts"]
        return response(
            {
                "run_id": scope.run_id,
                "total": len(rows),
                "offset": offset,
                "limit": limit,
                "items": rows[offset : offset + limit],
                "scope": "candidate_alerts_not_entitlements",
            }
        )

    @app.get("/v1/{split}/transfers/{transfer_id}", dependencies=[Depends(authenticate)])
    def transfer(split: str, transfer_id: str) -> JSONResponse:
        scope_for(split)
        try:
            return response(service.detail(split, transfer_id))
        except KeyError as exc:
            raise HTTPException(404, "Transfer not found") from exc
        except (SQLAlchemyError, ValueError) as exc:
            raise HTTPException(503, "Assessment evidence unavailable") from exc

    @app.post("/v1/{split}/investigations/{item_id}/reviews", dependencies=[Depends(authenticate)])
    def review(split: str, item_id: str, body: ReviewRequest) -> JSONResponse:
        scope_for(split)
        if not body.command_id.strip() or not body.note.strip():
            raise HTTPException(422, "Review evidence required")
        try:
            created = service.review(
                split, body.run_id, item_id, body.command_id, body.action, body.note
            )
        except KeyError as exc:
            raise HTTPException(404, "Investigation not found") from exc
        except ValueError as exc:
            raise HTTPException(409, "Review conflicts with current evidence or history") from exc
        except SQLAlchemyError as exc:
            raise HTTPException(503, "Review service unavailable") from exc
        return response(
            {
                "run_id": body.run_id,
                "item_id": item_id,
                "inserted": created,
                "action": body.action,
                "financial_closure_authorised": False,
            }
        )

    return app
