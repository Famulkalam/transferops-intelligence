# Stages 3–4A: explicit-reference financial baseline

This increment implements executable route-policy and guarded transition functions,
exact three-way reconciliation, and read-only assessments of the accepted Stage 2
operational database. It is not the final Stage 3/4 acceptance exercise.

`make reconcile-baseline` reads canonical evidence in a repeatable-read,
read-only PostgreSQL transaction. Reports contain instruction-level evidence
identities, external/internal totals, residuals and outcome, and transfer-level
eligibility and match summaries. The script saves decision hashes before opening
development/validation evaluation labels. It never opens the locked population.
Generated reports remain ignored by Git. No financial or lifecycle database rows
are mutated. All transfer closure authorisations remain false because actual
approval, provider status, complete-portfolio and closure evidence are absent.
Full portfolio requests are conservatively routed to review in this snapshot.

Reference tests include the 12 separately authored Stage 1 cases, all 108 route
combinations, identity discrepancies, identical replay, conflicting replay,
cutoff and deadline boundaries, approval and lifecycle guards. The large
synthetic labels test agreement with injected constructions, not real-world
accuracy or independently acquired ground truth. Critical counts in the report
refer to the financial discrepancy outcome classes, not every critical scenario
family in the foundation register. Matched instructions are not authorisations.

Stage 3/4B must establish persistent lifecycle history and evidence-derived
state guards, unmatched-evidence quarantine, external-reference and composite
matching, linked reversals, atomic closure invalidation and audit/exception
persistence. The initial PostgreSQL schema does not support those events.
The locked evaluation remains reserved until the final applicable gates are met.
