"""Transactional, replay-safe load and independent SQL round-trip verification."""

from collections import Counter
from decimal import Decimal
from pathlib import Path

from sqlalchemy import Connection, Engine, text

from transferops.database.contracts import SPLITS, Population, Row, read_population, require

ORDER = (
    "clients",
    "providers",
    "accounts",
    "instruments",
    "transfers",
    "instructions",
    "source_positions",
    "raw_evidence",
    "canonical_events",
)
LOCK_ID = 2120202


def verify_population(connection: Connection, population: Population) -> dict[str, int]:
    """Compare every database row with its typed operational input, not the label file."""
    schema = SPLITS[population.split]
    receipt = connection.execute(
        text(f"SELECT operational_hash FROM {schema}.import_receipt WHERE receipt_id=1")
    ).scalar_one_or_none()
    require(receipt == population.operational_hash, f"Receipt mismatch: {population.split}")
    summary: dict[str, int] = {}
    for table in ORDER:
        expected = population.tables[table]
        require(bool(expected), f"Empty expected population: {table}")
        columns = tuple(expected[0])
        fields = ", ".join(columns)
        actual = connection.execute(text(f"SELECT {fields} FROM {schema}.{table}"))
        expected_counts = Counter(tuple(row[k] for k in columns) for row in expected)
        actual_counts = Counter(tuple(row) for row in actual)
        require(expected_counts == actual_counts, f"Database round-trip mismatch: {schema}.{table}")
        summary[table] = sum(actual_counts.values())
    # Compare canonical financial totals by stream and measurement unit, never across assets.
    by_delivery = {r["delivery_id"]: r for r in population.tables["raw_evidence"]}
    totals: dict[tuple[str, str], Decimal] = {}
    for item in population.tables["canonical_events"]:
        row = by_delivery[item["first_delivery_id"]]
        stream = str(row["stream"])
        unit = str(row["instrument_id"] or row["currency"])
        value = row["value"]
        if not isinstance(value, Decimal):
            raise ValueError("Non-Decimal evidence")
        if stream != "settlement_events" and row["direction"] == "OUTBOUND":
            value = -value
        key = (stream, unit)
        totals[key] = totals.get(key, Decimal(0)) + value
    observed = connection.execute(
        text(f"""
        SELECT stream, coalesce(instrument_id, currency) AS unit,
            sum(CASE WHEN stream <> 'settlement_events' AND direction = 'OUTBOUND'
                THEN -value ELSE value END) AS total
        FROM {schema}.canonical_evidence
        GROUP BY stream, coalesce(instrument_id, currency)
    """)
    )
    require(totals == {(r[0], r[1]): r[2] for r in observed}, "Canonical SQL totals mismatch")
    summary["replayed_deliveries"] = summary["raw_evidence"] - summary["canonical_events"]
    return summary


def insert_rows(connection: Connection, schema: str, table: str, rows: list[Row]) -> None:
    if not rows:
        return
    columns = tuple(rows[0])
    fields = ", ".join(columns)
    params = ", ".join(f":{name}" for name in columns)
    statement = text(f"INSERT INTO {schema}.{table} ({fields}) VALUES ({params})")
    for start in range(0, len(rows), 1000):
        connection.execute(statement, rows[start : start + 1000])


def load(engine: Engine, root: Path) -> dict[str, dict[str, int]]:
    """Load both allowed populations atomically or verify a replay without writes."""
    populations = [read_population(root, split) for split in SPLITS]
    summaries: dict[str, dict[str, int]] = {}
    with engine.begin() as connection:
        connection.execute(text("SELECT pg_advisory_xact_lock(:id)"), {"id": LOCK_ID})
        for population in populations:
            schema = SPLITS[population.split]
            receipt = connection.execute(
                text(f"SELECT operational_hash FROM {schema}.import_receipt WHERE receipt_id=1")
            ).scalar_one_or_none()
            if receipt is None:
                for table in ORDER:
                    count = connection.execute(text(f"SELECT count(*) FROM {schema}.{table}"))
                    require(count.scalar_one() == 0, f"Partial or unmanaged load: {schema}.{table}")
                for table in ORDER:
                    insert_rows(connection, schema, table, population.tables[table])
                connection.execute(
                    text(
                        f"INSERT INTO {schema}.import_receipt "
                        "VALUES (1, :digest, CURRENT_TIMESTAMP)"
                    ),
                    {"digest": population.operational_hash},
                )
                print(f"[PASS] Imported {population.split} within transaction")
            else:
                require(
                    receipt == population.operational_hash,
                    "Existing population differs; no overwrite",
                )
                print(f"[PASS] Idempotent replay: {population.split}; no new inserts")
            summaries[population.split] = verify_population(connection, population)
    return summaries


def verify(engine: Engine, root: Path) -> dict[str, dict[str, int]]:
    """Verify stored records and canonical totals in a consistent read-only snapshot."""
    with engine.connect() as connection, connection.begin():
        connection.execute(text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY"))
        require(
            connection.execute(text("SELECT version_num FROM alembic_version")).scalar_one()
            in {"0001_stage2", "0002_ops_cases", "0003_ops_journal"},
            "Unexpected migration revision",
        )
        result = {
            split: verify_population(connection, read_population(root, split)) for split in SPLITS
        }
        forbidden = connection.execute(
            text("""
            SELECT count(*) FROM information_schema.tables
            WHERE table_schema IN ('ops_development','ops_validation')
              AND (table_name LIKE '%label%' OR table_name LIKE '%ground_truth%')
        """)
        )
        require(forbidden.scalar_one() == 0, "Evaluation tables in operational schemas")
        require(
            connection.execute(text("SELECT to_regnamespace('ops_locked')")).scalar_one() is None,
            "Locked population schema must not exist in Stage 2",
        )
    return result
