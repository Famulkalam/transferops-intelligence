# TransferOps Intelligence - Development Log

## Project governance

Development follows a staged acceptance process.

A stage is accepted only when its required deliverables and
verification evidence have been reviewed.

Failed controls must be investigated before dependent
development proceeds.

Planned functionality must not be presented as implemented.

## Stage register

| Stage | Description | Status |
|---|---|---|
| Environment | Development environment preparation | Accepted |
| 0.1 | Repository initialisation | Accepted |
| 0.2 | Dependency management | Accepted |
| 0.3 | Engineering quality controls | Accepted locally |
| 0.4 | Project charter and scope | Accepted |
| 0.5 | Financial domain and business rules | Accepted |
| 0.6 | System architecture | Accepted |
| 0.7 | Operational scenario register | Accepted |
| 0.8 | Risk register and governance | Accepted |
| 0.9 | Requirements and acceptance criteria | Accepted |
| 0.10 | Independent verification and closure | Accepted |
| 1 | Synthetic data generation | Accepted |
| 2 | PostgreSQL and data contracts | Accepted |
| 3 | Transfer lifecycle | In progress |
| 4 | Financial reconciliation | In progress |

## Environment preparation

### Status

Accepted.

### Verified configuration

- macOS 26.2.
- Apple Silicon ARM64 architecture.
- 16 GB physical memory.
- Docker Engine 29.2.0.
- Docker Compose 5.0.2.
- uv 0.13.13.
- uv-managed Python 3.12.16.
- Visual Studio Code with required extensions.

### Known environment limitations

A separate Homebrew Python 3.12 interpreter produced
an inspection warning.

The project is configured to use uv-managed Python
exclusively. The affected Homebrew interpreter remains
outside the project environment.

An unrelated Microsoft Homebrew tap warning was also
observed. It does not currently affect project development.

## Stage 0.1 - Repository initialisation

### Status

Accepted.

### Delivered

- Independent project directory.
- Git repository with main as the initial branch.
- Isolated Python virtual environment.
- Pinned Python version.
- Initial project configuration and lockfile.
- Git security exclusions.
- Project-specific VS Code configuration.

### Verification evidence

- Native ARM64 interpreter confirmed.
- Project virtual environment confirmed.
- Decimal arithmetic checks passed.
- SQLite database operation passed.
- TLS configuration check passed.
- JSON serialisation passed.
- Required project paths verified.
- VS Code configuration verified.

## Stage 0.2 - Dependency management

### Status

Accepted.

### Delivered

- Python package standardised to transferops.
- Distribution named transferops-intelligence.
- Versioned console entry point.
- Professional project metadata.
- Locked development dependencies.
- Ruff linting and formatting configuration.
- Strict mypy configuration.
- pytest and branch coverage configuration.
- Initial unit and property-based tests.
- Initial README.

### Verification evidence

- 14 automated tests passed.
- Final reported test runtime: 0.24 seconds.
- Initial combined line and branch coverage: 83.33%.
- Ruff linting passed.
- Ruff formatting passed.
- Strict mypy passed.
- Dependency compatibility passed.
- Lockfile validation passed.
- Wheel built successfully.
- Source distribution built successfully.
- Console and module execution verified.

The initial coverage shortfall related to direct module
execution. No financial reconciliation engine was implemented
during this stage.

## Stage 0.3 - Engineering quality controls

### Status

Accepted locally.

### Planned deliverables

- Standard development Makefile.
- Independent foundation verification script.
- Pre-commit quality controls.
- Secret detection.
- GitHub Actions CI configuration.
- Safe environment configuration template.
- Additional CLI execution tests.
- Permanent development log.

### Verification evidence

- 16 automated tests passed.
- Final test runtime: 0.32 seconds.
- Combined line and branch coverage: 83.33%.
- Ruff linting and formatting passed.
- Strict mypy checks passed.
- Dependency integrity and compatibility passed.
- Independent foundation verification passed.
- Wheel and source distribution builds passed.
- All six pre-commit controls passed.
- Synthetic credential rejection passed.
- Temporary security fixture removed.
- All 19 intended foundation files staged.
- Staged whitespace checks passed.

### Outstanding verification

GitHub-hosted CI execution remains deferred until
remote repository setup.

Coverage does not include the separately executed
CLI subprocess path under the current configuration.

Secret detection is heuristic and does not guarantee
that all possible credentials will be identified.

## Development decisions

### DEC-001 - Managed Python

Use uv-managed Python to isolate the application from
unrelated system interpreter issues.

### DEC-002 - Progressive dependencies

Introduce application dependencies only when required
by the corresponding development stage.

### DEC-003 - Financial arithmetic

Use Decimal for monetary calculations. Database monetary
precision will be specified during database design.

### DEC-004 - Financial authority

Deterministic application logic and validated operational
records will remain authoritative.

LLM-generated suggestions must not independently change
financial balances, execute transfers or authorise completion.

### DEC-005 - Development data

Use synthetic operational data. No real customer data
or credentials may be included in the public repository.

### DEC-006 - Evidence-based reporting

Project performance claims must be supported by actual
recorded tests, measurements or controlled experiments.

## Stage 0.4 - Project charter and scope

### Status

Accepted.

### Deliverables

- Formal project charter.
- Measurement framework.
- Release plan.
- Explicit financial and AI authority boundaries.
- Proposed business objectives and project scope.

### Verification evidence

- Ten business objectives established.
- Twenty-six performance metrics established.
- Five planned releases established.
- Sixteen automated tests passed.
- Final test runtime: 0.27 seconds.
- Existing engineering controls passed.
- All six repository security hooks passed.
- Twenty-two intended files staged.
- Staged whitespace verification passed.

The standalone structural verification output was
not supplied separately. Identifier and structural
checks are incorporated into Stage 0.5 verification.

## Stage 0.5 - Financial domain and business rules

### Status

Accepted as the development specification.

### Deliverables

- Financial source register.
- Forty proposed business rules.
- Account-specific transfer eligibility configuration.
- Transfer deadline configuration.
- Financial domain model.
- Research-driven scope clarification.

### Key design refinements

- Separate customer-facing completion from financial closure.
- Separate ISA documentation from financial settlement.
- Distinguish Cash ISA-to-Cash ISA deadlines from other routes.
- Restrict initial ISA cash settlement to GBP.
- Exclude ordinary Invest cash portfolio transfers.
- Require three-way transfer reconciliation.
- Distinguish transfer-level controls from CASS compliance.

### Verification evidence

- 19 numbered source records verified structurally.
- 40 business rules verified structurally.
- 24 eligibility policies verified.
- All 108 eligibility combinations assessed.
- 26 conditionally eligible and 82 rejected combinations.
- Five deadline configurations verified.
- 16 automated tests passed.
- Financial specification verification passed.
- Engineering and repository security checks passed.
- 28 intended files staged at Stage 0.5 verification.

### Remaining limitations

Structural verification does not establish real-world
financial correctness or regulatory compliance.

Executable financial controls remain to be implemented.

GitHub-hosted CI execution remains outstanding.

## Stage 0.6 - System architecture

### Status

Accepted as the architecture specification.

### Deliverables

- Component and service architecture.
- Logical financial data dictionary.
- Lifecycle transition configuration.
- Workflow specification.
- Persistent architecture verification.

### Prior local verification checklist

- Integrated architecture verification.
- Engineering and security checks.
- Repository integrity verification.

### Closure evidence

All three specification verifiers, engineering checks and local security hooks passed at Stage 0.6.
Architecture acceptance does not establish executable financial correctness or hosted CI success.

<!-- BEGIN FOUNDATION PLAN BUNDLE -->
## Stage 0.7 - Operational scenario register

### Status

Accepted as the local development specification.

101 planned scenario families, including 34 critical families. All 40 rules
are mapped. These are specifications, not executed application tests.

## Stage 0.8 - Risk register and governance

### Status

Accepted as the local development specification.

18 proposed risks, preventive and detective controls, owner roles and responses.

## Stage 0.9 - Requirements and acceptance criteria

### Status

Accepted as the local development specification.

20 planned acceptance gates and a 40-rule traceability matrix. The public
catalogue is not a blind holdout; evaluation seeds and labels must be isolated.

## Stage 0.10 - Independent verification and closure

### Status

Accepted as the local development specification.

The bundle adds a permanent structural verifier and seven verifier tests.
Actual application tests, independent financial evaluation and remote CI remain
outstanding. No first commit or remote upload has been performed by this bundle.
<!-- END FOUNDATION PLAN BUNDLE -->

<!-- BEGIN STAGE 1 BUNDLE -->
## Stage 1 - Synthetic data generation

### Status

Accepted locally based on the Stage 1 dataset and engineering verification.

Case-based synthetic data; separate operational and evaluation files.
10,000 requests targeted, 12 hand-authored arithmetic cases and ten
large-population construction families. Actual financial engine and
acceptance gate execution remain pending. See synthetic_data_methodology.md.
<!-- END STAGE 1 BUNDLE -->

<!-- BEGIN STAGE 2 BUNDLE -->
## Stage 2 - PostgreSQL and data contracts

### Status

Accepted locally based on engineering and live database verification.

Development and validation only. Locked evaluation is not imported.
Exact numeric storage, transactional import and canonical event identity.
See database_stage2.md. Production access controls and financial decisions
remain pending.
<!-- END STAGE 2 BUNDLE -->

<!-- BEGIN STAGE 34A -->
## Stages 3 and 4A - Financial baseline

Baseline accepted locally: 77 tests passed including live PostgreSQL tests.

Read-only explicit-reference assessment; no financial closure.
Full lifecycle persistence, fallback matching and reversals remain open.
<!-- END STAGE 34A -->

<!-- BEGIN STAGE 34B1 -->
## Stage 3/4B.1 - Advanced evidence pilot

Pilot accepted locally: 108 combined tests passed; persistence remains outstanding.

Read-only matching and reversal pilot; no lifecycle writes.
Persistent unmatched intake, closure and audit remain open.
<!-- END STAGE 34B1 -->

<!-- BEGIN STAGE 34B2 -->
## Stage 3/4B.2 - Persistent assessment records

Persistent assessment increment accepted locally: 124 combined tests passed.

Additive assessment migration; no financial posting or closure.
Persistent advanced intake and evidence-backed lifecycle still outstanding.
<!-- END STAGE 34B2 -->

<!-- BEGIN STAGE 34C -->
## Stage 3/4C - Persistent synthetic journal

Synthetic journal increment accepted locally: 137 combined tests passed.

Isolated lifecycle pilot and operational review history.
Full-scale advanced intake and evidence authorisation remain restricted.
<!-- END STAGE 34C -->

<!-- BEGIN STAGE 56 -->
## Stage 5/6 - Read-only monitoring increment

Read-only monitoring increment accepted locally: 161 combined tests passed.

Synthetic corporate-action alerts and run-scoped queue ranking.
Authoritative corporate actions, complete clocks and lifecycle intake remain open.
<!-- END STAGE 56 -->

<!-- BEGIN STAGE 7 -->
## Stage 7 - Local operations API increment

Local API increment accepted: 177 combined tests passed, with one dependency warning.

Authenticated local endpoints over verified assessment runs.
Actual n8n execution and full analyst authorisation remain open.
<!-- END STAGE 7 -->

<!-- BEGIN STAGE 8A -->
## Stage 8A - External n8n runtime pilot

Local read-only n8n pilot accepted: 186 combined tests and real runtime checks passed.

Three read-only manual workflows; real HTTP execution.
Schedules, event intake, AI, review and automatic recovery remain open.
<!-- END STAGE 8A -->

<!-- BEGIN STAGE 8B.1 -->
## Stage 8B.1 - Transactional intake pilot

Local transactional intake pilot accepted: 198 combined tests and real retry passed.

Isolated synthetic securities case, persistent journal, bounded retry.
Manual trigger; general webhook, durable attempts, scheduling and AI remain open.
<!-- END STAGE 8B.1 -->

<!-- BEGIN STAGE 8B.2 -->
## Stage 8B.2 - Synthetic review automation

Local review pilot accepted: 216 combined tests and real review replay passed.

Two review commands, actual n8n replay and content-addressed receipts.
General webhook, scheduling, durable attempts and AI remain open.
<!-- END STAGE 8B.2 -->

<!-- BEGIN STAGE 9A -->
## Stage 9A - Investigation evidence

Local investigation baseline accepted: 248 combined tests and 8025 evidence packets.

Deterministic advice and constrained model output contract.
Actual LLM, WF05, durable attempts, scheduling and locked evaluation remain open.
<!-- END STAGE 9A -->

<!-- BEGIN STAGE 9B -->
## Stage 9B - Local model pilot

Local model inference pilot accepted locally: 263 combined tests passed.

Actual local model inference on development cases with deterministic validation.
WF05, independent model evaluation, durable attempts, scheduling and locked evaluation remain open.
<!-- END STAGE 9B -->

## Stage 9C through 12B — Research and live console

Paired local model experiment: model not promoted; deterministic default.
Scoped financial and advisory challenge harness passed. Simulation pilot and
interactive dashboard passed their local controls. Stage 12B browser review
readback independently verified two persistent actions and unchanged financial
evidence. These were separately executed research and application pilots.

## Stage 12C — Historical replay bridge

Candidate integrates the six archived research scripts and a maintained replay
launcher; local acceptance is required. No financial engine changes.

## Current next action

Validate the consolidated historical launcher; complete release-scope and
critical-control assessment before reserved evaluation and public deployment.
