# Stage 2 - PostgreSQL operational persistence

## Scope and authority

This stage persists the accepted Stage 1 case-based data. It is not a live
brokerage, a continuous custody ledger or a CASS compliance implementation.
Stage 3 owns eligibility and lifecycle decisions; Stage 4 owns reconciliation,
exception classification, ambiguous matching, reversals and financial closure.
Stage 2 validates and stores the currently supported, explicitly referenced
Stage 1 evidence; invalid identity or conflicting replay fails the complete
import. A later ingestion service will quarantine unsupported/unmatched events.
No decisions or ground-truth labels are persisted in these operational schemas.

## Local service

Docker Compose project `transferops-intelligence`, PostgreSQL 16 image,
loopback port 55432, named volume. The local password is generated into ignored
`.env.stage2` with permissions 0600. This is a dedicated development database;
the bootstrap user is a database superuser and is NOT a production role model.
Never expose the service or deploy this Compose configuration publicly.
The PostgreSQL image uses a major-version tag; record the actual server version
in each verification run. Dependencies resolve via uv and are locked locally.
No existing `.env` or other project service is modified. Use `make db-stop` to
stop the service without deleting its volume. Do not use `down -v` for recovery.

## Data mapping

`ops_development` and `ops_validation` contain the same schema, with separate
primary keys, foreign keys and import receipts. The locked split remains in
Stage 1 storage until the final synthetic evaluation protocol is implemented.

| Operational input | Database representation |
|---|---|
| clients | clients |
| counterparties | providers (ten external + explicit LOCAL reference) |
| accounts | accounts |
| instruments | instruments |
| transfers | transfers |
| instructions | instructions |
| source_positions | source_positions |
| settlement_events, custody_movements, cash_movements | raw_evidence, discriminated by stream |
| Canonical evidence | canonical_events plus canonical_evidence view |
| Import provenance | import_receipt |

The Stage 1 records deliberately include repeat deliveries. `raw_evidence`
preserves delivery IDs; `canonical_events` has a primary key consisting of
stream, source system and source event ID. It references the first raw delivery
through a composite foreign key including the payload fingerprint. The loader
rejects a different payload for an existing identity. Financial queries must
use canonical_evidence, not the raw delivery table. Stage 2 does not interpret
reversal events or accept unmatched evidence; those require later schema and
service development. The canonical fingerprint is version 1 of the frozen
Stage 1 typed payload; delivery_id is excluded. Ingestion time belongs to this
frozen record; live transport retry metadata must be treated separately later.

## Exactness and transaction design

CSV inputs require canonical whole units or two-decimal cash, finite values,
explicit timezone, and exact field names. Amounts are parsed as Decimal, not
float. PostgreSQL uses unconstrained NUMERIC plus finite range and truncation
checks so excess scale is rejected rather than rounded. The initial cash
profile is GBP; instrument trading currency may be GBP/USD/EUR. Cross-table
identity rules are checked by the Stage 1 validator and operational loader;
not every domain rule is enforced by a database constraint.

Alembic revision 0001_stage2 is an explicit immutable SQL migration. No automatic
create_all or destructive reset is used. Rollback of this first schema through
Alembic is deliberately disabled to avoid silently deleting evidence. A future
reviewed migration can modify it. The import obtains a transaction-scoped
advisory lock, validates input operational hashes, persists both splits in a
single transaction, and verifies all rows before commit. A repeated import
must match the recorded operational hash and every existing row; no overwrites.
The import receipt does not include labels, seeds or hashes of evaluation files.

## Verification and gates

- `make check` runs the existing static controls and automated unit tests.
- `make verify-data` is the Stage 1 generator-side validator (separate authority).
- `make db-up` starts the local service; `make db-migrate` applies migrations.
- `make db-load` imports both allowed populations; repeat to check no new writes.
- `make verify-db` verifies every typed row, canonical SQL totals by stream and
  measurement unit, migration revision, and absence of evaluation schemas/tables.
- `make test-db` explicitly enables three live integration tests covering
  constraint rejection, rollback, and concurrent replays. They are skipped in
  default offline CI; live test evidence is mandatory for local Stage 2 closure.
- `make db-stop` stops the service, preserving the volume.

Expected local source population: 8,000 requests, 26,657 instructions,
6,400 accounts, 3,200 owners, 52,903 external raw deliveries, 45,152 custody
raw deliveries and 6,556 cash raw deliveries. Canonical counts are determined
by the data, not set in advance. The 2,000 locked cases are not imported.
The Stage 1 input manifests and files must remain unmodified.

Stage 2 is accepted only after the local live controls pass and evidence is
reviewed. Database access control, production durability, CI database service
configuration, continuous ingestion, all remaining logical entities and
financial application acceptance gates remain outstanding.

## Technical references

- PostgreSQL 16 numeric types: https://www.postgresql.org/docs/16/datatype-numeric.html
- PostgreSQL constraints: https://www.postgresql.org/docs/16/ddl-constraints.html
- SQLAlchemy PostgreSQL dialect: https://docs.sqlalchemy.org/en/20/dialects/postgresql.html
- Docker PostgreSQL image: https://hub.docker.com/_/postgres
