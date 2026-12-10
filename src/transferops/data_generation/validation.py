"""Independent dataset integrity checks using exact Decimal arithmetic."""

import csv
import hashlib
import json
from collections import Counter, defaultdict
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

Row = dict[str, str]


def require(condition: bool, reason: str) -> None:
    if not condition:
        raise ValueError(reason)


def read(path: Path) -> list[Row]:
    with path.open(encoding="utf-8", newline="") as file:
        reader = csv.DictReader(file)
        fields = reader.fieldnames or []
        require(bool(fields) and len(fields) == len(set(fields)), f"Invalid header: {path}")
        rows = list(reader)
    for row in rows:
        require(
            set(row) == set(fields) and all(isinstance(v, str) for v in row.values()),
            f"Invalid row: {path}",
        )
    return rows


def index(rows: list[Row], key: str) -> dict[str, Row]:
    result = {row[key]: row for row in rows}
    require(len(result) == len(rows) and all(result), f"Invalid or duplicated {key}")
    return result


def exact(text: str, cash: bool) -> Decimal:
    value = Decimal(text)
    require(
        value.is_finite() and value.as_tuple().exponent == (-2 if cash else 0),
        f"Invalid precision: {text}",
    )
    return value


def verify(root: Path, policies: Path) -> dict[str, Any]:
    """Reconstruct evidence independently of the generator and compare to injection labels."""
    manifest = json.loads((root / "manifest.json").read_text())
    observed_paths = {str(path.relative_to(root)) for path in root.rglob("*.csv")}
    names = {
        "clients",
        "counterparties",
        "accounts",
        "instruments",
        "transfers",
        "instructions",
        "source_positions",
        "settlement_events",
        "custody_movements",
        "cash_movements",
    }
    expected_paths = {f"operational/{name}.csv" for name in names} | {"evaluation/labels.csv"}
    require(observed_paths == expected_paths == set(manifest["sha256"]), "Unexpected dataset files")
    for name, digest in manifest["sha256"].items():
        require(
            hashlib.sha256((root / name).read_bytes()).hexdigest() == digest,
            f"Hash mismatch: {name}",
        )
    data = {name: read(root / "operational" / f"{name}.csv") for name in names}
    data["labels"] = read(root / "evaluation/labels.csv")
    require(
        {name: len(rows) for name, rows in data.items()} == manifest["counts"], "Count mismatch"
    )
    clients = index(data["clients"], "client_id")
    accounts = index(data["accounts"], "account_id")
    providers = index(data["counterparties"], "counterparty_id")
    instruments = index(data["instruments"], "instrument_id")
    transfers = index(data["transfers"], "transfer_id")
    instructions = index(data["instructions"], "instruction_id")
    labels = index(data["labels"], "instruction_id")
    require(set(labels) == set(instructions), "Label coverage mismatch")
    require(len(instruments) == 500 and len(providers) == 10, "Reference population mismatch")
    for account in accounts.values():
        require(
            account["client_id"] in clients
            and (account["provider_id"] == "LOCAL" or account["provider_id"] in providers),
            "Account reference mismatch",
        )
    rules = read(policies)
    for transfer in transfers.values():
        source, dest = (
            accounts[transfer[key]] for key in ("source_account_id", "destination_account_id")
        )
        require(source["client_id"] == dest["client_id"], "Owner mismatch")
        direction = transfer["direction"]
        require(direction in {"INBOUND", "OUTBOUND"}, "Unknown direction")
        local, remote = (dest, source) if direction == "INBOUND" else (source, dest)
        require(
            local["provider_id"] == "LOCAL"
            and remote["provider_id"] == transfer["counterparty_id"],
            "Provider direction mismatch",
        )
        values = (
            source["account_type"],
            dest["account_type"],
            direction,
            transfer["method"],
            transfer["extent"],
        )
        fields = ("source_account", "destination_account", "direction", "transfer_method", "extent")
        matches = [
            rule
            for rule in rules
            if all(
                rule[field] in (value, "ANY") for field, value in zip(fields, values, strict=True)
            )
        ]
        require(
            len(matches) == 1 and matches[0]["decision"] == "ALLOW", "Invalid baseline eligibility"
        )
        require(
            transfer["authorisation_recorded"]
            == transfer["provider_capability_confirmed"]
            == "true",
            "Missing baseline evidence",
        )
    positions = index(data["source_positions"], "snapshot_id")
    by_position = {
        (row["transfer_id"], row["instrument_id"], row["currency"]): row
        for row in positions.values()
    }
    require(len(by_position) == len(positions) == len(instructions), "Invalid position grain")
    by_transfer: dict[str, list[Row]] = defaultdict(list)
    expected_values = {}
    for key, instruction in instructions.items():
        transfer = transfers[instruction["transfer_id"]]
        by_transfer[instruction["transfer_id"]].append(instruction)
        cash = instruction["asset_type"] == "CASH"
        require(
            (cash and instruction["currency"] == "GBP" and not instruction["instrument_id"])
            or (
                not cash
                and not instruction["currency"]
                and instruments[instruction["instrument_id"]]["asset_type"]
                == instruction["asset_type"]
            ),
            "Invalid instruction asset",
        )
        value = exact(instruction["expected_value"], cash)
        require(value > 0, "Non-positive instruction")
        expected_values[key] = value
        pos = by_position[
            (instruction["transfer_id"], instruction["instrument_id"], instruction["currency"])
        ]
        require(
            pos["account_id"] == transfer["source_account_id"]
            and exact(pos["total_value"], cash) >= exact(pos["available_value"], cash) >= value,
            "Position mismatch",
        )
        require(
            datetime.fromisoformat(pos["snapshot_at"])
            < datetime.fromisoformat(transfer["requested_at"]),
            "Snapshot chronology",
        )
        if transfer["extent"] == "FULL":
            require(exact(pos["available_value"], cash) == value, "Incomplete full position")
    require(set(by_transfer) == set(transfers), "Transfer without instructions")
    for key, legs in by_transfer.items():
        cash_count = sum(leg["asset_type"] == "CASH" for leg in legs)
        sec_count = len(legs) - cash_count
        method = transfers[key]["method"]
        require(
            (method == "CASH" and cash_count == 1 and sec_count == 0)
            or (method == "IN_SPECIE" and cash_count == 0 and sec_count == 4)
            or (method == "MIXED" and cash_count == 1 and sec_count == 4),
            "Method/instruction mismatch",
        )
    external: dict[str, Decimal] = defaultdict(Decimal)
    internal: dict[str, Decimal] = defaultdict(Decimal)
    deliveries: set[str] = set()
    replayed: set[str] = set()
    for stream in ("settlement_events", "custody_movements", "cash_movements"):
        seen: dict[tuple[str, str], Row] = {}
        for row in data[stream]:
            delivery = row["delivery_id"]
            require(delivery not in deliveries, "Duplicate delivery ID")
            deliveries.add(delivery)
            event_key = (row["source_system"], row["source_event_id"])
            payload = {k: v for k, v in row.items() if k != "delivery_id"}
            instruction_id = row["instruction_ref"]
            if event_key in seen:
                require(seen[event_key] == payload, "Conflicting replay in supported dataset")
                replayed.add(instruction_id)
                continue
            seen[event_key] = payload
            inst = instructions[instruction_id]
            transfer = transfers[inst["transfer_id"]]
            cash = inst["asset_type"] == "CASH"
            require(
                stream == "settlement_events" or (stream == "cash_movements") == cash,
                "Wrong ledger",
            )
            local_id = (
                transfer["destination_account_id"]
                if transfer["direction"] == "INBOUND"
                else transfer["source_account_id"]
            )
            require(
                row["account_id"] == local_id
                and row["direction"] == transfer["direction"]
                and row["currency"] == inst["currency"]
                and row["instrument_id"] == inst["instrument_id"],
                "Evidence identity mismatch",
            )
            effect = datetime.fromisoformat(row["effective_at"])
            ingest = datetime.fromisoformat(row["ingested_at"])
            cutoff = datetime.fromisoformat(transfer["observation_at"])
            require(
                datetime.fromisoformat(transfer["requested_at"]) <= effect <= ingest <= cutoff,
                "Evidence chronology mismatch",
            )
            value = exact(row["value"], cash)
            if stream == "settlement_events":
                require(
                    row["source_system"] == transfer["counterparty_id"] and value > 0,
                    "Invalid confirmation",
                )
                external[instruction_id] += value
            else:
                normalized = -value if row["direction"] == "OUTBOUND" else value
                require(normalized > 0, "Wrong ledger sign")
                internal[instruction_id] += normalized
    counts: Counter[str] = Counter()
    control_totals: dict[str, list[Decimal]] = defaultdict(lambda: [Decimal(0)] * 3)
    for key, inst in instructions.items():
        e, x, y = expected_values[key], external[key], internal[key]
        cash = inst["asset_type"] == "CASH"
        label = labels[key]
        for field, result in (
            ("expected_external", x),
            ("expected_internal", y),
            ("expected_residual_external", e - x),
            ("expected_residual_internal", e - y),
            ("expected_residual_cross", x - y),
        ):
            require(
                exact(label[field], cash) == result,
                f"Independent amount disagreement: {key} {field}",
            )
        due = datetime.fromisoformat(inst["settlement_due_at"])
        cutoff = datetime.fromisoformat(transfers[inst["transfer_id"]]["observation_at"])
        if x == y == e:
            scenario, outcome = ("SCN-056" if key in replayed else "SCN-049"), "MATCHED"
        elif x > e or y > e:
            scenario, outcome = "SCN-045", "OVER_DELIVERY"
        elif x == y == 0 and cutoff < due:
            scenario, outcome = "SCN-042", "AWAITING_SETTLEMENT"
        elif y == 0 and x == e:
            scenario, outcome = "SCN-046", "MISSING_INTERNAL_POSTING"
        elif x == 0 and y == e:
            scenario, outcome = "SCN-047", "MISSING_EXTERNAL_EVIDENCE"
        elif 0 < x == y < e:
            scenario, outcome = (
                ("SCN-040", "PARTIALLY_SETTLED") if cutoff < due else ("SCN-041", "OVERDUE_PARTIAL")
            )
        elif x == e and 0 < y < e:
            scenario, outcome = "SCN-043", "QUANTITY_OR_AMOUNT_MISMATCH"
        elif y == e and 0 < x < e:
            scenario, outcome = "SCN-044", "QUANTITY_OR_AMOUNT_MISMATCH"
        else:
            raise ValueError(f"Unknown generated construction: {key}")
        require(
            label["scenario_id"] == scenario and label["expected_outcome"] == outcome,
            f"Label disagreement: {key}",
        )
        expected_injection = {
            "SCN-049": "NONE",
            "SCN-056": "IDENTICAL_REPLAY",
            "SCN-045": "OVER_DELIVERY",
            "SCN-042": "AWAITING",
            "SCN-046": "INTERNAL_ABSENT",
            "SCN-047": "EXTERNAL_ABSENT",
            "SCN-040": "PARTIAL",
            "SCN-041": "PARTIAL",
            "SCN-043": "INTERNAL_SHORT",
            "SCN-044": "EXTERNAL_SHORT",
        }[scenario]
        require(label["injection"] == expected_injection, f"Injection label disagreement: {key}")
        require(
            label["closure_allowed_if_other_guards_pass"] == str(outcome == "MATCHED").lower(),
            "Unsafe fixture closure label",
        )
        counts[scenario] += 1
        unit = inst["currency"] if cash else inst["instrument_id"]
        for n, number in enumerate((e, x, y)):
            control_totals[unit][n] += number
    return {
        "counts": manifest["counts"],
        "scenarios": dict(sorted(counts.items())),
        "replayed_instructions": len(replayed),
        "control_totals_by_unit": {
            unit: [str(v) for v in vals] for unit, vals in sorted(control_totals.items())
        },
    }
