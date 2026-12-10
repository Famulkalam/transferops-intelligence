# Stage 3/4C — Persistent synthetic lifecycle and analyst review

## Scope

The accepted baseline has 8,000 operational transfers and 26,657 instructions.
Stage 3/4B.2 persisted their assessments and 8,025 investigation items. Migration
`0003_ops_journal` adds an isolated `ops_pilot` schema and two operational review
history tables. The original economic evidence is not changed.

The pilot registry supplies three deliberately designed synthetic case types. Its
initial ownership, approval, position and authorisation attestations are synthetic
fixture facts, not actual external proof. Only these cases can progress through the
full lifecycle. No actual broker API, real user authentication or financial posting
is implemented. The large baseline population still cannot be authorised for closure.

## Event journal

Every accepted command has a case-scoped idempotency identity and sequence.
The case row is locked during append. A repeated command with the same payload
returns the original result; a conflicting command is rejected. The journal retains
structurally valid but financially rejected or ambiguous deliveries and their
advanced matching decisions. Invalid command structures are rejected before append.

Historical decisions and lifecycle transitions are recomputed and compared before
new commands are added. Closure requires exact matching and no unresolved visible
evidence in addition to fixture attestations. Administrative completion requires a
separate document command. A material discrepancy or linked reversal after closure
reopens the case and invalidates the old document flag. The pilot uses a fixed
reporting cutoff and case-isolated candidates. No automatic cross-case candidate
search, quarantine resolution, actual positions reservation or real authorisation.

## Review history

For the real synthetic operational queue, acknowledgement and escalation commands
are persisted with actor label, note, item/run identity and sequence. A row lock
serializes commands for an item. This is not authentication: callers are trusted
local development code. No review action permits resolution or financial clearance.
The live tests roll back review changes. There is not yet an analyst UI.

## Versioned baseline compatibility

The preceding persistence implementation fingerprints its own source. Expanding
its migration guard changes that fingerprint and deliberately generates a new
assessment run identity. The previous runs are retained; the historical summary
is archived in ignored generated data. The installer compares both versions using
bidirectional SQL EXCEPT ALL on all instruction, transfer and investigation decision
fields, ignoring run-specific keys. This is a new assessment version, not duplicate
economic settlement or a doubled current queue. Consumers must scope by run ID.

## Verification

The installer runs the demo before the combined live suite. Three cases are
persisted: securities completion and reopening on linked reversals, ambiguous
matching held for review, and completed outbound GBP cash in the synthetic pilot.
There are nine journal commands in total. The demo is replayed and then read back.
The live concurrent replay test uses the persisted demo cash case. The standard
unit suite remains independent of PostgreSQL. Local quality gates must pass;
production-grade authentication, immutable DB permissions, complete historical
scenario coverage and critical-module branch coverage remain future work.
