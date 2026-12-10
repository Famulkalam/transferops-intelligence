# TransferOps Intelligence - Financial Domain Model

## 1. Core operational entities

### Client

A synthetic beneficial owner associated with one
or more simulated financial accounts.

### Account

A synthetic investment or savings account.

Account types:

- INVEST
- STOCKS_ISA
- CASH_ISA

### Counterparty

A fictional external provider participating in
a portfolio transfer.

### Instrument

A financial security represented by a stable
internal identifier and relevant reference attributes.

An instrument can have multiple identifiers over time.

### Holding

An account-specific financial position observed
at an explicit reporting timestamp.

Available quantity and total quantity are distinct.

### Transfer request

A portfolio-level request to move eligible assets
between providers.

Contains ownership, direction, account types,
transfer method, extent and relevant timestamps.

### Transfer instruction

An individual expected securities or cash movement
associated with a transfer request.

A transfer can contain multiple instructions.

### Settlement confirmation

An external counterparty record reporting a
financial movement or settlement event.

A confirmation does not independently prove that
the internal ledger contains the correct posting.

### Custody ledger movement

An independently represented internal securities
movement.

### Cash ledger movement

An independently represented internal cash movement.

### Corporate action

An issuer-related event potentially affecting
securities, cash entitlements or instrument identity.

### Transfer documentation

A required or supporting document record with
type, status, source and relevant timestamps.

### Exception

A detected discrepancy, operational risk or
actionable unresolved condition.

An expected intermediate state is not automatically
an exception.

### Reconciliation result

A recorded comparison of expected instructions,
external confirmations and internal ledger movements.

### Workflow execution

A logical automated process execution that may
contain multiple attempts.

### AI assessment

A non-authoritative proposed interpretation of
operational evidence.

### Review decision

An explicit simulated analyst decision, with
supporting evidence and an audit reference.

### Audit event

A traceable record of a material system event,
state transition or decision.

## 2. Transfer direction

INBOUND:
Assets move into the simulated brokerage.

OUTBOUND:
Assets move out of the simulated brokerage.

Direction is independent of the financial amount.

## 3. Transfer methods

IN_SPECIE:
Eligible securities move without a simulated
sale and repurchase.

CASH:
The transfer consists of monetary instructions.

MIXED:
Both securities and cash instructions are involved.

## 4. Transfer extent

FULL:
All eligible holdings and applicable balances
required by the account-specific transfer policy.

PARTIAL:
A selected subset of eligible assets or cash.

The meaning of full extent depends on the
applicable policy and portfolio snapshot.

## 5. Initial asset types

EQUITY
ETF
CASH

Additional products require a documented
scope extension.

## 6. Financial measurement units

Cash is measured using currency-specific monetary units.

Securities are measured using instrument-specific quantities.

Cash and securities must never be compared or aggregated
without an explicit and valid transformation.

Market value is distinct from settlement amount.

The project does not use market value as a substitute
for reconciling actual asset quantities.

## 7. Financial direction convention

Expected instructions use positive values.

The associated direction determines whether the
movement is inbound or outbound.

Ledger postings use an explicitly defined sign convention.

Reconciliation compares values only after applying
the documented direction transformation.

Reversal events must reference the original movement.

## 8. Temporal attributes

requested_at:
Time the client or provider initiated the request.

received_at:
Time an instruction was received.

validated_at:
Time the relevant validation completed.

approved_at:
Time applicable approval was recorded.

effective_at:
Time a financial or operational event took effect.

ingested_at:
Time the event entered the application.

settlement_due_at:
Agreed or configured instruction settlement deadline.

reporting_cutoff:
Latest evidence timestamp eligible for a report.

customer_completed_at:
Time the external-facing completion state was reached.

financially_closed_at:
Time all required internal financial controls passed.

documentation_completed_at:
Time mandatory documentation controls were satisfied.

These timestamps must not be treated as interchangeable.

## 9. Three-way reconciliation model

Expected instruction:
What should move.

External settlement evidence:
What the counterparty reports as moved.

Internal ledger evidence:
What the internal records show as received or delivered.

For each eligible instruction, calculate:

External residual = expected - externally confirmed.

Internal residual = expected - internally booked.

Cross-record residual = externally confirmed - internally booked.

Use consistent sign conventions, identifiers, currencies
and reporting cutoffs.

A zero residual alone is insufficient if identity,
authorisation or data integrity controls fail.

## 10. Closure dimensions

Customer-facing completion:
Status communicated to the simulated client.

Securities reconciliation:
Whether all required securities movements reconcile.

Cash reconciliation:
Whether expected and actual cash movements reconcile.

Documentation completion:
Whether applicable documentation requirements are met.

Financial control closure:
Whether mandatory internal financial controls pass.

Administrative closure:
Whether the complete case can be closed under
the applicable operational policy.

These dimensions may reach completion at different times.

## 11. Corporate action context

Relevant dates may include:

- Announcement date.
- Ex-date.
- Record date.
- Effective date.
- Payment date.

Not every corporate action contains every date.

Event dates alone do not establish client entitlement.

Open transfer exposure must be assessed using relevant
instrument, position and settlement evidence.

## 12. Financial control limitations

This domain model is a simulated operational abstraction.

It does not represent a complete legal custody model,
client money accounting system, tax reporting system
or live securities settlement infrastructure.

The database schema and data contracts will be
developed from this model during subsequent stages.
