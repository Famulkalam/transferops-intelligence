"""Initial split-isolated, exact numeric operational persistence.

Revision ID: 0001_stage2
Revises: None
"""

from alembic import op

revision = "0001_stage2"
down_revision = None
branch_labels = None
depends_on = None

SCHEMAS = ("ops_development", "ops_validation")

# Unconstrained NUMERIC plus bounds and truncation checks rejects excess
# precision instead of silently rounding on insertion.
AMOUNT = "NUMERIC NOT NULL"


def upgrade() -> None:
    for s in SCHEMAS:
        op.execute(f"CREATE SCHEMA {s}")
        op.execute(f"""CREATE TABLE {s}.clients (
            client_id TEXT PRIMARY KEY, synthetic BOOLEAN NOT NULL CHECK (synthetic)
        )""")
        op.execute(f"""CREATE TABLE {s}.providers (
            provider_id TEXT PRIMARY KEY, name TEXT NOT NULL,
            is_local BOOLEAN NOT NULL CHECK (is_local = (provider_id = 'LOCAL'))
        )""")
        op.execute(f"""CREATE TABLE {s}.accounts (
            account_id TEXT PRIMARY KEY,
            client_id TEXT NOT NULL REFERENCES {s}.clients(client_id),
            provider_id TEXT NOT NULL REFERENCES {s}.providers(provider_id),
            account_type TEXT NOT NULL CHECK (account_type IN ('INVEST','STOCKS_ISA','CASH_ISA'))
        )""")
        op.execute(f"""CREATE TABLE {s}.instruments (
            instrument_id TEXT PRIMARY KEY,
            asset_type TEXT NOT NULL CHECK (asset_type IN ('EQUITY','ETF')),
            trading_currency TEXT NOT NULL CHECK (trading_currency IN ('GBP','USD','EUR')),
            synthetic BOOLEAN NOT NULL CHECK (synthetic)
        )""")
        op.execute(f"""CREATE TABLE {s}.transfers (
            transfer_id TEXT PRIMARY KEY,
            source_account_id TEXT NOT NULL REFERENCES {s}.accounts(account_id),
            destination_account_id TEXT NOT NULL REFERENCES {s}.accounts(account_id),
            direction TEXT NOT NULL CHECK (direction IN ('INBOUND','OUTBOUND')),
            method TEXT NOT NULL CHECK (method IN ('IN_SPECIE','CASH','MIXED')),
            extent TEXT NOT NULL CHECK (extent IN ('FULL','PARTIAL')),
            requested_at TIMESTAMPTZ NOT NULL, observation_at TIMESTAMPTZ NOT NULL,
            counterparty_id TEXT NOT NULL REFERENCES {s}.providers(provider_id),
            authorisation_recorded BOOLEAN NOT NULL, provider_capability_confirmed BOOLEAN NOT NULL,
            CHECK (source_account_id <> destination_account_id),
            CHECK (counterparty_id <> 'LOCAL'), CHECK (requested_at <= observation_at)
        )""")
        op.execute(f"""CREATE TABLE {s}.instructions (
            instruction_id TEXT PRIMARY KEY,
            transfer_id TEXT NOT NULL REFERENCES {s}.transfers(transfer_id),
            asset_type TEXT NOT NULL CHECK (asset_type IN ('CASH','EQUITY','ETF')),
            instrument_id TEXT REFERENCES {s}.instruments(instrument_id), currency TEXT,
            expected_value {AMOUNT}, settlement_due_at TIMESTAMPTZ NOT NULL,
            CHECK ((asset_type = 'CASH' AND instrument_id IS NULL AND currency IS NOT NULL
                    AND currency = 'GBP' AND expected_value = trunc(expected_value, 2))
                OR (asset_type IN ('EQUITY','ETF') AND instrument_id IS NOT NULL
                    AND currency IS NULL AND expected_value = trunc(expected_value))),
            CHECK (expected_value > 0 AND expected_value < 1000000000000)
        )""")
        op.execute(f"""CREATE UNIQUE INDEX instruction_asset_unique ON {s}.instructions
            (transfer_id, coalesce(instrument_id,''), coalesce(currency,''))""")
        op.execute(f"""CREATE TABLE {s}.source_positions (
            snapshot_id TEXT PRIMARY KEY,
            transfer_id TEXT NOT NULL REFERENCES {s}.transfers(transfer_id),
            account_id TEXT NOT NULL REFERENCES {s}.accounts(account_id),
            instrument_id TEXT REFERENCES {s}.instruments(instrument_id), currency TEXT,
            total_value {AMOUNT}, available_value {AMOUNT}, snapshot_at TIMESTAMPTZ NOT NULL,
            CHECK (available_value >= 0 AND total_value >= available_value
                   AND total_value < 1000000000000),
            CHECK ((instrument_id IS NULL AND currency IS NOT NULL AND currency = 'GBP'
                    AND total_value = trunc(total_value, 2)
                    AND available_value = trunc(available_value, 2))
                OR (instrument_id IS NOT NULL AND currency IS NULL
                    AND total_value = trunc(total_value)
                    AND available_value = trunc(available_value)))
        )""")
        op.execute(f"""CREATE UNIQUE INDEX position_asset_unique ON {s}.source_positions
            (transfer_id, coalesce(instrument_id,''), coalesce(currency,''))""")
        op.execute(f"""CREATE TABLE {s}.raw_evidence (
            delivery_id TEXT PRIMARY KEY,
            stream TEXT NOT NULL CHECK (stream IN
                ('settlement_events','custody_movements','cash_movements')),
            source_system TEXT NOT NULL, source_event_id TEXT NOT NULL,
            instruction_ref TEXT NOT NULL REFERENCES {s}.instructions(instruction_id),
            account_id TEXT NOT NULL REFERENCES {s}.accounts(account_id),
            direction TEXT NOT NULL CHECK (direction IN ('INBOUND','OUTBOUND')),
            instrument_id TEXT REFERENCES {s}.instruments(instrument_id), currency TEXT,
            value {AMOUNT}, effective_at TIMESTAMPTZ NOT NULL, ingested_at TIMESTAMPTZ NOT NULL,
            payload_hash TEXT NOT NULL CHECK (payload_hash ~ '^[0-9a-f]{{64}}$'),
            CHECK (effective_at <= ingested_at),
            CHECK (abs(value) < 1000000000000 AND value <> 0),
            CHECK ((instrument_id IS NULL AND currency IS NOT NULL AND currency = 'GBP'
                    AND value = trunc(value, 2) AND stream <> 'custody_movements')
                OR (instrument_id IS NOT NULL AND currency IS NULL
                    AND value = trunc(value) AND stream <> 'cash_movements')),
            CHECK ((stream = 'settlement_events' AND value > 0)
                OR (stream <> 'settlement_events' AND ((direction = 'INBOUND' AND value > 0)
                    OR (direction = 'OUTBOUND' AND value < 0)))),
            UNIQUE (delivery_id, stream, source_system, source_event_id, payload_hash)
        )""")
        op.execute(f"""CREATE INDEX raw_instruction_index ON {s}.raw_evidence
            (instruction_ref, effective_at, ingested_at)""")
        op.execute(f"""CREATE TABLE {s}.canonical_events (
            stream TEXT NOT NULL, source_system TEXT NOT NULL, source_event_id TEXT NOT NULL,
            first_delivery_id TEXT NOT NULL UNIQUE, payload_hash TEXT NOT NULL,
            PRIMARY KEY (stream, source_system, source_event_id),
            FOREIGN KEY (first_delivery_id, stream, source_system, source_event_id, payload_hash)
                REFERENCES {s}.raw_evidence
                (delivery_id, stream, source_system, source_event_id, payload_hash)
        )""")
        op.execute(f"""CREATE VIEW {s}.canonical_evidence AS
            SELECT r.* FROM {s}.raw_evidence r JOIN {s}.canonical_events c
              ON r.delivery_id = c.first_delivery_id""")
        op.execute(f"""CREATE TABLE {s}.import_receipt (
            receipt_id INTEGER PRIMARY KEY CHECK (receipt_id = 1),
            operational_hash TEXT NOT NULL CHECK (operational_hash ~ '^[0-9a-f]{{64}}$'),
            loaded_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
        )""")


def downgrade() -> None:
    # Deliberately non-destructive. A future reviewed migration can remove data.
    raise RuntimeError("Downgrade would remove operational evidence; not supported")
