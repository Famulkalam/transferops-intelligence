# Stage 1 - Synthetic transfer evidence

## Scope and purpose

This is a deterministic case-based synthetic workload, not real brokerage data.
It supports later ingestion, lifecycle, reconciliation and benchmark development.
No operational engine or approval control is evaluated at this stage.

The reference cases in `tests/fixtures/reconciliation_reference.csv` were
written separately from the random generator. They pin exact arithmetic for
12 cases, including outbound direction and fractional currency aggregation.

## Population and splits

| Split | Requests | Owners | Local + external accounts |
|---|---:|---:|---:|
| Development | 6000 | 2400 | 4800 |
| Validation | 2000 | 800 | 1600 |
| Locked synthetic evaluation | 2000 | 800 | 1600 |

Each split shares the fictional reference universe (500 instruments, ten
external providers), but owners, accounts and instruction IDs are disjoint.
One owner has two accounts; owners can recur within a split. Cases are independent
snapshots, not a sequential multi-transfer simulation of account balances.
There are 4,000 owners and 8,000 accounts across splits, including external accounts.
Request dates span 2026; evidence and observation dates may extend into early 2027.

The fixed development and validation seeds are in the configuration. A local
random locked seed is retained under ignored `data/generated/stage1/locked_seed.txt`.
Keep it and the manifest unchanged during subsequent development. The seed hash
is included in the manifest. This is a frozen synthetic holdout, **not** a blind
or independently collected real-world test set. The generation logic is public.
Do not inspect locked labels or tune the engine using locked outcomes before the
final evaluation. Stage 1 integrity checks inspect the labels by design.

## Construction and data contracts

Every transfer begins from an eligible account route and a positive expected
movement. Whole equity/ETF quantities and GBP cash values are exact strings.
The source snapshot is case-specific and one day before the request. Full
portfolio cases assume the listed snapshots exhaust relevant holdings/balances;
no fractional or disposal scenarios are claimed here. All baseline ownership,
authorisation and provider flags are positive synthetic assumptions.

An artificial agreed instruction settlement date is request plus ten calendar
days. This is a synthetic instruction deadline, not a broker service target.
Observation timestamps are seven or fourteen days after request. Timestamps
are UTC. Neither trade settlement cycle nor ISA deadline is inferred here.

External confirmations and custody/cash postings are separate files. They
share the planned quantity but use different partition sizes and ingestion
times. External quantities are positive normalised values; ledger movements
are signed (inbound positive, outbound negative). Identity is source system
plus source event ID, while delivery IDs distinguish repeated deliveries.

The seeded construction can introduce internal/external shortages, over-delivery,
missing postings/confirmations, partial settlement before/after due date,
awaiting settlement and identical replays. Actual frequencies are artificial,
not estimates of real error rates. Labels describe the injected construction,
including residuals and an arithmetic clearance candidate. They do not certify
eligibility, ownership, lifecycle or financial closure in a real engine.

## Independent verification

The validator reads CSV evidence and uses Decimal, independent of the integer
arithmetic used by the generator. It recomputes signed and normalised totals,
checks ownership, route compatibility, positions, identifiers, temporal bounds,
manifest hashes and per-instrument/currency residuals. It handles identical
replays as one economic movement. It checks construction labels against the
observed evidence. This is dataset QA, not the operational reconciliation engine.
No numeric aggregation across unrelated units is permitted.

The supplied reference fixtures are separate hand-authored arithmetic checks.
Later tests must use them to exercise the implemented engine, including all
identity variants of SCN-048, rather than treating fixture validation as coverage.

## Storage and regeneration

Run `uv run --locked python scripts/generate_synthetic_data.py` from repo root.
The output is under ignored `data/generated/stage1/<split>/`. The `operational/`
folder contains only operational records; `evaluation/labels.csv` is separate.
Never pass the evaluation folder to the ingestion or reconciliation engine.
Directory separation is not an access-control boundary; Stage 2 onward must
restrict inputs explicitly. No generated dataset is added to Git.

`--verify-only` verifies existing hashes and data without regenerating. A normal
rerun reconstructs a candidate and refuses to overwrite a differing existing
manifest. If a dataset must change, version the dataset and retain its prior
manifest and rationale. `verification_summary.json` records independently
reconstructed controls by unit. Generated counts are reported, not invented.

## Deferred scenarios and limitations

This bundle produces 10 large-population construction families and 12 small
reference cases, not all 101 scenario families. The remaining invalid requests,
identity variants, reversals, conflicting replays, late events, complete lifecycle
history, corporate actions and communications will be supplied as dedicated
fixtures during the appropriate implementation stages. No fabricated event
counts or gate pass claims are made for these deferred components. The initial
instruction counts are a result of route mix, not forced to equal 40,000.
The 10,000-case generation exercise is not the Stage 13 performance benchmark.
