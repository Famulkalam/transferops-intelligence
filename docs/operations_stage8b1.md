# Stage 8B.1 — Transactional settlement intake and bounded retry pilot

Scope: isolated synthetic case `WF02-PILOT-001`, using the existing PostgreSQL
case journal. No mutation of the frozen development/validation financial ledgers.
The dedicated loopback FastAPI pilot accepts strictly validated integer share
quantities as strings. Account, instrument, direction, source and simulated dates
are fixed by the synthetic fixture; this is not general counterparty ingestion.
The test server injects a single HTTP 503 after committing the first external
command. n8n's HTTP node retries the same command once, which must return the
stored result without a second journal entry. It then submits the internal leg.
An identical second workflow execution must insert no new commands. Conflicting
replay and unauthenticated intake are explicitly rejected. The final state is
RECONCILED, not COMPLETED: no administrative document is supplied.

The case and journal entries are durable; attempt counters are in process and
persist only in the ignored runtime receipt. Each runner invocation verifies the
existing case history before submitting anything. A partial previous run can be
resumed; the fixed case is never deleted or reset. The synthetic retry injection
is enabled only by the dedicated pilot server. It is not a production outage
model or a general retry scheduler. No API secrets are written to the workflow.

WF02 is manual at this increment, not an external counterparty webhook. WF08
has one bounded automatic retry demonstration, not a complete durable recovery
service. Scheduled reconciliation, durable workflow runs and attempts, human
review integration, real milestone histories, AI, and complete lifecycle coverage
remain open. The existing WF03/WF04/WF07 read-only pilot is preserved.
