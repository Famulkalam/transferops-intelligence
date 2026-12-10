# TransferOps Intelligence - Business Rules Register

## 1. Governance

Version: 1.0

Research baseline: 2026-12-10.

All rules are proposed implementation requirements for
a synthetic UK brokerage environment.

Rule classifications:

- GUIDANCE: Official government or regulatory guidance.
- BROKER: Publicly documented broker policy.
- STANDARD: Financial industry standard or reference.
- INTERNAL: Explicit simulation or engineering policy.

A sourced principle and its implementation may differ
in scope. The implementation is not automatically
a regulatory requirement.

Unsupported or uncertain cases require review.

## 2. Transfer eligibility

### BR-001 - Account ownership

Classification: BROKER
Sources: SRC-003

Implementation:
Securities transfers must relate to the same beneficial
owner. Unknown ownership requires review; a confirmed
ownership mismatch prevents acceptance.

### BR-002 - Invest portfolio transfers

Classification: BROKER
Sources: SRC-003

Implementation:
The UK Invest profile supports eligible in-specie equity
and ETF transfers.

Ordinary cash portfolio transfers are not supported
under this simulation profile.

### BR-003 - Stocks and Shares ISA transfers

Classification: BROKER
Sources: SRC-003, SRC-004, SRC-005

Implementation:
Support eligible equities, ETFs and cash.

Permit mixed transfer instructions where the account
and provider combination allows them.

### BR-004 - Cash ISA asset restriction

Classification: BROKER
Sources: SRC-003, SRC-008

Implementation:
Cash ISA transfers contain cash instructions only.

Reject securities instructions involving a Cash ISA.

### BR-005 - Outbound ISA securities transfers

Classification: BROKER
Sources: SRC-003, SRC-005

Implementation:
Outbound transfers containing securities from a Stocks
and Shares ISA require full-portfolio extent.

A full-portfolio declaration alone is insufficient.
Validate against the authoritative portfolio snapshot.

### BR-006 - Partial ISA cash transfers

Classification: BROKER
Sources: SRC-004, SRC-005

Implementation:
Permit eligible partial cash transfers.
Validate requested cash against available funds and
applicable account and provider restrictions.
The initial matrix establishes eligibility in principle.
Unconfirmed counterparty capability requires review.

### BR-007 - ISA-to-ISA account movements

Classification: GUIDANCE
Sources: SRC-001, SRC-002

Implementation:
Permit supported external movements between Cash ISA
and Stocks and Shares ISA using cash.

Do not apply the Cash ISA-to-Cash ISA timetable to
cross-type ISA transfers.

Unsupported provider or product conditions require review.

### BR-008 - Invest and ISA incompatibility

Classification: BROKER
Sources: SRC-005

Implementation:
Do not process external portfolio transfers between
Invest and ISA accounts under the initial profile.

Internal cash movements and new ISA subscriptions
are outside scope.

### BR-009 - Instrument eligibility

Classification: BROKER
Sources: SRC-003

Implementation:
An instrument must exist in the instrument master and
be eligible for the receiving account and transfer route.

An unknown identifier does not establish eligibility.

### BR-010 - Fractional securities

Classification: BROKER
Sources: SRC-003, SRC-007

Implementation:
Only whole units may transfer in specie in the supported
equity and ETF product scope.

Model fractional ISA holdings as a separately evidenced
cash-proceeds leg where applicable.

For outgoing Invest transfers, fractional holdings remain
outside the transferred quantity.

Do not simulate an executed sale or invent proceeds
without an associated synthetic transaction record.

## 3. Cash and position integrity

### BR-011 - Currency compatibility

Classification: INTERNAL
Sources: SRC-009, SRC-018

Implementation:
Support GBP, USD and EUR in the general financial schema.

The initial ISA cash settlement profile permits GBP only.

The Invest portfolio transfer profile does not permit
ordinary cash transfer instructions.

Instrument trading currency and settlement cash currency
are separate attributes.

### BR-012 - Exact monetary arithmetic

Classification: INTERNAL
Sources: SRC-018

Implementation:
Use Decimal and exact database numeric representations.

Reject unsupported precision instead of silently rounding.

The initial GBP, USD and EUR cash profiles use two
decimal places.

Floating-point financial values are prohibited at the
authoritative calculation boundary.

### BR-013 - Positive transfer instructions

Classification: INTERNAL
Sources: SRC-018

Implementation:
Expected transfer instructions contain strictly positive
cash amounts or securities quantities.

Direction is recorded separately.

Reversals require an explicit event type and a reference
to the original movement.

### BR-014 - Available cash and holdings

Classification: INTERNAL
Sources: SRC-017, SRC-018

Implementation:
Validate outbound instructions against available cash
and transferable holdings.

Reserved cash or securities unavailable for transfer
must not be treated as freely transferable.

An unavailable or stale holdings snapshot requires review.

### BR-015 - Instrument identifiers

Classification: STANDARD
Sources: SRC-012

Implementation:
Support ISIN syntax and checksum validation for
ISIN-labelled identifiers.

A valid checksum does not establish that an instrument
exists or is eligible.

Use separate stable internal instrument identifiers.

Ticker symbols alone are not authoritative matching keys.

Synthetic instrument records must be explicitly labelled.

## 4. Transfer lifecycle

### BR-016 - Authorisation evidence

Classification: GUIDANCE
Sources: SRC-001, SRC-003, SRC-007

Implementation:
Maintain evidence of valid transfer instructions and
applicable approval or authorisation.

Do not require the same physical form or approval
mechanism for every transfer route.

Missing or contradictory authorisation prevents
automatic progression into settlement.

### BR-017 - Outbound approval

Classification: BROKER
Sources: SRC-007

Implementation:
Model an outbound approval policy with an optional
24-hour auto-approval mechanism measured from the
recorded customer notification timestamp.
Missing notification evidence prevents automatic approval.

The simulation must require valid underlying transfer
authorisation and must prevent auto-approval when the
request is disputed, cancelled or blocked by controls.

Record whether approval was explicit or automatic.

The 24-hour mechanism is a broker policy reference,
not a universal regulatory requirement.

### BR-018 - Cancellation

Classification: BROKER
Sources: SRC-003, SRC-007, SRC-008

Implementation:
Cancellation eligibility depends on transfer route
and lifecycle stage.

For securities transfers, inbound cancellation is
permitted during request review or transfer arrangements.
Outbound cancellation is permitted during the approval stage.
After the applicable cancellation window closes, route
requests to human investigation.
Cash-only routes use their separately configured policy.
Unknown cancellation eligibility requires review.

Never erase already recorded settlement movements.

### BR-019 - Lifecycle transition controls

Classification: INTERNAL
Sources: SRC-018

Implementation:
All lifecycle changes must follow a documented
transition matrix.

Rejected or cancelled requests cannot silently
progress to successful financial closure.

Corrections and reopenings require recorded evidence
and an explicit authorised event.

### BR-020 - Independent operational statuses

Classification: INTERNAL
Sources: SRC-006, SRC-018

Implementation:
Maintain separate customer-facing status, operational
lifecycle status, securities status, cash reconciliation
status and documentation status.

An externally completed transfer may retain unresolved
internal cash or documentation follow-up.

## 5. Financial reconciliation

### BR-021 - Three-way reconciliation

Classification: INTERNAL
Sources: SRC-010, SRC-011, SRC-018

Implementation:
Compare expected transfer instructions, external
settlement confirmations and internal financial ledger
movements.

All three must agree at the relevant aggregation level
before automatic financial clearance.

This is a transfer-level control, not a complete
statutory CASS reconciliation.

### BR-022 - Exact financial comparison

Classification: INTERNAL
Sources: SRC-018

Implementation:
Reconcile cash by currency and securities by instrument.

Compare both quantity or amount and relevant identity
attributes.

Default financial tolerance is zero in the supported
precision.

Never net unrelated currencies, accounts or securities.

### BR-023 - Partial settlement

Classification: BROKER
Sources: SRC-006

Implementation:
Permit multiple settlement legs for an instruction.

Correct partial delivery before its agreed due date
is an expected intermediate condition.

Contradictory amounts, overdue remaining balances
and unsupported movements require investigation.

### BR-024 - Ambiguous matching

Classification: INTERNAL
Sources: SRC-018

Implementation:
A unique eligible candidate is necessary for automatic
matching.

Conflicting identifiers or multiple plausible candidates
require manual investigation.

Numerical equality alone does not establish identity.

### BR-025 - Duplicate event prevention

Classification: INTERNAL
Sources: SRC-018

Implementation:
Repeated delivery of an identical event must not
create duplicate financial effects.

Use source-aware event identity and payload fingerprints.

A repeated identity with conflicting content is a
data integrity exception, not an ordinary duplicate.

### BR-026 - Reversals and corrections

Classification: INTERNAL
Sources: SRC-018

Implementation:
Preserve the original financial event.

Record reversal or correction through a new event
linked to the original.

Prevent unsupported, excessive or repeated reversals.

Recalculate the affected reconciliation outcome.

### BR-027 - Temporal consistency

Classification: INTERNAL
Sources: SRC-018

Implementation:
Distinguish event time, effective time, ingestion time
and reporting cutoff.

Late events must be recorded without silently
rewriting historical reporting outcomes.

Do not use evidence unavailable at the evaluation cutoff.

### BR-028 - Financial closure

Classification: INTERNAL
Sources: SRC-006, SRC-018

Implementation:
Internal financial closure requires all mandatory
financial reconciliation controls to pass.

Unresolved critical discrepancies prevent closure.

An analyst approval cannot manufacture missing
financial evidence or override financial invariants.

## 6. Transfer deadlines and documentation

### BR-029 - Invest service target

Classification: BROKER
Sources: SRC-003

Implementation:
Use a 21-calendar-day customer service target for
the supported UK Invest transfer profile.

The simulation uses validated request receipt as
its defined monitoring clock start.

This is not represented as a statutory deadline.

### BR-030 - Other ISA transfer target

Classification: GUIDANCE
Sources: SRC-001, SRC-002, SRC-003

Implementation:
Use a 30-calendar-day monitoring target for supported
ISA routes other than Cash ISA-to-Cash ISA.

Account terms and exceptional circumstances may affect
the applicable timeline.

Record the simulated clock-start convention explicitly.

### BR-031 - Cash ISA-to-Cash ISA timetable

Classification: GUIDANCE
Sources: SRC-001, SRC-002, SRC-008

Implementation:
Use a 15-business-day timetable for this transfer route.

Start from receipt of the transfer instruction by
the receiving ISA manager, or a valid later date
specified by the investor.

Track sending, forwarding and application milestones.

A qualifying investor-authorised revised instruction
may initiate a fresh timetable.
Preserve the original instruction and deadline history.
Record the revised instruction, reason and new clock.
Operational delays alone must not reset the deadline.

### BR-032 - Business-day calendar

Classification: INTERNAL
Sources: SRC-015, SRC-018

Implementation:
Use a versioned England and Wales operational calendar.

Exclude weekends and configured bank holidays.

Count the first eligible day after the clock-start date
as day one for the initial simulation convention.

Store the calendar version with calculated deadlines.

Unsupported calendar coverage requires explicit failure
or manual review.

### BR-033 - ISA transfer history

Classification: GUIDANCE
Sources: SRC-001, SRC-016

Implementation:
Track transfer history information independently
from securities and cash settlement.

For the applicable non-cash timetable, monitor the
30-calendar-day period following the transfer date.

For Cash ISA-to-Cash ISA transfers, apply the relevant
funds and information timetable.

Do not treat documentation timing as universally
identical across all account routes.

### BR-034 - Residual cash monitoring

Classification: INTERNAL
Sources: SRC-006, SRC-018

Implementation:
Represent the published seven-calendar-day customer
status convention for applicable incoming residual-cash
cases as an optional profile setting.

The customer-facing status may become completed
while internal residual-cash monitoring remains open.

A known outstanding expected amount must not be
discarded or treated as reconciled.

Late cash receipts must be applied once and remain
traceable to the original transfer.

## 7. Corporate actions

### BR-035 - Corporate action monitoring

Classification: INTERNAL
Sources: SRC-014, SRC-018

Implementation:
Monitor open transfer instructions against relevant
corporate action events.

Support dividend, split, reverse split, merger,
spin-off, delisting and instrument identifier change.

Track relevant event dates and event versions.

An overlap generates a review alert; it does not
automatically establish entitlement.

### BR-036 - Corporate action financial authority

Classification: INTERNAL
Sources: SRC-014, SRC-018

Implementation:
Do not automatically modify expected securities
quantities or cash entitlements merely because an
event exists.

Require verified event terms, applicable position
evidence and approved adjustment records.

Handle unknown terms and fractional entitlements
through review.

## 8. Operational escalation and automation

### BR-037 - Explainable prioritisation

Classification: INTERNAL
Sources: SRC-018, SRC-019

Implementation:
Prioritise exceptions using transparent factors,
including severity, ageing, provider delays and
approaching corporate action dates.

A priority score is not a calibrated probability
of transfer failure.

Severity and operational priority are separate concepts.

### BR-038 - Idempotent workflow execution

Classification: INTERNAL
Sources: SRC-018

Implementation:
Assign stable logical execution identifiers.

Distinguish workflow runs from retry attempts.

Retries must not duplicate financial postings,
exception records or simulated communications.

Failed execution must not imply successful processing.

## 9. AI governance

### BR-039 - Evidence-constrained AI assistance

Classification: INTERNAL
Sources: SRC-018

Implementation:
LLM outputs may propose classifications, evidence
references and investigation actions.

Validate structured outputs against approved schemas
and authoritative source records.

Unsupported claims, invalid classifications and
insufficient evidence require rejection or review.

Treat counterparty message content as untrusted data.

### BR-040 - Human oversight and auditability

Classification: INTERNAL
Sources: SRC-018, SRC-019

Implementation:
Require appropriate human review of consequential
operational actions and AI-assisted communications.

The LLM must have no independent financial authority.

Record material decisions, source evidence, rule
identifiers, execution identifiers and decision timestamps.

Do not describe ordinary audit records as immutable
without implemented and verified protection.

## 10. Settlement-cycle context

Source: SRC-013.

Securities trade settlement cycles and portfolio
transfer completion deadlines are separate concepts.

The project does not assume that all transfer
instructions settle on trade date plus two days.

The 2026 simulation stores agreed settlement dates
independently.

A future T+1 profile may be added through a documented
configuration version.

## 11. Initial policy status

These rules are the proposed financial development baseline.

Scenario tests, architecture and numerical acceptance
criteria will be established in subsequent Stage 0 work.

No rule is represented as already implemented or
independently validated in production.
