# TransferOps Intelligence - Logical Data Dictionary

Version: 1.0

Status: Proposed logical data model.

## 1. General conventions

Each entity has a stable internal primary identifier.

External references are stored separately from internal IDs.

Relationships use explicit foreign keys where appropriate.

Operational timestamps use timezone-aware UTC values.

Business dates preserve their intended local calendar meaning.

Financial amounts are exact numeric values.

Missing values are not silently interpreted as zero.

Source payloads, schema versions and provenance must
remain traceable.

## 2. Entity register

| Entity | Primary identifier | Grain | Principal relationships |
|---|---|---|---|
| clients | client_id | One synthetic beneficial owner | Accounts |
| counterparties | counterparty_id | One fictional external provider | Accounts and transfers |
| accounts | account_id | One provider-specific account | Client and provider |
| instruments | instrument_id | One stable financial instrument | Identifiers and positions |
| instrument_identifiers | identifier_id | One identifier validity period | Instrument |
| position_snapshots | position_snapshot_id | One account-instrument position at a timestamp | Account and instrument |
| cash_snapshots | cash_snapshot_id | One account-currency balance at a timestamp | Account |
| transfers | transfer_id | One portfolio transfer request | Source account and destination account |
| transfer_instructions | instruction_id | One expected financial movement | Transfer |
| transfer_events | transfer_event_id | One lifecycle or status event | Transfer |
| ingestion_events | ingestion_event_id | One source event identity | Source system |
| settlement_events | settlement_event_id | One external movement confirmation | Instruction and ingestion event |
| custody_movements | custody_movement_id | One internal securities movement | Instruction and instrument |
| cash_movements | cash_movement_id | One internal cash movement | Instruction and currency |
| transfer_documents | document_id | One document or evidence version | Transfer |
| corporate_actions | corporate_action_id | One versioned issuer event | Instrument |
| exceptions | exception_id | One identified operational issue | Transfer or instruction |
| reconciliation_runs | reconciliation_run_id | One logical reconciliation execution | Reporting cutoff |
| reconciliation_results | reconciliation_result_id | One instruction assessment within a run | Run and instruction |
| workflow_runs | workflow_run_id | One logical workflow execution | Workflow definition |
| workflow_attempts | workflow_attempt_id | One workflow execution attempt | Workflow run |
| communications | communication_id | One synthetic message or draft | Transfer and counterparty |
| ai_assessments | assessment_id | One non-authoritative AI assessment | Exception and source evidence |
| review_decisions | review_id | One recorded human decision | Exception or assessment |
| audit_events | audit_event_id | One material action or decision | Related entity and actor |
| outbox_events | outbox_event_id | One durable downstream work item | Originating business operation |

## 3. Account attributes

Required concepts:

- Internal account identifier.
- Provider identifier.
- Account type.
- Known beneficial owner or explicit unresolved ownership.
- Account status.
- Currency permissions.
- Transfer capability and supporting evidence.

Account types:

- INVEST
- STOCKS_ISA
- CASH_ISA

External ownership must not be inferred from numerical
or name similarity.

## 4. Transfer attributes

Required concepts:

- Transfer identifier.
- Source account.
- Destination account.
- Direction.
- Transfer method.
- Transfer extent.
- Policy version.
- Request and receipt timestamps.
- Validation and approval evidence.
- Customer notification timestamp where applicable.
- Operational lifecycle state.
- Customer-facing status.
- Documentation status.
- Financial closure status.
- Administrative closure status.
- Optimistic concurrency version.

Deadline calculations reference the applicable policy,
clock start and calendar version.

## 5. Instruction attributes

Required concepts:

- Instruction identifier.
- Parent transfer identifier.
- Asset type.
- Instrument identifier for securities.
- Currency for cash.
- Expected positive quantity or amount.
- Agreed settlement due date or explicit unknown state.
- Instruction version.
- Authorisation and source evidence.

Cash instructions must not contain a securities quantity.

Securities instructions must not contain a cash settlement
amount as a substitute for the expected quantity.

## 6. Financial movement attributes

Required concepts:

- Movement identifier.
- Source event identity.
- Source reference.
- Matched instruction where established.
- Account.
- Direction.
- Instrument or currency.
- Signed financial movement.
- Effective and ingestion timestamps.
- Event type.
- Original movement reference for reversals.
- Provenance and payload fingerprint.

Unmatched financial evidence may exist without an
established instruction association.

Do not discard it solely because matching failed.

## 7. Reconciliation attributes

Each result records:

- Reconciliation run.
- Instruction.
- Expected value.
- External confirmed value.
- Internal booked value.
- Three residual values.
- Asset measurement unit.
- Matching tier.
- Evidence references.
- Outcome.
- Applicable rule version.
- Reporting and ingestion cutoffs.
- Evaluation timestamp.
- Financial clearance decision.

Historical results are retained when evidence changes.

## 8. Exception attributes

Each exception records:

- Category.
- Severity.
- Operational priority.
- Affected transfer or instruction.
- Source evidence.
- Detection timestamp.
- Current status.
- Assigned analyst where applicable.
- Resolution evidence.
- Reopening history.
- Relevant business rule identifiers.

Exception identity must prevent duplicate cases arising
from replay of the same logical detection.

## 9. Corporate action attributes

Required concepts:

- Stable corporate action identity.
- Instrument.
- Event type.
- Event version.
- Announcement date where known.
- Ex-date where applicable.
- Record date where applicable.
- Effective date where applicable.
- Payment date where applicable.
- Verified event terms or explicit unknown terms.
- Evidence provenance.

Unknown event terms must not generate automatic
financial adjustments.

## 10. AI and human review attributes

AI assessments preserve:

- Input evidence references.
- Prompt and schema versions.
- Provider and model identifiers.
- Output classification.
- Evidence citations.
- Missing information.
- Proposed action.
- Validation outcome.
- Abstention status.
- Latency and token usage where available.

Human decisions preserve:

- Reviewer identity.
- Decision.
- Reason.
- Evidence.
- Applicable authority.
- Decision timestamp.
- Previous and resulting status where applicable.

AI suggestions and verified facts remain distinct.

## 11. Ground-truth isolation

Evaluation labels and injected failure specifications
must be maintained separately from operational records.

The production-style reconciliation engine must not
read ground-truth labels.

Simulation and evaluation may compare engine results
against those labels after decisions are generated.

## 12. Physical design boundary

This document establishes entity semantics and relationships.

Precise database types, nullability, constraints,
indexes, uniqueness rules and migrations will be
specified and tested during Stage 2.
