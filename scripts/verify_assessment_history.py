"""Verify old assessment runs survived the compatible migration, without duplicate economics."""

import json
from pathlib import Path

from sqlalchemy import text

from transferops.database.contracts import SPLITS
from transferops.database.settings import make_engine

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    old_path = ROOT / "data/generated/stage34c/accepted_stage34b2_summary.json"
    new_path = ROOT / "data/generated/stage34b2/summary.json"
    old = json.loads(old_path.read_text())
    new = json.loads(new_path.read_text())
    columns = {
        "transfer_assessments": "transfer_id,eligibility,all_matched,closure_authorised,payload",
        "instruction_assessments": (
            "instruction_id,expected,external,internal,residual_external,residual_internal,"
            "residual_cross,outcome,financial_match,payload"
        ),
        "investigation_items": "instruction_id,transfer_id,reason,severity",
    }
    engine = make_engine(ROOT)
    try:
        with engine.connect() as conn, conn.begin():
            conn.execute(text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY"))
            for split, schema in SPLITS.items():
                before, after = old[split], new[split]
                a, b = before["run_id"], after["run_id"]
                if a == b:
                    raise ValueError("Expected a new versioned run identity")
                for key in (
                    "transfers",
                    "instructions",
                    "investigation_items",
                    "severity",
                    "closure_authorised",
                ):
                    if before[key] != after[key]:
                        raise ValueError(f"Changed assessment summary: {split}.{key}")
                for run_id, expected in ((a, before), (b, after)):
                    statement = text(
                        f"SELECT decision_hash FROM {schema}.assessment_runs WHERE run_id=:id"
                    )
                    stored = conn.execute(statement, {"id": run_id}).scalar_one()
                    if stored != expected["decision_hash"]:
                        raise ValueError("Historical run fingerprint mismatch")
                for table, fields in columns.items():
                    for left, right in ((a, b), (b, a)):
                        statement = text(f"""SELECT count(*) FROM (
                            SELECT {fields} FROM {schema}.{table} WHERE run_id=:left
                            EXCEPT ALL
                            SELECT {fields} FROM {schema}.{table} WHERE run_id=:right
                        ) AS diff""")
                        if conn.execute(statement, {"left": left, "right": right}).scalar_one():
                            raise ValueError(f"Semantic regression: {split}.{table}")
                print(f"[PASS] {split}: historical and current decisions agree row by row")
    finally:
        engine.dispose()
    print("ALL VERSIONED ASSESSMENT HISTORY CONTROLS PASSED")


if __name__ == "__main__":
    main()
