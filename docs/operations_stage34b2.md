# Stage 3/4B.2 — Persistent assessment and investigation records

The accepted explicit-reference reconciliation and advanced evidence pilot are
preserved. This increment moves the baseline's decision output into PostgreSQL.
It does **not** grant financial closure, post financial movements, or claim
that the advanced matching/reversal pilot has been integrated into live intake.

Migration `0002_ops_cases` adds five tables per development/validation schema:
assessment runs, instruction assessments, transfer assessments, investigation
items and assessment audit receipts. The original Stage 2 evidence tables are
not rewritten. The old round-trip verifier is updated to accept the explicitly
reviewed additional migration (and still accepts the original revision).

An assessment run is identified by the operational input receipt, exact policy
file hash, engine source hash and split. Its decision fingerprint includes the
complete sorted instruction and transfer results and investigation items. The
engine re-verifies the source rows before computing, locks the source tables
against concurrent writes and uses the existing import advisory lock. Both
splits are written in a single transaction. A replay verifies every persisted
field rather than inserting a second copy; conflicting results fail closed.
All financial totals and residuals use exact Decimal/NUMERIC values; the database
also checks the three residual identities and disallows a financial match with
nonzero residuals. The JSONB payload retains evidence IDs and other decision
context. The row-by-row round-trip check compares relational and payload fields.

One item is created per non-matched instruction and one per transfer that
requires eligibility review/rejection. Critical discrepancy types use the
existing baseline CRITICAL definition; ordinary pre-due partial and awaiting
settlement cases are monitor items, not necessarily errors. Other instruction
outcomes are high severity. These are run-scoped investigation records, not yet
an evolving exception case management system. No financial closure is allowed
because the baseline lacks full lifecycle evidence. The audit receipt records
counts and the decision hash. Append-only history is an application convention,
not a cryptographic or database-role immutability guarantee. Local application
credentials can still write to the database. No locked data or labels are read
by the persistence command. Existing baseline regression evaluation continues
to read development/validation labels only after decisions are saved.

`make persist-assessments` creates or replays the current run.
`make verify-assessments` verifies it without new assessment inserts.

Remaining before complete Stage 3/4 acceptance: persistent unmatched intake and
external-reference mapping, linked reversal persistence, an evolving exception
queue and analyst review decisions, evidence-derived lifecycle transitions and
atomic closure/reopening with transaction and concurrency tests. The present
migration intentionally does not alter existing financial movement constraints.
The 90% critical branch coverage gate remains open; coverage gaps in the original
repository, lifecycle and reconciliation modules are not waived by this change.
