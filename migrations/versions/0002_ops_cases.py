"""Persist immutable assessment runs and investigation queues, split by population."""

from alembic import op

revision = "0002_ops_cases"
down_revision = "0001_stage2"
branch_labels = None
depends_on = None

SCHEMAS = ("ops_development", "ops_validation")


def upgrade() -> None:
    for schema in SCHEMAS:
        op.execute(f"""CREATE TABLE {schema}.assessment_runs (
            run_id TEXT PRIMARY KEY CHECK (run_id ~ '^[0-9a-f]{{64}}$'),
            input_hash TEXT NOT NULL CHECK (input_hash ~ '^[0-9a-f]{{64}}$'),
            decision_hash TEXT NOT NULL CHECK (decision_hash ~ '^[0-9a-f]{{64}}$'),
            engine_hash TEXT NOT NULL CHECK (engine_hash ~ '^[0-9a-f]{{64}}$'),
            policy_hash TEXT NOT NULL CHECK (policy_hash ~ '^[0-9a-f]{{64}}$'),
            created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
            UNIQUE (input_hash, engine_hash, policy_hash)
        )""")
        op.execute(f"""CREATE TABLE {schema}.transfer_assessments (
            run_id TEXT NOT NULL REFERENCES {schema}.assessment_runs(run_id),
            transfer_id TEXT NOT NULL REFERENCES {schema}.transfers(transfer_id),
            eligibility TEXT NOT NULL CHECK (eligibility IN
                ('ELIGIBLE_IN_PRINCIPLE','REVIEW','REJECT')),
            all_matched BOOLEAN NOT NULL,
            closure_authorised BOOLEAN NOT NULL CHECK (NOT closure_authorised),
            payload JSONB NOT NULL CHECK (jsonb_typeof(payload) = 'object'),
            PRIMARY KEY (run_id, transfer_id)
        )""")
        op.execute(f"""CREATE TABLE {schema}.instruction_assessments (
            run_id TEXT NOT NULL REFERENCES {schema}.assessment_runs(run_id),
            instruction_id TEXT NOT NULL REFERENCES {schema}.instructions(instruction_id),
            expected NUMERIC NOT NULL CHECK (expected > 0 AND expected < 1000000000000),
            external NUMERIC NOT NULL CHECK (external >= 0 AND external < 1000000000000000),
            internal NUMERIC NOT NULL CHECK (internal >= 0 AND internal < 1000000000000000),
            residual_external NUMERIC NOT NULL CHECK (residual_external = expected - external),
            residual_internal NUMERIC NOT NULL CHECK (residual_internal = expected - internal),
            residual_cross NUMERIC NOT NULL CHECK (residual_cross = external - internal),
            outcome TEXT NOT NULL,
            financial_match BOOLEAN NOT NULL,
            payload JSONB NOT NULL CHECK (jsonb_typeof(payload) = 'object'),
            CHECK (financial_match = (outcome = 'MATCHED')),
            CHECK (NOT financial_match OR (expected = external AND expected = internal)),
            PRIMARY KEY (run_id, instruction_id)
        )""")
        op.execute(f"""CREATE TABLE {schema}.investigation_items (
            run_id TEXT NOT NULL REFERENCES {schema}.assessment_runs(run_id),
            item_id TEXT NOT NULL CHECK (item_id ~ '^[0-9a-f]{{64}}$'),
            instruction_id TEXT,
            transfer_id TEXT NOT NULL,
            reason TEXT NOT NULL CHECK (reason <> ''),
            severity TEXT NOT NULL CHECK (severity IN ('CRITICAL','HIGH','REVIEW','MONITOR')),
            PRIMARY KEY (run_id, item_id),
            FOREIGN KEY (run_id, instruction_id)
                REFERENCES {schema}.instruction_assessments(run_id, instruction_id),
            FOREIGN KEY (run_id, transfer_id)
                REFERENCES {schema}.transfer_assessments(run_id, transfer_id)
        )""")
        op.execute(f"""CREATE INDEX investigation_priority_idx
            ON {schema}.investigation_items(run_id, severity, transfer_id)""")
        op.execute(f"""CREATE TABLE {schema}.assessment_audit (
            run_id TEXT PRIMARY KEY REFERENCES {schema}.assessment_runs(run_id),
            event TEXT NOT NULL CHECK (event = 'ASSESSMENT_PERSISTED'),
            payload JSONB NOT NULL CHECK (jsonb_typeof(payload) = 'object'),
            recorded_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
        )""")


def downgrade() -> None:
    raise RuntimeError("Downgrade would remove assessment history; not supported")
