# Stage 5/6 — Read-only operational monitoring increment

This increment adds deadline policy calculation, synthetic corporate-action candidate alerts and
explainable ranking of the existing investigation queue. It leaves the Stage 3/4C evidence and
all assessment versions unchanged. It creates no financial postings and no database migration.

## Deadline policies and evidence

The five configured policies retain their original classification. Calendar arithmetic uses local
Europe/London dates, starting after the clock day. The versioned England and Wales calendar
covers 2026–2027 and is sourced from https://www.gov.uk/bank-holidays (checked 2026-12-10).
Unsupported dates, invalid evidence, or missing clocks do not produce an invented deadline.
The clock evaluator is for explicitly supplied synthetic evidence; DLP-003 revised-instruction
and valid later-date histories are not yet modelled. Completion timestamps supplied to the
pure evaluator must already have passed their own evidence and visibility checks.

Stage 1 request timestamps are not validated-request timestamps or receiving-manager instructions.
Accordingly, all baseline deadline rows contain a request age and a missing-clock status, not
an official deadline or regulatory breach. DLP-004 and DLP-005 require separate milestones that
are not present in the baseline population. The pilot evaluator tests them separately. The
settlement due dates used by the baseline reconciliation are simulated instruction targets,
not legal transfer deadlines.

## Corporate-action alerts

The public fixture contains 200 explicitly fictional action notices across the 500 fictional
instruments, covering dividends, splits, reverse splits, mergers, spin-offs, delistings and
identifier changes. A candidate alert requires matching instrument identity, a visible announcement
and receipt at the transfer observation time, and an effective time in the request-to-observation
window or the next seven days. Matching or completed-looking evidence does not suppress an alert.
An alert indicates possible overlap, not an entitlement, an actual holding, or a claim that
settlement is still in flight. No terms, cash entitlements or adjustments are inferred or posted.

## Investigation ordering

Rank separately per development/validation assessment run by existing severity, distinct linked
corporate-action count, request age and stable item identifier. This is a deterministic transparent
triage convention, not a trained risk score or financial probability. All original items and
severities must be conserved. Historical assessment versions must not be counted as current work.
Corporate-action candidate alerts are a separate output; they are not extra persisted exceptions.

## Execution and boundaries

`make monitor-operations` reads PostgreSQL in read-only repeatable-read transactions, checks the
run fingerprint and population, and creates ignored CSVs and a JSON summary. The installer repeats
it into a temporary output directory and compares all report hashes and bytes. A new active run
must be explicitly selected and verified first. No evaluation labels or locked data are loaded.

The increment does not implement authoritative corporate-action adjustments, complete deadline-clock
histories, persistent alerts, authenticated case resolution or automated n8n execution. These remain
release requirements. Stage 3/4 full-population advanced intake also remains open; the isolated
journal is not a production-grade ledger. Critical branch-coverage gaps remain tracked.
