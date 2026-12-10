# Stage 3/4B.1 — Advanced evidence pilot and batch regression tests

Stage 3/4A is accepted locally as a read-only explicit-reference baseline. The
full Stage 3 and 4 acceptance gates remain open. This increment adds two things:

1. Direct tests of the batch adapter, including both actual PostgreSQL populations,
   deterministic row ordering, malformed inputs and absent position evidence.
2. A pure, deterministic advanced evidence decision pilot. Matching uses explicit
   instruction reference first, then a registered source-aware external reference,
   then a unique composite of account, stream/source, asset identity, direction
   and applicable observation window. Amount is never used to break a tie.
   The candidate population must be complete for the relevant observation scope;
   callers supply the common effective and ingestion cutoffs. An invalid explicit
   or registered reference is quarantined in the decision output, not rematched.

The pilot separates raw deliveries and source-event identities, preserves a
per-delivery outcome, detects conflicting payloads and ignores identical replays
for economic aggregation. A reversal identifies an original by stream, source
system and source event ID; it must agree with the original instruction identity,
carry an opposite sign, be visible at both cutoffs and not exceed the remaining
original amount. Reversals of reversals are unsupported. Over-reversals and other
invalid evidence require review; accepted movements are not silently discarded.
The assessment records retain evidence delivery IDs and residuals. An unresolved
item can require batch-level review even when a particular instruction has zero
residuals. `review_required` is the unresolved-evidence flag, not a universal
indicator for every non-matched outcome. The pilot never authorises closure.

The original Stage 2 database remains unchanged. The pilot is intentionally not
wired into the baseline importer: the initial tables require known instruction
references and positive normalized originals. A future migration must introduce
unmatched intake, reference mappings, reversal links, persisted exception/audit
records and evidence-derived lifecycle transitions in a transaction. Do not feed
pilot outputs to a financial posting or workflow execution endpoint. No real
funds or assets exist in this project. No labels or locked data are read by this
pilot or the new batch tests. The batch regression test checks the already
observed baseline aggregate counts, not fresh independent ground truth.

`make test-operations-pilot` runs the new unit tests. `make test-operations-live`
runs the two new opt-in PostgreSQL tests; `make reconcile-baseline` remains the
accepted full-population benchmark. The installer also runs the complete live
suite under coverage and stores coverage JSON and JUnit XML in the ignored
`data/generated/stage34b1/` directory. Inspect true branch percentages separately
from combined statement/branch coverage. Neither a passing pilot nor coverage
improvement establishes the final 90% branch gate for all critical components.

Remaining Stage 3/4 work: persistent intake and exceptions, authoritative
reference mappings, lifecycle history, evidence-backed closure, concurrent
transition idempotency, atomic closure invalidation, and locked evaluation later.
