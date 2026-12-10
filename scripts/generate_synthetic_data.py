"""Generate or reverify the complete synthetic transfer evidence dataset."""

import argparse
import hashlib
import json
import os
import secrets
import tempfile
from pathlib import Path

from transferops.data_generation.generator import SPLITS, generate_split
from transferops.data_generation.validation import read, require, verify

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify-only", action="store_true")
    args = parser.parse_args()
    config = json.loads((ROOT / "configs/synthetic_data.json").read_text())
    require(config["version"] == 1 and config["request_year"] == 2026, "Unsupported version")
    require(
        config["instrument_count"] == 500 and config["counterparty_count"] == 10,
        "Reference configuration mismatch",
    )
    require(set(config["splits"]) == set(SPLITS), "Split mismatch")
    output = ROOT / "data/generated/stage1"
    output.mkdir(parents=True, exist_ok=True)
    seed_path = output / "locked_seed.txt"
    if not seed_path.exists():
        require(
            not args.verify_only and not (output / "locked").exists(),
            "Locked seed missing; preserve existing evidence",
        )
        descriptor = os.open(seed_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(descriptor, "w") as file:
            file.write(str(secrets.randbits(128)) + "\n")
    locked_seed = int(seed_path.read_text())
    summaries = {}
    accounts_seen: set[str] = set()
    instructions_seen: set[str] = set()
    clients_seen: set[str] = set()
    for split in SPLITS:
        spec = config["splits"][split]
        seed = locked_seed if split == "locked" else int(spec["seed"])
        dest = output / split
        if not args.verify_only:
            with tempfile.TemporaryDirectory(dir=output, prefix="build-") as temp:
                candidate = Path(temp) / split
                generate_split(candidate, split, seed, int(spec["transfers"]), int(spec["pairs"]))
                if dest.exists():
                    require(
                        (candidate / "manifest.json").read_bytes()
                        == (dest / "manifest.json").read_bytes(),
                        f"Existing {split} differs; refusing to overwrite",
                    )
                else:
                    # Validate before making the generated dataset visible.
                    verify(candidate, ROOT / "configs/transfer_eligibility.csv")
                    candidate.rename(dest)
        summary = verify(dest, ROOT / "configs/transfer_eligibility.csv")
        manifest = json.loads((dest / "manifest.json").read_text())
        require(
            manifest["seed_commitment"] == hashlib.sha256(str(seed).encode()).hexdigest(),
            "Seed commitment mismatch",
        )
        require(manifest["split"] == split, "Split identity mismatch")
        require(
            summary["counts"]["transfers"] == spec["transfers"]
            and summary["counts"]["accounts"] == 2 * spec["pairs"]
            and summary["counts"]["clients"] == spec["pairs"],
            "Population count mismatch",
        )
        for name, key, seen in (
            ("accounts", "account_id", accounts_seen),
            ("clients", "client_id", clients_seen),
            ("instructions", "instruction_id", instructions_seen),
        ):
            ids = {row[key] for row in read(dest / "operational" / f"{name}.csv")}
            require(not seen.intersection(ids), f"Cross-split identity leakage: {name}")
            seen.update(ids)
        summaries[split] = summary
        print(f"[PASS] {split}: {summary['counts']}")
        print(f"[PASS] {split} construction families: {summary['scenarios']}")
        manifest_hash = hashlib.sha256((dest / "manifest.json").read_bytes()).hexdigest()
        print(f"[PASS] {split} manifest SHA256: {manifest_hash}")
    require(
        sum(item["counts"]["transfers"] for item in summaries.values()) == 10000,
        "Expected 10000 transfer cases",
    )
    require(
        len(accounts_seen) == 8000 and len(clients_seen) == 4000,
        "Expected 8000 accounts / 4000 owners",
    )
    require(
        all(len(item["scenarios"]) == 10 for item in summaries.values()),
        "Missing supported construction family",
    )
    report = output / "verification_summary.json"
    report.write_text(json.dumps(summaries, indent=2, sort_keys=True) + "\n")
    print(f"[PASS] Disjoint populations; {len(instructions_seen)} instructions")
    print(f"[PASS] Per-instrument and per-currency control totals written to {report}")
    print("ALL STAGE 1 SYNTHETIC DATA CONTROLS PASSED")


if __name__ == "__main__":
    main()
