"""Generate case-isolated synthetic brokerage records and separate injection labels."""

import csv
import hashlib
import json
import random
from datetime import UTC, datetime, timedelta
from pathlib import Path

Row = dict[str, str]
SPLITS = ("development", "validation", "locked")
SCHEMAS: dict[str, tuple[str, ...]] = {
    "clients": ("client_id", "synthetic"),
    "counterparties": ("counterparty_id", "name"),
    "accounts": ("account_id", "client_id", "provider_id", "account_type"),
    "instruments": ("instrument_id", "asset_type", "trading_currency", "synthetic"),
    "transfers": (
        "transfer_id",
        "source_account_id",
        "destination_account_id",
        "direction",
        "method",
        "extent",
        "requested_at",
        "observation_at",
        "counterparty_id",
        "authorisation_recorded",
        "provider_capability_confirmed",
    ),
    "instructions": (
        "instruction_id",
        "transfer_id",
        "asset_type",
        "instrument_id",
        "currency",
        "expected_value",
        "settlement_due_at",
    ),
    "source_positions": (
        "snapshot_id",
        "transfer_id",
        "account_id",
        "instrument_id",
        "currency",
        "total_value",
        "available_value",
        "snapshot_at",
    ),
    "settlement_events": (
        "delivery_id",
        "source_system",
        "source_event_id",
        "instruction_ref",
        "account_id",
        "direction",
        "instrument_id",
        "currency",
        "value",
        "effective_at",
        "ingested_at",
    ),
    "custody_movements": (
        "delivery_id",
        "source_system",
        "source_event_id",
        "instruction_ref",
        "account_id",
        "direction",
        "instrument_id",
        "currency",
        "value",
        "effective_at",
        "ingested_at",
    ),
    "cash_movements": (
        "delivery_id",
        "source_system",
        "source_event_id",
        "instruction_ref",
        "account_id",
        "direction",
        "instrument_id",
        "currency",
        "value",
        "effective_at",
        "ingested_at",
    ),
    "labels": (
        "instruction_id",
        "scenario_id",
        "injection",
        "expected_external",
        "expected_internal",
        "expected_residual_external",
        "expected_residual_internal",
        "expected_residual_cross",
        "expected_outcome",
        "closure_allowed_if_other_guards_pass",
    ),
}


def timestamp(value: datetime) -> str:
    return value.isoformat()


def amount(value: int, cash: bool) -> str:
    """Convert integer pennies or whole units to canonical text."""
    if not cash:
        return str(value)
    sign = "-" if value < 0 else ""
    absolute = abs(value)
    return f"{sign}{absolute // 100}.{absolute % 100:02d}"


def write_rows(path: Path, fields: tuple[str, ...], rows: list[Row]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def generate_split(root: Path, split: str, seed: int, transfers: int, pairs: int) -> dict[str, int]:
    """Generate independent transfer cases, not a longitudinal custody ledger."""
    if split not in SPLITS or not 0 < pairs <= transfers:
        raise ValueError("Invalid split or population")
    rng = random.Random(seed)
    prefix = {"development": "D", "validation": "V", "locked": "L"}[split]
    tables: dict[str, list[Row]] = {name: [] for name in SCHEMAS}
    for j in range(1, 11):
        tables["counterparties"].append(
            {"counterparty_id": f"CP-{j:02d}", "name": f"Fictional Provider {j:02d}"}
        )
    for j in range(1, 501):
        tables["instruments"].append(
            {
                "instrument_id": f"SYN-{j:04d}",
                "asset_type": "ETF" if j % 3 == 0 else "EQUITY",
                "trading_currency": ("GBP", "USD", "EUR")[(j // 3) % 3],
                "synthetic": "true",
            }
        )
    # Each pair is one synthetic owner with local and external accounts.
    types = (
        [("INVEST", "INVEST")] * 5
        + [("STOCKS_ISA", "STOCKS_ISA")] * 3
        + [("CASH_ISA", "CASH_ISA"), ("STOCKS_ISA", "CASH_ISA")]
    )
    for j in range(pairs):
        owner = f"{prefix}-C-{j + 1:05d}"
        local, remote = types[j % len(types)]
        tables["clients"].append({"client_id": owner, "synthetic": "true"})
        for side, provider, kind in (
            ("A", "LOCAL", local),
            ("B", f"CP-{(j // 10 + j % 10) % 10 + 1:02d}", remote),
        ):
            tables["accounts"].append(
                {
                    "account_id": f"{prefix}-{side}-{j + 1:05d}",
                    "client_id": owner,
                    "provider_id": provider,
                    "account_type": kind,
                }
            )
    instruction_count = 0
    delivery_count = 0
    for i in range(transfers):
        pair = i % pairs
        local_kind, remote_kind = types[pair % len(types)]
        inbound = rng.choice((True, False))
        direction = "INBOUND" if inbound else "OUTBOUND"
        local_id, remote_id = f"{prefix}-A-{pair + 1:05d}", f"{prefix}-B-{pair + 1:05d}"
        source, destination = (remote_id, local_id) if inbound else (local_id, remote_id)
        counterparty = f"CP-{(pair // 10 + pair % 10) % 10 + 1:02d}"
        if local_kind == "INVEST":
            method, extent = "IN_SPECIE", rng.choice(("FULL", "PARTIAL"))
        elif local_kind == remote_kind == "STOCKS_ISA":
            method = rng.choice(("IN_SPECIE", "MIXED", "MIXED", "CASH"))
            extent = "FULL" if not inbound and method != "CASH" else "PARTIAL"
        else:
            method, extent = "CASH", "PARTIAL"
        request = datetime(2026, 1, 1, 10, tzinfo=UTC) + timedelta(days=rng.randrange(365))
        due = request + timedelta(days=10)
        observation = request + timedelta(days=rng.choice((7, 14)))
        transfer_id = f"{prefix}-TR-{i + 1:06d}"
        tables["transfers"].append(
            {
                "transfer_id": transfer_id,
                "source_account_id": source,
                "destination_account_id": destination,
                "direction": direction,
                "method": method,
                "extent": extent,
                "requested_at": timestamp(request),
                "observation_at": timestamp(observation),
                "counterparty_id": counterparty,
                "authorisation_recorded": "true",
                "provider_capability_confirmed": "true",
            }
        )
        assets = rng.sample(tables["instruments"], 4) if method != "CASH" else []
        legs = [
            (asset["asset_type"], asset["instrument_id"], "", rng.randint(20, 500))
            for asset in assets
        ]
        if method in {"CASH", "MIXED"}:
            legs.append(("CASH", "", "GBP", rng.randint(10000, 2000000)))
        for kind, instrument, currency, expected in legs:
            cash = kind == "CASH"
            instruction_count += 1
            instruction = f"{prefix}-I-{instruction_count:07d}"
            tables["instructions"].append(
                {
                    "instruction_id": instruction,
                    "transfer_id": transfer_id,
                    "asset_type": kind,
                    "instrument_id": instrument,
                    "currency": currency,
                    "expected_value": amount(expected, cash),
                    "settlement_due_at": timestamp(due),
                }
            )
            available = expected if extent == "FULL" else expected * 2
            tables["source_positions"].append(
                {
                    "snapshot_id": f"{prefix}-P-{instruction_count:07d}",
                    "transfer_id": transfer_id,
                    "account_id": source,
                    "instrument_id": instrument,
                    "currency": currency,
                    "total_value": amount(available, cash),
                    "available_value": amount(available, cash),
                    "snapshot_at": timestamp(request - timedelta(days=1)),
                }
            )
            # Start from the agreed movement plan, then independently modify either evidence stream.
            # Labels describe the injected construction; they are not engine decisions.
            choice = rng.randrange(100)
            external = internal = expected
            scenario, injection, outcome = "SCN-049", "NONE", "MATCHED"
            if choice < 3:
                internal -= max(1, expected // 10)
                scenario, injection, outcome = (
                    "SCN-043",
                    "INTERNAL_SHORT",
                    "QUANTITY_OR_AMOUNT_MISMATCH",
                )
            elif choice < 6:
                external -= max(1, expected // 10)
                scenario, injection, outcome = (
                    "SCN-044",
                    "EXTERNAL_SHORT",
                    "QUANTITY_OR_AMOUNT_MISMATCH",
                )
            elif choice < 8:
                external = internal = expected + max(1, expected // 10)
                scenario, injection, outcome = "SCN-045", "OVER_DELIVERY", "OVER_DELIVERY"
            elif choice < 10:
                internal = 0
                scenario, injection, outcome = (
                    "SCN-046",
                    "INTERNAL_ABSENT",
                    "MISSING_INTERNAL_POSTING",
                )
            elif choice < 12:
                external = 0
                scenario, injection, outcome = (
                    "SCN-047",
                    "EXTERNAL_ABSENT",
                    "MISSING_EXTERNAL_EVIDENCE",
                )
            elif choice < 18:
                external = internal = expected * 3 // 5
                scenario = "SCN-040" if observation < due else "SCN-041"
                injection = "PARTIAL"
                outcome = "PARTIALLY_SETTLED" if observation < due else "OVERDUE_PARTIAL"
            elif choice < 20 and observation < due:
                external = internal = 0
                scenario, injection, outcome = "SCN-042", "AWAITING", "AWAITING_SETTLEMENT"
            elif choice < 23:
                scenario, injection, outcome = "SCN-056", "IDENTICAL_REPLAY", "MATCHED"
            # Independently timed and partitioned evidence streams; same underlying movement plan.
            for stream, total in (
                ("settlement_events", external),
                ("cash_movements" if cash else "custody_movements", internal),
            ):
                if total == 0:
                    continue
                first = total // (2 if stream == "settlement_events" else 3)
                parts = (first, total - first) if first else (total,)
                for k, part in enumerate(parts):
                    delivery_count += 1
                    source_system = (
                        counterparty if stream == "settlement_events" else stream.upper()
                    )
                    effect = request + timedelta(days=2 + k)
                    row = {
                        "delivery_id": f"{prefix}-E-{delivery_count:08d}",
                        "source_system": source_system,
                        "source_event_id": f"{prefix}-{stream}-{instruction_count:07d}-{k}",
                        "instruction_ref": instruction,
                        "account_id": local_id,
                        "direction": direction,
                        "instrument_id": instrument,
                        "currency": currency,
                        "value": amount(
                            -part if stream != "settlement_events" and not inbound else part, cash
                        ),
                        "effective_at": timestamp(effect),
                        "ingested_at": timestamp(
                            effect + timedelta(hours=1 if stream == "settlement_events" else 2)
                        ),
                    }
                    tables[stream].append(row)
                    if injection == "IDENTICAL_REPLAY" and k == 0 and stream == "settlement_events":
                        delivery_count += 1
                        tables[stream].append(
                            {**row, "delivery_id": f"{prefix}-E-{delivery_count:08d}"}
                        )
            tables["labels"].append(
                {
                    "instruction_id": instruction,
                    "scenario_id": scenario,
                    "injection": injection,
                    "expected_external": amount(external, cash),
                    "expected_internal": amount(internal, cash),
                    "expected_residual_external": amount(expected - external, cash),
                    "expected_residual_internal": amount(expected - internal, cash),
                    "expected_residual_cross": amount(external - internal, cash),
                    "expected_outcome": outcome,
                    "closure_allowed_if_other_guards_pass": str(outcome == "MATCHED").lower(),
                }
            )
    for name, rows in tables.items():
        directory = "evaluation" if name == "labels" else "operational"
        write_rows(root / directory / f"{name}.csv", SCHEMAS[name], rows)
    hashes = {
        str(path.relative_to(root)): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in sorted(root.rglob("*.csv"))
    }
    counts = {name: len(rows) for name, rows in tables.items()}
    manifest = {
        "schema_version": 1,
        "split": split,
        "seed_commitment": hashlib.sha256(str(seed).encode()).hexdigest(),
        "counts": counts,
        "sha256": hashes,
    }
    (root / "manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return counts
