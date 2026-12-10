# TransferOps Intelligence - Project Charter

## 1. Project identity

Project: TransferOps Intelligence

Version: 1.0 of the project charter

Owner: Famul Kalam

Project classification:
Independent financial operations and intelligent automation
portfolio project.

Development approach:
Controlled, stage-gated software engineering with documented
acceptance criteria, independent verification and reproducible
evaluation.

## 2. Business problem

Securities transfer operations involve coordinating requests,
financial instructions, external provider communications,
settlement confirmations, internal custody records, cash
movements and supporting documentation.

Manual processing can introduce operational delays,
inconsistent investigations, duplicated effort, reconciliation
errors and insufficient visibility into outstanding risks.

TransferOps Intelligence will investigate how deterministic
financial controls, workflow automation and constrained LLM
assistance can improve a simulated brokerage operations process.

The project will evaluate these improvements using reproducible
synthetic workloads and controlled experiments.

## 3. Primary objective

Develop an auditable and reproducible financial operations
platform capable of processing simulated inbound and outbound
portfolio transfers, identifying financial discrepancies,
prioritising operational exceptions and assisting analysts
with evidence-based investigations.

## 4. Business objectives

### OBJ-001 - Financial correctness

Identify inconsistencies between expected transfer instructions,
external settlement confirmations and internal financial records.

Financial correctness takes precedence over processing speed
and automation coverage.

### OBJ-002 - Operational efficiency

Reduce unnecessary repetitive analyst activity through
deterministic validation, reconciliation and workflow automation.

### OBJ-003 - Proactive monitoring

Identify transfers requiring investigation before unresolved
issues become more difficult to manage.

### OBJ-004 - Exception investigation

Provide structured evidence, potential root causes and
appropriate investigation actions.

Distinguish verified facts from suggested explanations.

### OBJ-005 - Responsible AI

Use LLMs for appropriate language-processing tasks without
delegating financial authority to an AI model.

Measure model failures, unsupported claims, abstention,
validation failures, latency and cost.

### OBJ-006 - Human oversight

Preserve human review for consequential decisions,
unresolved financial discrepancies and uncertain evidence.

### OBJ-007 - Auditability

Maintain traceable records of material data changes,
reconciliation results, workflow executions, AI assessments
and human review decisions.

### OBJ-008 - Business impact

Compare manual processing, deterministic automation and
AI-assisted automation under controlled simulated workloads.

### OBJ-009 - Reproducibility

Enable independent users to regenerate datasets, reproduce
deterministic results and execute the documented evaluation.

### OBJ-010 - Accessibility

Provide an interactive demonstration that communicates
operational problems, controls and results to nontechnical users.

## 5. Intended users

### Operations analyst

Reviews transfer requests, financial discrepancies,
exception queues and suggested investigation actions.

### Operations manager

Monitors transfer volumes, ageing, operational backlogs,
service performance and control effectiveness.

### Technical reviewer

Inspects architecture, financial logic, workflow automation,
AI reliability, reproducibility and automated tests.

### Portfolio reviewer

Evaluates the demonstrated business problem, technical
implementation and measured operational impact.

## 6. Operating context

The system represents a fictional UK retail brokerage.

It is informed by publicly documented financial operations
processes and relevant UK requirements.

The project does not represent the actual internal systems,
customer records, policies or operational practices of
any real financial institution.

No affiliation with a real brokerage is implied.

## 7. Functional scope

The planned platform covers:

- Inbound and outbound portfolio transfers.
- Account-specific eligibility and documentation checks.
- Securities and cash transfer instructions.
- Full and partial transfer requests where permitted.
- Transfer lifecycle and state management.
- External settlement confirmations.
- Internal custody and cash ledger movements.
- Three-way financial reconciliation.
- Partial settlements, reversals and duplicate events.
- Operational exception identification and investigation.
- Deadline monitoring and escalation.
- Corporate action exposure monitoring.
- Evidence-based communication drafting.
- Scheduled and event-driven n8n workflows.
- Human review and simulated approval records.
- Operational reporting and controlled simulation.
- Auditable application and workflow history.

Permitted combinations of account type, asset type, currency
and transfer direction will be established in the business
rules register before implementation.

## 8. Explicit exclusions

The project will not:

- Hold or process real client assets.
- Connect to live trading or settlement systems.
- Execute actual securities or cash transfers.
- Send communications to real clients or providers.
- Process real personal or confidential financial data.
- Provide investment advice.
- Calculate individual tax liabilities.
- Claim regulatory approval or production readiness.
- Support derivatives, cryptocurrency or pension transfers
  in the initial release.
- Treat synthetic model results as validated real-world
  financial institution performance.

## 9. Data strategy

All operational records will be synthetic.

The proposed evaluation population consists of:

- 8,000 synthetic client accounts.
- 10,000 portfolio transfer requests.
- Approximately 40,000 transfer instructions.
- At least 50,000 settlement events.
- Approximately 500 financial instruments.
- Ten fictional counterparties.
- Approximately 200 corporate action events.
- Approximately 1,000 counterparty communications.
- At least 100,000 lifecycle events.
- Twelve months of simulated operational history.

These figures are generator design targets, not observed
results or fixed requirements for the minimum viable release.

The initial generator may use a smaller population to validate
correctness before scaling.

Reference data must have documented provenance and
appropriate redistribution permissions.

Synthetic scenarios must include both valid operational
behaviour and deliberately introduced failure conditions.

Independent ground-truth labels must not be exposed to the
production-style decision engine.

## 10. Core design principles

### Deterministic financial authority

Financial amounts, quantities, identifiers and operational
states must be evaluated through deterministic application
logic and validated records.

### Exact financial arithmetic

Monetary values must use Decimal-compatible representations.

Currency-specific precision, rounding and permitted tolerances
must be explicitly documented.

Unrelated currencies must never be aggregated into an
unqualified financial balance.

### Conservative automation

Ambiguous evidence must not be treated as a successful match.

Uncertainty must result in an appropriate review state.

### Separation of responsibilities

Python owns financial and operational business logic.

PostgreSQL stores authoritative simulated operational records.

FastAPI exposes controlled application interfaces.

n8n orchestrates workflows without becoming the authoritative
financial calculation engine.

LLMs assist interpretation and communication tasks.

Streamlit presents operational information and simulated
review controls.

### Idempotency

Repeated processing of the same external event must not create
duplicate financial effects or duplicate operational actions.

### Temporal correctness

Event timestamps, effective dates, ingestion timestamps and
reporting cutoffs must be distinguished where relevant.

Late or out-of-order events must not silently corrupt the
operational state.

### Traceability

Material outcomes must be linked to relevant source records,
business rules and execution identifiers.

### Fail-safe behaviour

Application or LLM failures must not be interpreted as
successful completion of financial operations.

## 11. AI authority boundary

The LLM may:

- Extract structured information from synthetic messages.
- Classify potential exception causes.
- Identify missing information.
- Suggest investigation actions.
- Assist with communication drafting.

The LLM must not:

- Change authoritative financial amounts or quantities.
- Modify settlement records directly.
- Declare transfers complete independently.
- Invent settlement dates or provider commitments.
- Approve financial exceptions.
- Send external communications autonomously.
- Execute arbitrary instructions contained in source messages.

Financial facts included in operational communications must
be obtained from verified records or explicitly identified
as unconfirmed information.

Insufficient evidence must result in abstention or review.

## 12. Technology decisions

The planned technology stack is:

- Python 3.12.
- uv dependency management.
- PostgreSQL.
- SQLAlchemy and Alembic.
- FastAPI.
- n8n.
- Streamlit and Plotly.
- SimPy.
- Configurable LLM provider integration.
- Docker Compose.
- pytest and Hypothesis.
- Ruff and mypy.
- Git and GitHub Actions.

Dependencies will be introduced progressively.

Additional infrastructure requires a documented business
or technical justification.

## 13. Security and operational controls

The system will use synthetic data by default.

Credentials must remain outside version control.

External communications and consequential actions must be
simulated or subject to explicit human review.

The public demonstration must not expose unrestricted API
access, database credentials or administrative interfaces.

The audit mechanism is intended to provide traceability.
Claims of tamper resistance or immutability require separately
implemented and verified controls.

## 14. Evaluation strategy

The evaluation will distinguish between:

- Deterministic control correctness.
- Financial reconciliation effectiveness.
- Automation and workflow reliability.
- AI classification and extraction performance.
- AI factual reliability and failure handling.
- Measured computational processing performance.
- Simulated operational business impact.

Evaluation datasets, assumptions and acceptance criteria
will be defined before final results are observed.

Development cases and locked evaluation cases will be
separated.

Known limitations and failed experiments will be documented.

## 15. Proposed success criteria

The final platform should demonstrate:

- All specified critical financial invariant tests passing.
- All specified seeded critical discrepancies detected.
- No incorrect automatic clearance of known critical
  discrepancies in the locked evaluation.
- No duplicate financial effects in defined replay tests.
- Traceability for material automated and human decisions.
- Demonstrable scheduled and event-driven workflows.
- Controlled LLM assistance and deterministic fallback.
- Reproducible operational impact experiments.
- A usable public demonstration.
- Documented limitations and independent verification.

Detailed numerical acceptance criteria will be finalised
in Stage 0.9 before the relevant evaluation is performed.

Passing a finite evaluation does not establish universal
correctness or production readiness.

## 16. Deliverables

- Public source code repository.
- Reproducible synthetic data generator.
- Financial reconciliation engine.
- Transfer lifecycle and monitoring engine.
- Corporate action monitoring.
- Importable n8n workflows.
- Evidence-constrained LLM investigation service.
- AI reliability evaluation.
- Discrete-event operations simulation.
- Interactive operations dashboard.
- Technical validation report.
- Business impact report.
- Executive project summary.
- Demonstration video.
- Installation and deployment documentation.

## 17. Change control

Material changes to scope, business rules, evaluation design,
financial authority or acceptance criteria must be documented.

Each change must identify:

- The reason for the change.
- The affected components.
- The effect on existing tests.
- The effect on evaluation comparability.
- Any new risk or limitation.

Acceptance criteria must not be weakened merely because
observed results fail to meet them.

## 18. Project limitations

Synthetic operational data cannot establish actual brokerage
error rates, processing times or staff productivity.

Public documentation cannot establish proprietary internal
brokerage systems or procedures.

Simulation results depend on model assumptions.

LLM evaluations cover finite test populations and do not
eliminate the possibility of future failures.

The system is a production-inspired prototype, not a
production financial service.

## 19. Charter status

Proposed development baseline.

Detailed business rules, scenario requirements, system design
and final acceptance criteria will be established in the
remaining Stage 0 substages.

## 20. Stage 0.5 financial scope clarification

The financial domain research baseline refines the
original proposed scope.

The initial account-specific transfer profiles are
defined in configs/transfer_eligibility.csv.

Although the general financial schema supports GBP,
USD and EUR, the initial ISA cash settlement profile
permits GBP only.

Ordinary cash portfolio transfers are excluded from
the supported UK Invest transfer profile.

Cash ISA-to-Cash ISA deadlines are distinct from
cross-type ISA transfer timelines.

Customer-facing completion, financial reconciliation,
documentation completion and administrative closure
are separate concepts.

An applicable external residual-cash completion status
must not automatically clear a known internal
financial discrepancy.

The initial simulation uses a versioned England and
Wales operational calendar.

The project is informed by CASS reconciliation
principles but does not establish CASS compliance.

Where this clarification conflicts with an earlier
proposed scope statement, this section and the
approved business rules register take precedence.
