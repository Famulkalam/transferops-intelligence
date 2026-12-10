"""Add a dedicated synthetic event journal and operational review history."""

from alembic import op

revision = "0003_ops_journal"
down_revision = "0002_ops_cases"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("CREATE SCHEMA ops_pilot")
    op.execute("""CREATE TABLE ops_pilot.cases (
        case_id TEXT PRIMARY KEY CHECK (case_id <> ''),
        fixture TEXT NOT NULL CHECK (fixture IN ('SECURITY','AMBIGUOUS','CASH')),
        definition_hash TEXT NOT NULL CHECK (definition_hash ~ '^[0-9a-f]{64}$'),
        definition JSONB NOT NULL CHECK (jsonb_typeof(definition) = 'object')
    )""")
    op.execute("""CREATE TABLE ops_pilot.journal (
        case_id TEXT NOT NULL REFERENCES ops_pilot.cases(case_id),
        sequence INTEGER NOT NULL CHECK (sequence > 0),
        command_id TEXT NOT NULL CHECK (command_id <> ''),
        command JSONB NOT NULL CHECK (jsonb_typeof(command) = 'object'),
        result JSONB NOT NULL CHECK (jsonb_typeof(result) = 'object'),
        recorded_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
        PRIMARY KEY (case_id, sequence), UNIQUE (case_id, command_id)
    )""")
    for schema in ("ops_development", "ops_validation"):
        op.execute(f"""CREATE TABLE {schema}.investigation_reviews (
            run_id TEXT NOT NULL, item_id TEXT NOT NULL,
            sequence INTEGER NOT NULL CHECK (sequence > 0),
            command_id TEXT NOT NULL CHECK (command_id <> ''),
            actor TEXT NOT NULL CHECK (actor <> ''),
            action TEXT NOT NULL CHECK (action IN ('ACKNOWLEDGE','ESCALATE')),
            note TEXT NOT NULL CHECK (note <> ''),
            recorded_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
            PRIMARY KEY (run_id, item_id, sequence),
            UNIQUE (run_id, item_id, command_id),
            FOREIGN KEY (run_id, item_id)
                REFERENCES {schema}.investigation_items(run_id, item_id)
        )""")


def downgrade() -> None:
    raise RuntimeError("Downgrade would destroy journal history; not supported")
