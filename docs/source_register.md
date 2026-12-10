# TransferOps Intelligence - Financial Source Register

## Research baseline

Research date: 2026-12-10.

Jurisdiction: United Kingdom.

Broker policy reference: published UK retail brokerage policies.

Provider-specific names and URLs are omitted from this public edition.
The original dated source register is retained unchanged in the private
research checkout. Source identifiers, applications and classifications
are preserved; these observations are not universal brokerage rules.

The project represents an independent fictional brokerage.
Public broker policies inform the simulation but do not
establish its internal operating procedures.

Publication dates, access dates and policy effective dates
are distinct concepts. Where an effective date is unavailable,
the rule is treated as a research-date observation.

Public web pages may change after this research date.

## Primary sources

### SRC-001 - HMRC ISA manager transfer guidance

Authority: HM Revenue and Customs

URL:
https://www.gov.uk/guidance/transfer-an-isa-if-youre-an-isa-manager

Application:
ISA transfer instructions, authorisation, transfer timelines,
transfer history information and provider responsibilities.

Classification: Official regulatory and administrative guidance.

### SRC-002 - Government ISA transfer guidance

Authority: GOV.UK

URL:
https://www.gov.uk/individual-savings-accounts/transferring-your-isa

Application:
Customer-facing ISA transfer expectations and timelines.

Classification: Official consumer guidance.

### SRC-003 - Published broker portfolio transfer policy

Authority: UK retail brokerage (identity retained in research archive)

Location: Original dated reference retained in private research archive.

Application:
Supported assets, account eligibility, fractional quantities,
portfolio transfer timing and cancellation.

Classification: Published broker policy.

### SRC-004 - Published broker inbound ISA transfers

Authority: UK retail brokerage (identity retained in research archive)

Location: Original dated reference retained in private research archive.

Application:
Inbound transfer methods, asset selection, cash inclusion,
full and partial cash transfers.

Classification: Published broker policy.

### SRC-005 - Published broker outbound ISA transfers

Authority: UK retail brokerage (identity retained in research archive)

Location: Original dated reference retained in private research archive.

Application:
Outbound ISA eligibility, full portfolio requirements,
partial cash transfers and incompatible account movements.

Classification: Published broker policy.

### SRC-006 - Published broker transfer statuses

Authority: UK retail brokerage (identity retained in research archive)

Location: Original dated reference retained in private research archive.

Application:
Incoming and outgoing transfer statuses, partial delivery,
provider dependencies, residual cash and documentation.

Classification: Published broker policy.

### SRC-007 - Published broker outbound request processing

Authority: UK retail brokerage (identity retained in research archive)

Location: Original dated reference retained in private research archive.

Application:
Outgoing request approval, cancellation, fractional holdings
and insufficient available cash.

Classification: Published broker policy.

### SRC-008 - Published broker cash transfers

Authority: UK retail brokerage (identity retained in research archive)

Location: Original dated reference retained in private research archive.

Application:
ISA cash transfer process and service expectations.

Classification: Published broker policy.

### SRC-009 - Published broker multi-currency accounts

Authority: UK retail brokerage (identity retained in research archive)

Location: Original dated reference retained in private research archive.

Application:
Account-specific currency capabilities.

Classification: Published broker policy.

### SRC-010 - FCA custody reconciliation

Authority: Financial Conduct Authority

URL:
https://handbook.fca.org.uk/handbook/cass6/cass6s6

Application:
Custody records, reconciliation and discrepancy controls.

Classification: Regulatory framework.

Project use:
Design reference only. Full CASS compliance is outside scope.

### SRC-011 - FCA client money reconciliation

Authority: Financial Conduct Authority

URL:
https://handbook.fca.org.uk/handbook/cass7/cass7s22

Application:
Client money records and reconciliation principles.

Classification: Regulatory framework.

Project use:
Design reference only. Full CASS compliance is outside scope.

### SRC-012 - Financial instrument identification

Authority: Association of National Numbering Agencies

URL:
https://anna-web.org/identifiers/

Application:
International Securities Identification Numbers and
identifier validation.

Classification: Industry standards reference.

### SRC-013 - UK settlement cycle transition

Authority: HM Treasury

URL:
https://www.gov.uk/government/publications/accelerated-settlement-t1

Application:
UK transition from T+2 to T+1 securities trade settlement.

Classification: Government policy and implementation context.

Project use:
Trade settlement background only. Portfolio transfer
deadlines must be modelled separately.

### SRC-014 - Corporate action processing

Authority: Depository Trust and Clearing Corporation

URL:
https://www.dtcc.com/products-and-services/asset-services/corporate-actions-processing/distributions

Application:
Dividend, distribution, split and entitlement concepts.

Classification: Securities infrastructure industry reference.

Project use:
Conceptual reference. US market-specific rules must not
be applied automatically to the UK simulation.

### SRC-015 - UK bank holidays

Authority: GOV.UK

URL:
https://www.gov.uk/bank-holidays

Application:
Versioned England and Wales operational business-day calendar.

Classification: Official calendar source.

Project use:
England and Wales is the selected simulation calendar.
Other market and settlement calendars are outside initial scope.

### SRC-016 - ISA transfer history forms

Authority: HM Revenue and Customs

URL:
https://www.gov.uk/government/publications/tax-on-savings-cash-isa-transfer-history-form

Application:
Transfer history documentation requirements.

Classification: Official administrative guidance.

### SRC-017 - Reserved cash

Authority: UK retail brokerage (identity retained in research archive)

Location: Original dated reference retained in private research archive.

Application:
Distinction between total and transferable available cash.

Classification: Published broker policy.

### SRC-018 - Project charter

Authority: TransferOps Intelligence

Location:
docs/project_charter.md

Application:
Internal simulation policies, financial authority,
data scope and operational governance.

Classification: Internal project design.

### SRC-019 - Measurement framework

Authority: TransferOps Intelligence

Location:
docs/measurement_framework.md

Application:
Operational, financial, workflow and AI evaluation metrics.

Classification: Internal project design.

## Source governance

A public broker policy must not be described as legislation.

A regulatory reference must not be treated as proof
that this prototype satisfies the entire regulatory framework.

Internal thresholds must be identified as assumptions.

Where external sources are ambiguous, use conservative
review behaviour rather than fabricate a permissive rule.

Any material source or interpretation change must identify
the affected business rules, scenario tests and evaluation
results.

This register does not establish regulatory approval.

## Supplementary broker policy reference

Supporting reference for SRC-003, BR-005 and BR-006:

Original dated reference retained in private research archive.

Provider-specific capability remains a separate
operational validation requirement.
