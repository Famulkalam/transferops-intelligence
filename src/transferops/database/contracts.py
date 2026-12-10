"""Strict Stage 1 operational CSV contracts, independent of evaluation labels."""

import csv
import hashlib
import json
import re
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

type Value = str | bool | Decimal | datetime | None
type Row = dict[str, Value]
type Tables = dict[str, list[Row]]
SPLITS = {"development": "ops_development", "validation": "ops_validation"}
EVIDENCE = ("settlement_events", "custody_movements", "cash_movements")
FIELDS = {
    "clients": "client_id synthetic",
    "counterparties": "counterparty_id name",
    "accounts": "account_id client_id provider_id account_type",
    "instruments": "instrument_id asset_type trading_currency synthetic",
    "transfers": (
        "transfer_id source_account_id destination_account_id direction method extent "
        "requested_at observation_at counterparty_id authorisation_recorded "
        "provider_capability_confirmed"
    ),
    "instructions": (
        "instruction_id transfer_id asset_type instrument_id currency expected_value "
        "settlement_due_at"
    ),
    "source_positions": (
        "snapshot_id transfer_id account_id instrument_id currency total_value available_value "
        "snapshot_at"
    ),
}
for stream in EVIDENCE:
    FIELDS[stream] = (
        "delivery_id source_system source_event_id instruction_ref account_id direction "
        "instrument_id currency value effective_at ingested_at"
    )
BOOLEANS = {"synthetic", "authorisation_recorded", "provider_capability_confirmed"}
MONEY = {"expected_value", "total_value", "available_value", "value"}


def require(condition: bool, reason: str) -> None:
    if not condition:
        raise ValueError(reason)


def exact_amount(raw: str, cash: bool) -> Decimal:
    """Reject noncanonical, oversized and excess-precision values before persistence."""
    pattern = r"-?(?:0|[1-9][0-9]*)\.[0-9]{2}" if cash else r"-?(?:0|[1-9][0-9]*)"
    require(len(raw) <= 16 and re.fullmatch(pattern, raw) is not None, "Invalid amount format")
    number = Decimal(raw)
    require(abs(number) < Decimal("1000000000000"), "Amount out of supported range")
    require(not (number == 0 and raw.startswith("-")), "Negative zero is not canonical")
    return number


def exact_time(raw: str) -> datetime:
    value = datetime.fromisoformat(raw)
    require(value.utcoffset() is not None, "Timezone required")
    return value.astimezone(UTC)


def parse_row(raw: dict[str, str]) -> Row:
    row: Row = {}
    for key, value in raw.items():
        require(value == value.strip(), f"Unexpected whitespace: {key}")
        if key in BOOLEANS:
            require(value in {"true", "false"}, f"Invalid boolean: {key}")
            row[key] = value == "true"
        elif key in MONEY:
            row[key] = exact_amount(value, bool(raw.get("currency")))
        elif key.endswith("_at"):
            row[key] = exact_time(value)
        elif key in {"instrument_id", "currency"} and not value:
            row[key] = None
        else:
            require(bool(value) and len(value) <= 200, f"Invalid field: {key}")
            row[key] = value
    return row


def read_table(path: Path, name: str) -> list[Row]:
    fields = FIELDS[name].split()
    with path.open(encoding="utf-8", newline="") as file:
        reader = csv.DictReader(file)
        require(reader.fieldnames == fields, f"Unexpected CSV header: {name}")
        rows: list[Row] = []
        for raw in reader:
            require(
                set(raw) == set(fields) and all(isinstance(v, str) for v in raw.values()),
                f"Invalid CSV row: {name}",
            )
            rows.append(parse_row(raw))
    return rows


def fingerprint(row: Row) -> str:
    """Version 1: canonical typed payload, excluding transport delivery identity."""
    excluded = {"delivery_id", "payload_hash"}
    fields = {key: value for key, value in row.items() if key not in excluded}
    encoded = json.dumps(fields, sort_keys=True, default=str, separators=(",", ":"))
    return hashlib.sha256(encoded.encode()).hexdigest()


def index(rows: list[Row], key: str) -> dict[Value, Row]:
    result = {row[key]: row for row in rows}
    require(len(result) == len(rows) and None not in result, f"Duplicate or missing {key}")
    return result


def canonicalise(tables: Tables) -> tuple[list[Row], list[Row]]:
    """Preserve all deliveries, reject conflicting identities, choose first matching delivery."""
    instructions = index(tables["instructions"], "instruction_id")
    transfers = index(tables["transfers"], "transfer_id")
    raw: list[Row] = []
    canonical: dict[tuple[Value, Value, Value], Row] = {}
    delivered: set[Value] = set()
    for stream in EVIDENCE:
        for source in tables[stream]:
            row = {**source, "stream": stream}
            delivery = row["delivery_id"]
            require(delivery not in delivered, "Repeated delivery identifier")
            delivered.add(delivery)
            inst = instructions[row["instruction_ref"]]
            transfer = transfers[inst["transfer_id"]]
            inbound = transfer["direction"] == "INBOUND"
            local = transfer["destination_account_id" if inbound else "source_account_id"]
            require(row["account_id"] == local, "Evidence account mismatch")
            require(row["direction"] == transfer["direction"], "Evidence direction mismatch")
            require(
                row["currency"] == inst["currency"]
                and row["instrument_id"] == inst["instrument_id"],
                "Evidence asset mismatch",
            )
            cash = inst["asset_type"] == "CASH"
            require(stream == EVIDENCE[0] or (stream == EVIDENCE[2]) == cash, "Wrong ledger")
            value = row["value"]
            if not isinstance(value, Decimal):
                raise ValueError("Invalid movement amount")
            if stream == EVIDENCE[0]:
                require(row["source_system"] == transfer["counterparty_id"], "Provider mismatch")
                require(value > 0, "Non-positive confirmation")
            else:
                require(row["source_system"] == stream.upper(), "Internal source mismatch")
                require(value > 0 if inbound else value < 0, "Ledger sign mismatch")
            chronology = [
                transfer["requested_at"],
                row["effective_at"],
                row["ingested_at"],
                transfer["observation_at"],
            ]
            if not all(isinstance(t, datetime) for t in chronology):
                raise ValueError("Invalid event timestamps")
            times = [t for t in chronology if isinstance(t, datetime)]
            require(times == sorted(times), "Evidence outside observation window")
            row["payload_hash"] = fingerprint(row)
            key = (stream, row["source_system"], row["source_event_id"])
            existing = canonical.get(key)
            if existing is not None:
                require(
                    existing["payload_hash"] == row["payload_hash"],
                    "Conflicting event identity",
                )
            else:
                canonical[key] = {
                    "stream": stream,
                    "source_system": row["source_system"],
                    "source_event_id": row["source_event_id"],
                    "first_delivery_id": delivery,
                    "payload_hash": row["payload_hash"],
                }
            raw.append(row)
    return raw, list(canonical.values())


@dataclass(frozen=True)
class Population:
    split: str
    operational_hash: str
    tables: Tables


def read_population(root: Path, split: str) -> Population:
    """Read an allowed operational population only; never open evaluation files."""
    require(split in SPLITS, "Locked or unknown population not allowed in Stage 2")
    base = root / "data/generated/stage1" / split
    manifest = json.loads((base / "manifest.json").read_text(encoding="utf-8"))
    require(manifest["split"] == split and manifest["schema_version"] == 1, "Manifest version")
    operational = base / "operational"
    actual_files = {p.name for p in operational.iterdir()}
    require(actual_files == {f"{n}.csv" for n in FIELDS}, "Unexpected files")
    hashes: dict[str, str] = {}
    tables: Tables = {}
    for name in FIELDS:
        path = operational / f"{name}.csv"
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        require(digest == manifest["sha256"][f"operational/{name}.csv"], f"Hash mismatch: {name}")
        hashes[name] = digest
        tables[name] = read_table(path, name)
        require(len(tables[name]) == manifest["counts"][name], f"Population mismatch: {name}")
    raw, canonical = canonicalise(tables)
    providers: list[Row] = [
        {"provider_id": row["counterparty_id"], "name": row["name"], "is_local": False}
        for row in tables.pop("counterparties")
    ]
    providers.append(
        {"provider_id": "LOCAL", "name": "Fictional local brokerage", "is_local": True},
    )
    tables["providers"] = providers
    for stream in EVIDENCE:
        del tables[stream]
    tables["raw_evidence"] = raw
    tables["canonical_events"] = canonical
    identity = hashlib.sha256(json.dumps(hashes, sort_keys=True).encode()).hexdigest()
    return Population(split, identity, tables)
