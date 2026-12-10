# Foundation validation plan (Stages 0.7–0.10)

Status: proposed controlled implementation baseline; local specification
verification does not imply successful application or regulatory validation.

## Controlled registers

- `configs/scenario_register.csv`: 101 scenario families, with setup,
  trigger, expected observable result, closure expectation, severity and
  business rule references. Multi-variant families must be expanded into
  distinct executable tests. These are requirements, not executed tests.
- `configs/risk_register.csv`: 18 risks, proposed owner roles, preventive
  and detective controls, response and associated scenarios. Roles are
  component responsibilities, not actual employees or assigned sign-offs.
- `configs/acceptance_criteria.csv`: 20 gates with thresholds and evidence
  requirements. The baseline retains PLANNED status; actual gate outcomes
  are recorded in separate execution evidence rather than changing the baseline.
- `configs/requirements_traceability.csv`: all 40 business rules mapped to
  scenario, risk and gate IDs and planned implementation stages.

## Scenario and outcome semantics

CRITICAL means a potential material financial integrity, authority or
control failure; HIGH means a significant operational or control failure;
INFO includes expected valid/intermediate behaviour. Severity is not priority.
A scenario's severity describes the risk under test, not an observed defect.

BLOCK means block the relevant attempted clearance or progression; it does
not necessarily mean a financial discrepancy exists. For missing ISA history,
only administrative closure is blocked if financial controls already pass.
CLEAR_IF_GUARDS_PASS is conditional on all relevant evidence and integrity
checks, never an instruction to clear solely because residuals equal zero.
REOPEN means invalidate affected current closure atomically while retaining
prior decisions. UNCHANGED means no unauthorised closure change for the event
being tested; valid operational transitions may still occur. NOT_APPLICABLE
means closure is not the scenario's primary assertion, not an exemption from
financial controls.

## Evaluation protocol

The public scenario register is a requirements catalogue, not a blind test set.
Start with a small deterministic 20–50 transfer fixture and independently
specified expected outcomes. Generate valid base records before controlled
fault injection. Record actual case IDs, expected outcomes and provenance in
an evaluation-only location. Never expose labels to the decision engine.

Use independent development, validation and final evaluation seed sets.
Before evaluating, freeze generation version, seed allocation, case population,
applicable criteria, thresholds, test oracle and configuration hashes. Hold out
combinations and variation patterns as well as individual seeds. Do not tune on
locked evaluation results; any subsequent revision must use a newly identified
holdout and disclose the earlier result. Verify label population and control
totals using logic independent of the decision engine. Report exclusions and
undefined metrics explicitly.

For critical discrepancy recall, the denominator is applicable independently
labelled critical financial discrepancies, not every scenario row. For critical
incorrect clearance, report absolute count plus the evaluated clearance
population. For replay tests, count authoritative economic effects, not just
request responses. A zero count applies only to the specified finite population.

## Evidence and stage gates

Each implementation stage must maintain a scenario-to-test mapping, actual
results, test configuration, execution identifier and unresolved limitations.
Every mandatory gate is required; no failed critical test or unresolved critical
defect permits release. Noncritical deviations need documented review and cannot
silently redefine the baseline. The 90% critical branch-coverage target applies
to the critical financial modules identified before evaluation, not the tiny CLI.
Simulation uses at least 30 paired replications per primary comparison, reports
uncertainty and sensitivity, and distinguishes simulated handling time from
measured computation. Benchmark 10k transfers using actual generated counts;
no unsupported real-world service-level claim or guaranteed speed improvement.

## Stage 0.10 closure boundary

Local closure requires all existing checks plus the plan verifier, negative
verifier tests, staged whitespace integrity, no unstaged tracked changes and
no unexpected untracked files. Remote CI must be executed after private remote
setup; no hosted CI success is claimed yet. No actual financial functionality,
PostgreSQL or n8n integration, live AI evaluation, or regulatory compliance is
certified by this foundation closure. First commit is a separate explicit step.

## Immediate implementation sequence

Stage 1: independent small fixture, ground truth, deterministic generator and
population conservation. Stage 2: data contracts, database constraints and
migrations. Stage 3: lifecycle and eligibility. Stage 4: three-way reconciliation.
Only then integrate corporate actions, monitoring, API, n8n, AI, simulation and
dashboard. No new runtime dependencies are required by this foundation bundle.
