# Release evidence and interpretation

Independent synthetic portfolio. The evidence below is an aggregate release summary of locally executed experiments, not an independent certification or production performance claim. Raw generated datasets, credentials, reserved predictions/labels and runtime logs are intentionally not published. The original research checkout retains the detailed receipts. [Machine-readable aggregate metrics](release_metrics.json) · [Executive case study](transferops-case-study.pdf).

| Evidence | Accepted observation | Interpretation |
|---|---|---|
| Explicit-reference baseline, development + validation | 8,000 transfers, 26,657 instructions; 3,160/3,160 applicable critical discrepancies; zero false financial matches | Same-generator synthetic test; advanced matching separate |
| Frozen reserved evaluation (Stage 13C) | 2,000 transfers, 6,679 instructions; 787/787 critical discrepancies; zero outcome, residual or false-match errors | Predictions fingerprinted before labels opened; generator shared, prior construction validation performed |
| Financial challenges | 720 targeted/seeded financial cases passed | Partial scenario evidence; not all original families |
| Advisory safety | 48,150 rejection probes passed | Deterministic validator probes, not independent live attacks |
| Local model | Original 16 and revised 16 calls; zero preferred-action agreement | Experimental model not promoted |
| Workflow resilience | Five IDs with scoped runtime evidence, including automatic post-commit retry | Not a general unattended workflow service |
| Analyst review | 298 expected, 298 external, 0 internal; two persisted review actions | No financial clearance from analyst action |
| Monitoring | 431 alert candidates; 8,000 missing deadline clocks; 17 separate clock fixtures | Candidates not entitlements, fixtures not actual portfolio deadlines |
| Expanded simulation | 2,160 runs, 72 configurations; all 450 overlapping earlier runs reproduced | Hypothetical assumptions, marginal replication-mean intervals, not joint guarantees |
| Code coverage (Stage 13B.2) | 323 tests; 94.94% combined, 91.84% branch, 95.95% statements | Package coverage only, not final HTML or launcher; 12 selected modules meet 90% branch |
| Clean trial (Stage 14) | Fresh locked environment, 323/323 tests including 20 PostgreSQL integration tests, 83.61 seconds; credential scan passed | macOS ARM64 trial; not a hosted CI result |

## Release decision

The initial Stage 14 trial failed one concurrent journal replay test because the bootstrap omitted the synthetic journal fixtures. The corrected bootstrap creates nine commands across three cases, then independently verifies their histories and verifies zero additional commands on replay. The same unmodified test suite passed 323/323 in the new isolated database. Decision and monitoring fingerprints reproduced. Reserved data was not accessed again. A Starlette/HTTPX test-client deprecation warning remains; dependencies were not upgraded for presentation-only changes.

The public source is a clean snapshot of the accepted staged source, with presentation material added. Historical Git history and local experiment outputs remain in the original research checkout. The maintained local workbench is the reproducible entry point; historical replay is not standalone in the public snapshot.

## Original scope versus released scope

The pre-holdout assessment recorded 18 partial and two open original gates; 32 of 34 critical scenario families had partial mapped evidence and two had no direct mapped evidence (SCN-035, SCN-064). Stage 13C closed the reserved baseline evaluation and Stage 14 demonstrated fresh operational installation. These results strengthen the scoped release, but do not convert the original 20-gate production-style plan into a fully passed register.

The project is released as a synthetic demonstration, not a production brokerage system. The public site is static and read-only. The local synthetic console does not implement production RBAC or general financial posting authority. Live application metrics exclude the reserved evaluation. Hypothetical simulation improvements do not represent actual cost savings or a measured operational uplift. See [release scope](release_scope.md).

## Institution-neutral public presentation

The public presentation and provider-specific source descriptions were anonymised after the accepted clean trial. Original named references and source fingerprints remain in the private research checkout. No financial engine, policies, datasets, tests, or evaluation results were changed; historical fingerprints refer to their original artifacts, not the revised presentation.
