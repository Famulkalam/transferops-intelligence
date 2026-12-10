# TransferOps Intelligence - Measurement Framework

## 1. Purpose

This document establishes the proposed definitions of
financial, operational, workflow and AI performance measures.

It prevents inconsistent denominators, unsupported efficiency
claims and retrospective selection of convenient metrics.

Detailed acceptance thresholds will be established in
Stage 0.9.

## 2. Measurement populations

The project will distinguish:

- Transfer requests.
- Accepted transfers.
- Transfer instructions.
- Settlement events.
- Reconciliation runs.
- Detected exceptions.
- Ground-truth discrepancies.
- Workflow executions.
- AI investigation attempts.
- Human review decisions.
- Completed transfers.

Metrics must explicitly identify their unit of observation.

Transfer-level and instruction-level metrics must not be
combined without a documented aggregation method.

## 3. Financial reconciliation metrics

### MET-001 - Critical discrepancy recall

Numerator:
Ground-truth critical discrepancies correctly detected.

Denominator:
All ground-truth critical discrepancies in the evaluation.

Report by exception type and severity.

### MET-002 - Exception precision

Numerator:
Detected exceptions confirmed as genuine discrepancies
or defined actionable operational conditions.

Denominator:
All detected exceptions within the evaluated population.

Expected intermediate operational states must not
automatically be classified as errors.

### MET-003 - Incorrect automatic clearance

Numerator:
Ineligible or unresolved cases incorrectly cleared
by automated controls.

Denominator:
All automatically cleared cases in the evaluation.

Also report the absolute number of incorrect clearances
and their severity.

### MET-004 - Automatic reconciliation coverage

Numerator:
Eligible reconciliation units automatically resolved
without manual matching.

Denominator:
All eligible reconciliation units assessed.

Report separately from complete end-to-end automation.

### MET-005 - Financial reconciliation residual

Difference between expected and observed financial values
after applying documented reconciliation rules.

Report separately by:

- Currency for cash.
- Instrument for securities.
- Transfer instruction where appropriate.

Unrelated currencies and instruments must not be summed
into a single unqualified residual.

### MET-006 - Duplicate financial effects

Number of unintended additional financial movements
created through repeated event processing.

Evaluate using defined duplicate and replay scenarios.

## 4. Operational performance metrics

### MET-007 - Internal analyst handling time

Active analyst time spent processing a transfer or
exception, excluding passive external waiting time.

Report the median, mean and upper percentiles.

### MET-008 - Total transfer elapsed time

Time from the defined transfer clock-start event
to the defined completion event.

Incomplete transfers must not be treated as completed
observations.

Report open-transfer ageing separately.

### MET-009 - External provider waiting time

Elapsed time attributable to documented external
counterparty dependencies in the simulation.

Do not assume that internal automation eliminates
external waiting time.

### MET-010 - Deadline breach rate

Numerator:
Eligible transfers that breach the applicable deadline.

Denominator:
Eligible transfers whose deadlines have become
assessable within the reporting window.

Overdue incomplete cases must not be excluded solely
because they have not completed.

Applicable clock-start, business-day and pause rules
must be documented.

### MET-011 - Exception backlog

Number of unresolved exceptions at a specified
reporting timestamp.

Report by severity, category, counterparty and age.

### MET-012 - First-time resolution rate

Numerator:
Resolved exceptions not reopened within the defined
observation period.

Denominator:
Resolved exceptions with sufficient follow-up time.

## 5. Workflow reliability metrics

### MET-013 - Workflow completion rate

Numerator:
Eligible logical workflow runs reaching their
expected successful terminal state.

Denominator:
All eligible logical workflow runs initiated.

Retry attempts must be distinguished from logical runs.

### MET-014 - Recovery success rate

Numerator:
Recoverable failed workflows successfully recovered
without unintended duplicate effects.

Denominator:
All workflows classified as recoverable failures.

### MET-015 - Processing latency

Measured elapsed computational time for defined
ingestion, reconciliation and monitoring workloads.

Record hardware, workload size, configuration
and measurement methodology.

Computational latency is not equivalent to
end-to-end customer transfer time.

## 6. AI reliability metrics

### MET-016 - Classification performance

Evaluate proposed root-cause classifications against
independent evaluation labels.

Report precision, recall, F1 and class-level results.

### MET-017 - Unsupported factual claim rate

Numerator:
Evaluated generated outputs containing at least one
unsupported factual claim.

Denominator:
Generated outputs assessed.

Report critical and noncritical claims separately.

### MET-018 - Accepted unsupported critical claims

Number of outputs containing unsupported critical
financial or operational claims that pass final
automated acceptance controls.

Report absolute counts and the evaluated population.

### MET-019 - Abstention rate

Numerator:
Eligible AI attempts that explicitly abstain.

Denominator:
All eligible AI investigation attempts.

Assess whether abstention was appropriate.

### MET-020 - Guardrail intervention rate

Numerator:
Generated outputs blocked, corrected or routed to
review by deterministic acceptance controls.

Denominator:
Generated outputs subjected to those controls.

Report the reason for intervention.

### MET-021 - AI processing cost

Observed or estimated API expenditure associated
with the evaluated model requests.

Record model, pricing assumptions, token usage,
cache treatment and evaluation date.

### MET-022 - AI service availability

Numerator:
AI investigation attempts receiving a usable
provider response.

Denominator:
AI investigation attempts requiring provider access.

Fallback success must be reported separately.

## 7. Business impact metrics

### MET-023 - Analyst workload reduction

Formula:

(Baseline analyst hours - Automated analyst hours)
divided by Baseline analyst hours.

Use comparable workloads and observation periods.

If the baseline is zero, report the relative
measure as undefined.

### MET-024 - Labour capacity value

Formula:

Estimated analyst hours released multiplied by
the assumed hourly labour cost.

This represents estimated capacity value, not
necessarily realised cash savings.

### MET-025 - Incremental AI value

Difference in relevant performance measures between
deterministic automation and AI-assisted automation.

Include AI operating costs and additional review effort.

### MET-026 - Operational cost comparison

Compare modelled operating costs across the manual,
deterministic automation and AI-assisted scenarios.

Document implementation and recurring costs
where included.

Distinguish included costs from excluded costs.

## 8. Experimental design

Compare three operating models:

A. Manual operations baseline.

B. Deterministic automation.

C. Deterministic automation with controlled AI assistance.

Comparable scenarios should share equivalent incoming
workloads, underlying case complexity and external
provider conditions.

Use repeated simulation runs and suitable uncertainty
intervals.

Vary workload, staffing, exception rates, provider delays,
review effort and AI service availability.

Do not tune the evaluation population to manufacture
a favourable improvement.

## 9. Reporting requirements

Each reported metric must identify:

- Metric identifier.
- Metric definition.
- Unit of observation.
- Evaluation population.
- Numerator and denominator where applicable.
- Reporting timestamp or observation window.
- Exclusions.
- Relevant configuration.
- Result.
- Known limitations.

Undefined metrics must be reported as undefined,
not automatically converted to zero.

## 10. Evidence classification

Every material performance claim must be classified as:

- Measured computational result.
- Deterministic test result.
- Synthetic evaluation result.
- Simulated operational estimate.
- Assumption.
- External sourced fact.

These evidence types must not be presented
as interchangeable.

## 11. Current status

Measurement definitions proposed.

No financial engine, AI evaluation or operational
simulation results are claimed at this stage.
