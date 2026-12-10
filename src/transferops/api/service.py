"""Run-scoped operations access with exact amounts and controlled review writes."""

import hashlib
import json
import tempfile
from dataclasses import dataclass
from pathlib import Path

from sqlalchemy import Engine, text
from sqlalchemy.exc import NoResultFound

from transferops.operations.monitoring_report import (
    SCHEMAS,
    build_reports,
    load_actions,
    load_calendar,
    read_population,
    summarise,
    write_reports,
)
from transferops.operations.review import record_review


@dataclass(frozen=True)
class Scope:
    run_id: str
    decision_hash: str
    reports: dict[str, list[dict[str, object]]]
    summary: dict[str, object]


def load_scopes(root: Path, engine: Engine) -> dict[str, Scope]:
    active = json.loads((root / "data/generated/stage34b2/summary.json").read_text())
    accepted = json.loads((root / "data/generated/stage56/summary.json").read_text())
    if accepted["locked_evaluated"] is not False:
        raise ValueError("Unsupported monitoring scope")
    calendar_path = root / "configs/monitoring_calendar.json"
    actions_path = root / "configs/synthetic_corporate_actions.csv"
    for path in (calendar_path, actions_path):
        if hashlib.sha256(path.read_bytes()).hexdigest() != accepted["input_hashes"][path.name]:
            raise ValueError("Monitoring configuration changed; reverify before serving")
    calendar = load_calendar(calendar_path)
    actions = load_actions(actions_path)
    scopes: dict[str, Scope] = {}
    for split in SCHEMAS:
        row = active[split]
        run_id = str(row["run_id"])
        decision_hash = str(row["decision_hash"])
        if accepted[split]["run_id"] != run_id:
            raise ValueError("Active run changed; regenerate monitoring")
        windows, legs, items = read_population(engine, split, run_id, decision_hash)
        if (len(windows), len(legs), len(items)) != (
            row["transfers"],
            row["instructions"],
            row["investigation_items"],
        ):
            raise ValueError("Active population changed")
        reports = build_reports(windows, legs, items, actions, calendar)
        summary = summarise(reports)
        if any(value != accepted[split][key] for key, value in summary.items()):
            raise ValueError("Monitoring summary changed")
        with tempfile.TemporaryDirectory(prefix="transferops-api-verify-") as tmp:
            hashes = write_reports(reports, Path(tmp), split)
        if hashes != accepted[split]["report_hashes"]:
            raise ValueError("Monitoring report fingerprint changed")
        scopes[split] = Scope(run_id, decision_hash, reports, summary)
    return scopes


class Operations:
    def __init__(self, engine: Engine, scopes: dict[str, Scope], root: Path) -> None:
        self.root = root
        self.engine = engine
        self.scopes = scopes

    def scope(self, split: str) -> Scope:
        if split not in SCHEMAS or split not in self.scopes:
            raise KeyError("Unknown operational population")
        return self.scopes[split]

    def detail(self, split: str, transfer_id: str) -> dict[str, object]:
        scope = self.scope(split)
        schema = SCHEMAS[split]
        params = {"run": scope.run_id, "tid": transfer_id}
        with self.engine.connect() as conn, conn.begin():
            conn.execute(text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY"))
            stored = conn.execute(
                text(f"SELECT decision_hash FROM {schema}.assessment_runs WHERE run_id=:run"),
                params,
            ).scalar_one()
            if stored != scope.decision_hash:
                raise ValueError("Assessment identity mismatch")
            transfer = (
                conn.execute(
                    text(f"""SELECT t.transfer_id,t.direction,t.method,t.extent,
                t.requested_at,t.observation_at,t.counterparty_id,r.eligibility,r.all_matched,
                r.closure_authorised,r.payload FROM {schema}.transfers t
                JOIN {schema}.transfer_assessments r ON t.transfer_id=r.transfer_id
                WHERE r.run_id=:run AND t.transfer_id=:tid"""),
                    params,
                )
                .mappings()
                .one_or_none()
            )
            if transfer is None:
                raise KeyError("Transfer not found")
            legs = conn.execute(
                text(f"""SELECT i.instruction_id,i.asset_type,i.instrument_id,
                i.currency,i.settlement_due_at,r.expected,r.external,r.internal,
                r.residual_external,r.residual_internal,r.residual_cross,r.outcome,
                r.financial_match,r.payload FROM {schema}.instructions i
                JOIN {schema}.instruction_assessments r ON r.instruction_id=i.instruction_id
                WHERE r.run_id=:run AND i.transfer_id=:tid ORDER BY i.instruction_id"""),
                params,
            )
            reviews = conn.execute(
                text(f"""SELECT v.item_id,v.sequence,v.actor,v.action,
                v.note,v.recorded_at FROM {schema}.investigation_reviews v
                JOIN {schema}.investigation_items q ON q.run_id=v.run_id AND q.item_id=v.item_id
                WHERE v.run_id=:run AND q.transfer_id=:tid
                ORDER BY v.item_id,v.sequence"""),
                params,
            )
            return {
                "run_id": scope.run_id,
                "transfer": dict(transfer),
                "instructions": [dict(row) for row in legs.mappings()],
                "reviews": [dict(row) for row in reviews.mappings()],
                "deadline": next(
                    (
                        row
                        for row in scope.reports["deadlines"]
                        if row["transfer_id"] == transfer_id
                    ),
                    None,
                ),
                "corporate_action_alerts": [
                    row
                    for row in scope.reports["corporate_action_alerts"]
                    if row["transfer_id"] == transfer_id
                ],
                "investigations": [
                    row
                    for row in scope.reports["ranked_investigations"]
                    if row["transfer_id"] == transfer_id
                ],
            }

    def review(
        self, split: str, run_id: str, item_id: str, command_id: str, action: str, note: str
    ) -> bool:
        scope = self.scope(split)
        if run_id != scope.run_id:
            raise ValueError("Stale assessment run")
        current = json.loads((self.root / "data/generated/stage34b2/summary.json").read_text())
        if current[split]["run_id"] != run_id:
            raise ValueError("Active run changed; restart the API")
        schema = SCHEMAS[split]
        try:
            with self.engine.begin() as conn:
                stored = conn.execute(
                    text(f"SELECT decision_hash FROM {schema}.assessment_runs WHERE run_id=:run"),
                    {"run": run_id},
                ).scalar_one()
                if stored != scope.decision_hash:
                    raise ValueError("Assessment identity mismatch")
                return record_review(
                    conn,
                    split,
                    run_id,
                    item_id,
                    command_id,
                    "SYNTHETIC-LOCAL-ANALYST",
                    action,
                    note,
                )
        except NoResultFound as exc:
            raise KeyError("Investigation not found") from exc
