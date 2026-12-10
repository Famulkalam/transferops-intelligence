# TransferOps Intelligence - System Architecture

Version: 1.0

Status: Proposed implementation architecture.

## 1. Architectural approach

Use a modular Python application with PostgreSQL as the
authoritative operational database.

Use separate services only where they provide a clear
operational benefit.

The initial application is a modular monolith, not a
distributed microservice system.

This avoids unnecessary infrastructure complexity while
preserving explicit component boundaries.

## 2. Component responsibilities

### Domain layer

Owns financial types, identifiers, business invariants,
account eligibility and permitted operational decisions.

Must not depend on n8n, Streamlit or an LLM provider.

### Data generation

Produces deterministic synthetic operational datasets.

Generate valid underlying financial activity before
injecting controlled discrepancies and operational failures.

Ground-truth evaluation records must remain isolated
from production-style decision logic.

### Ingestion

Validates incoming schemas, identifiers, source ownership,
timestamps, values and event identities.

Malformed or contradictory records enter quarantine or
manual review rather than being silently discarded.

### Database

PostgreSQL stores authoritative records.

SQLAlchemy provides database access.

Alembic controls schema migrations.

Financial events, reconciliation results, workflow attempts
and material decisions must retain traceable history.

### Lifecycle

Applies the permitted transitions in
configs/lifecycle_transitions.csv.

Transition guards are implemented in Python.

A matching transition row is necessary but not sufficient
for an authorised state change.

### Reconciliation

Compares expected instructions, external confirmations
and independently represented internal financial movements.

Financial clearance requires numerical agreement,
identity agreement and all applicable control checks.

### Corporate actions

Identifies possible exposure to relevant issuer events.

Produces alerts and review requirements.

Does not independently authorise entitlement payments
or modify expected financial quantities.

### Monitoring

Calculates configured deadlines, transfer ageing,
outstanding evidence and operational priority.

Distinguishes service targets, guidance-based timetables
and internal escalation thresholds.

### Exception management

Creates, updates, assigns and resolves exceptions.

Retains severity, operational priority, evidence and
resolution history as separate attributes.

### Application API

FastAPI exposes validated application commands and queries.

API handlers delegate business decisions to the
application and domain layers.

### Workflow orchestration

n8n invokes controlled application interfaces.

It must not write directly to authoritative financial tables.

The eight initial workflows are defined in
configs/workflow_registry.csv.

### AI assistance

Produces structured, non-authoritative assessments.

A separate validation layer checks output schemas,
evidence references and permitted recommendations.

A deterministic fallback remains available.

### Simulation

SimPy compares manual, deterministic and AI-assisted
operating models using controlled synthetic workloads.

Simulation assumptions do not become financial business rules.

### Dashboard

Streamlit presents operational metrics, reconciliation results,
exception investigations and simulated human reviews.

Material actions invoke controlled application commands.

## 3. Dependency direction

Domain logic is independent of presentation and orchestration.

Application services depend on domain interfaces.

Database adapters implement persistence responsibilities.

FastAPI invokes application services.

n8n and Streamlit use controlled API interfaces.

The LLM provider is accessed through an isolated adapter.

The application must not require a live LLM response to
perform deterministic financial reconciliation.

## 4. Financial event architecture

An incoming operational event contains:

- Internal event identifier.
- Source system identifier.
- Source event identifier.
- Event type and schema version.
- Related account, transfer or instruction references.
- Effective timestamp.
- Ingestion timestamp.
- Canonical payload fingerprint.
- Source provenance.
- Processing disposition.

The original evidence must remain available for investigation.

Corrections and reversals are new linked events.

## 5. Idempotency and conflicting evidence

The source system and source event identifier form
the external event identity.

An identical repeated identity and canonical payload
must not create additional financial effects.

The same identity with conflicting content must generate
a data integrity exception.

Canonical fingerprints must be versioned and computed
from normalised structured values.

Transport metadata such as retry timestamps must not
accidentally change financial event identity.

The duplicate-prevention control must be enforced through
database constraints as well as application validation.

Each business operation must have a stable idempotency key.

Repeated workflow execution must not create duplicate
postings, exceptions, reviews or communications.

## 6. Transaction boundaries and concurrency

Use a database transaction for each atomic business operation.

Authoritative event persistence, affected state updates,
material audit records and necessary outbox records must
commit together where they constitute one operation.

Use uniqueness constraints and appropriate locking or
optimistic version checks to prevent concurrent duplicates.

A failed operation must not leave a partial financial update.

Network calls to n8n or LLM providers must not be held
inside long-running financial database transactions.

Outbox dispatch is separately retryable and idempotent.

## 7. Financial representation

Use Decimal at authoritative Python financial boundaries.

Reject floating-point inputs for authoritative amounts.

Use exact database numeric types.

Initial cash precision is two decimal places for GBP,
USD and EUR, subject to the permitted account profile.

Transferred securities use whole units.

Portfolio snapshots may represent fractional holdings.

Reject unsupported precision before database insertion,
rather than relying on database rounding.

Expected transfer quantities and amounts are positive.

Direction is stored separately.

Internal ledger movements use inbound-positive and
outbound-negative signed values.

Reconciliation normalises direction before comparison.

Reversals have the opposite sign of their original movement.

Cash and securities must not be netted across unrelated
accounts, currencies or instruments.

## 8. Temporal consistency

Store operational timestamps as timezone-aware values.

Persist timestamps in UTC.

Use Europe/London for applicable business calendar
and reporting-date calculations.

Date-only corporate action and deadline attributes
must retain their intended local date semantics.

As-of evaluation uses both effective and ingestion cutoffs.

Evidence not yet ingested at the reporting cutoff
must not appear in historical results.

Late evidence creates a new assessment without deleting
previously issued reconciliation results.

## 9. Matching architecture

Apply validation before matching.

### Tier 1 - Explicit instruction reference

Validate the explicit reference against account,
counterparty, direction, asset identity and currency.

A conflicting explicit reference must not be ignored
by silently falling back to another matching method.

### Tier 2 - Unique external reference

Use the source-aware external reference where it
uniquely identifies an eligible instruction.

### Tier 3 - Controlled composite matching

Use approved combinations of transfer reference,
counterparty, account, direction, instrument or currency.

Candidate uniqueness and permitted temporal conditions
are required.

### Tier 4 - Manual investigation

Use review where references are missing, contradictory
or ambiguous.

Amount or quantity equality alone is insufficient.

Do not use LLM-generated matches as authoritative matches.

Aggregate valid partial movements only after identifying
the correct instruction.

## 10. Reconciliation outcomes

For each instruction:

External residual = expected - external confirmed.

Internal residual = expected - internal booked.

Cross-record residual = external confirmed - internal booked.

The residual equations apply after direction normalisation.

The three main evidence populations remain independent.

Possible outcomes include:

- MATCHED
- AWAITING_SETTLEMENT
- PARTIALLY_SETTLED
- OVERDUE_PARTIAL
- MISSING_EXTERNAL_EVIDENCE
- MISSING_INTERNAL_POSTING
- QUANTITY_OR_AMOUNT_MISMATCH
- IDENTITY_MISMATCH
- OVER_DELIVERY
- AMBIGUOUS_MATCH
- CONFLICTING_EVENT
- REVERSAL_REVIEW

An expected intermediate state is not automatically
a financial exception.

Financial closure requires complete financial evidence
and applicable integrity controls.

Zero residuals alone cannot establish closure.

## 11. Lifecycle and closure

Maintain the operational lifecycle independently from:

- Customer-facing completion.
- Securities reconciliation.
- Cash reconciliation.
- Documentation completion.
- Financial control closure.
- Administrative closure.

RECONCILED means all required financial controls pass.

COMPLETED means administrative closure controls also pass.

A material reversal or accepted contradictory event
must invalidate affected closure in the same business
operation and route the case to investigation.

The historical reconciliation decision remains recorded.

Rejected or cancelled cases receiving unexpected late
financial movements must remain under exception monitoring.

Do not silently transform rejected or cancelled cases
into successful completed transfers.

## 12. Security and authority

All authoritative financial writes use controlled services.

No public user or LLM provider receives database credentials.

The LLM cannot directly change operational state,
authorise clearance or execute financial movements.

External messages are untrusted input.

Human review decisions must include actor, evidence,
reason and timestamps.

Human review cannot override financial conservation
or manufacture missing evidence.

Audit records are intended to be append-only through
application interfaces.

Do not claim cryptographic immutability unless implemented
and independently verified.

## 13. Local deployment

The full local deployment will contain:

- PostgreSQL.
- FastAPI application.
- n8n.
- Streamlit dashboard.

Docker Compose will coordinate service startup,
health checks and network configuration.

Database and administrative interfaces are local-only
unless an explicitly reviewed deployment requires otherwise.

Credentials are supplied outside version control.

## 14. Public demonstration

The public demonstration uses synthetic records only.

It must not expose unrestricted financial write interfaces,
n8n administration, database access or paid LLM credentials.

Cached, mock and live AI outputs must be distinguishable.

A smaller public demonstration may use packaged synthetic
fixtures while the complete stack remains locally reproducible.

## 15. Failure handling

Database failure:
Reject incomplete operations and preserve retry safety.

Invalid source data:
Quarantine and expose a reason.

Provider timeout:
Use bounded retries and explicit outstanding state.

Workflow failure:
Record the failed attempt and route exhausted retries
to investigation.

LLM failure:
Use deterministic fallback or human review.

Unexpected financial contradiction:
Invalidate affected clearance and investigate.

Unknown configuration:
Fail closed rather than assume eligibility.

## 16. Implementation sequence

First implement a small scenario-controlled dataset.

Then implement validated data contracts and persistence.

Then implement lifecycle and reconciliation.

Only after financial controls are reliable should
operational workflows and AI assistance be introduced.

Scale testing follows correctness testing.

## 17. Architecture limitations

This is a production-inspired prototype.

It does not implement live settlement connectivity,
complete regulated custody accounting or a full
financial institution security infrastructure.

Database constraints, transaction behaviour, API access,
workflow recovery and failure handling remain to be
implemented and behaviourally tested.
