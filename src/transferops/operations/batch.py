"""Read-only assessments over the Stage 2 operational schema."""

from collections import defaultdict
from dataclasses import asdict
from datetime import datetime
from decimal import Decimal
from pathlib import Path

from sqlalchemy import Engine, text

from transferops.database.contracts import SPLITS, Row, Tables
from transferops.operations.lifecycle import Route, eligibility
from transferops.operations.reconciliation import Instruction, Movement, assess


def field[T: (str, bool, Decimal, datetime)](row: Row, name: str, kind: type[T]) -> T:
    value = row[name]
    if not isinstance(value, kind):
        raise ValueError(f"Unexpected field type: {name}")
    return value


def optional(row: Row, name: str) -> str | None:
    value = row[name]
    if value is None or isinstance(value, str):
        return value
    raise ValueError(f"Unexpected identity field: {name}")


def group(rows: list[Row], key: str) -> dict[str, list[Row]]:
    result: dict[str, list[Row]] = defaultdict(list)
    for row in rows:
        result[field(row, key, str)].append(row)
    return dict(result)


def unique(rows: list[Row], key: str) -> dict[str, Row]:
    result = {field(row, key, str): row for row in rows}
    if len(result) != len(rows):
        raise ValueError(f"Repeated identity: {key}")
    return result


def read_tables(engine: Engine, split: str) -> Tables:
    if split not in SPLITS:
        raise ValueError("Only development and validation are available")
    schema = SPLITS[split]
    tables: Tables = {}
    with engine.connect() as conn, conn.begin():
        conn.execute(text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY"))
        for name in (
            "accounts",
            "instruments",
            "transfers",
            "instructions",
            "source_positions",
            "canonical_evidence",
        ):
            tables[name] = [
                dict(row) for row in conn.execute(text(f"SELECT * FROM {schema}.{name}")).mappings()
            ]
    return tables


def movement(row: Row) -> Movement:
    return Movement(
        field(row, "delivery_id", str),
        field(row, "stream", str),
        field(row, "source_system", str),
        field(row, "source_event_id", str),
        field(row, "instruction_ref", str),
        field(row, "account_id", str),
        field(row, "direction", str),
        optional(row, "instrument_id"),
        optional(row, "currency"),
        field(row, "value", Decimal),
        field(row, "effective_at", datetime),
        field(row, "ingested_at", datetime),
    )


def assess_tables(
    tables: Tables,
    policy: Path,
) -> tuple[list[dict[str, object]], list[dict[str, object]]]:
    """Return immutable-in-intent report records; never update operational status."""
    accounts = unique(tables["accounts"], "account_id")
    instruments = unique(tables["instruments"], "instrument_id")
    transfers = unique(tables["transfers"], "transfer_id")
    instructions = unique(tables["instructions"], "instruction_id")
    by_transfer = group(tables["instructions"], "transfer_id")
    positions = group(tables["source_positions"], "transfer_id")
    events = group(tables["canonical_evidence"], "instruction_ref")
    if set(events) - set(instructions) or set(by_transfer) - set(transfers):
        raise ValueError("Orphan evidence or instruction")
    results: list[dict[str, object]] = []
    case_results: list[dict[str, object]] = []
    for transfer_id, tr in sorted(transfers.items()):
        source_id = field(tr, "source_account_id", str)
        destination_id = field(tr, "destination_account_id", str)
        source, destination = accounts[source_id], accounts[destination_id]
        direction = field(tr, "direction", str)
        provider = field(tr, "counterparty_id", str)
        local_id = destination_id if direction == "INBOUND" else source_id
        local = destination if direction == "INBOUND" else source
        remote = source if direction == "INBOUND" else destination
        route = Route(
            field(source, "account_type", str),
            field(destination, "account_type", str),
            direction,
            field(tr, "method", str),
            field(tr, "extent", str),
        )
        request = field(tr, "requested_at", datetime)
        observation = field(tr, "observation_at", datetime)
        legs = by_transfer.get(transfer_id, [])
        pos = positions.get(transfer_id, [])
        pos_index = {(optional(r, "instrument_id"), optional(r, "currency")): r for r in pos}
        pos_valid = len(pos_index) == len(pos) == len(legs) and bool(legs)
        asset_valid = bool(legs)
        all_matched = bool(legs)
        cash_count = 0
        asset_keys: set[tuple[str | None, str | None]] = set()
        for row in sorted(legs, key=lambda r: field(r, "instruction_id", str)):
            iid = field(row, "instruction_id", str)
            instrument = optional(row, "instrument_id")
            currency = optional(row, "currency")
            asset_type = field(row, "asset_type", str)
            expected = field(row, "expected_value", Decimal)
            key = instrument, currency
            if key in asset_keys:
                asset_valid = False
            asset_keys.add(key)
            if asset_type == "CASH":
                cash_count += 1
                asset_valid &= instrument is None and currency == "GBP"
            else:
                asset_valid &= (
                    instrument is not None
                    and instrument in instruments
                    and currency is None
                    and asset_type in {"EQUITY", "ETF"}
                    and instruments[instrument]["asset_type"] == asset_type
                )
            snapshot = pos_index.get(key)
            if snapshot is None:
                pos_valid = False
            else:
                available = field(snapshot, "available_value", Decimal)
                total = field(snapshot, "total_value", Decimal)
                pos_valid &= (
                    snapshot["account_id"] == source_id
                    and field(snapshot, "snapshot_at", datetime) <= request
                    and total >= available >= expected
                    and (route.extent != "FULL" or total == expected)
                )
            inst = Instruction(
                iid,
                local_id,
                direction,
                instrument,
                currency,
                provider,
                expected,
                request,
                field(row, "settlement_due_at", datetime),
                observation,
            )
            result = assess(inst, [movement(r) for r in events.get(iid, [])])
            record = asdict(result)
            record.update(
                {
                    "transfer_id": transfer_id,
                    "instrument_id": instrument or "",
                    "currency": currency or "",
                    "financial_match": result.financial_match,
                    "observation_at": observation.isoformat(),
                }
            )
            results.append(record)
            all_matched &= result.financial_match
        asset_valid &= (
            (route.method == "CASH" and cash_count == len(legs) == 1)
            or (route.method == "IN_SPECIE" and cash_count == 0)
            or (route.method == "MIXED" and cash_count == 1 < len(legs))
        )
        owner_valid = (
            source["client_id"] == destination["client_id"]
            and source_id != destination_id
            and local["provider_id"] == "LOCAL"
            and remote["provider_id"] == provider
            and provider != "LOCAL"
        )
        gate = eligibility(
            policy,
            route,
            ownership=owner_valid,
            authorised=field(tr, "authorisation_recorded", bool),
            provider_capability=field(tr, "provider_capability_confirmed", bool),
            positions_valid=pos_valid,
            asset_profile_valid=asset_valid,
            complete_portfolio_evidence=False,
        )
        # Stage 1 has case-specific positions, not complete portfolio snapshots,
        # notification/provider acceptance history or administrative documents.
        case_results.append(
            {
                "transfer_id": transfer_id,
                "policy_id": gate.policy_id,
                "eligibility": gate.decision,
                "eligibility_reasons": gate.reasons,
                "all_instructions_matched": all_matched,
                "instruction_count": len(legs),
                "financial_closure_authorised": False,
                "closure_reason": "LIFECYCLE_AND_CLOSURE_EVIDENCE_NOT_ESTABLISHED",
            }
        )
    if len(results) != len(instructions):
        raise ValueError("Instruction population not conserved")
    return results, case_results
