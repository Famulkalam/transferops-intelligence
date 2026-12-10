"""Run a fixed development-only local inference pilot or verify its saved receipt."""

import argparse
import json
from pathlib import Path

import httpx

from transferops.intelligence.evidence import encode
from transferops.intelligence.model_pilot import (
    BASE_URL,
    MODEL,
    MODEL_PREFIX,
    PROMPT_VERSION,
    evaluate_response,
    infer,
    metadata,
    read_sample,
    summarise,
)
from transferops.intelligence.population import preserve

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--check-model", action="store_true")
    parser.add_argument("--verify-only", action="store_true")
    args = parser.parse_args()
    if args.check_model:
        with httpx.Client(base_url=BASE_URL, trust_env=False, timeout=10) as client:
            print(encode(metadata(client)))
        return
    root = args.root.resolve()
    baseline = root / "data/generated/stage9a"
    summary = json.loads((baseline / "summary.json").read_text())
    if summary["locked_evaluated"] is not False or summary["model_calls"] != 0:
        raise ValueError("Unexpected baseline scope")
    packets = read_sample(
        baseline / "development_evidence.jsonl", summary["development"]["report_hash"]
    )
    output = root / "data/generated/stage9b/model_receipt.json"
    if output.exists():
        receipt = json.loads(output.read_text())
        if receipt["prompt_version"] != PROMPT_VERSION or len(receipt["rows"]) != len(packets):
            raise ValueError("Receipt scope mismatch")
        if (
            receipt["model"]["model"] != MODEL
            or not receipt["model"]["digest"].startswith(MODEL_PREFIX)
            or not receipt["model"]["runtime_version"]
        ):
            raise ValueError("Unexpected receipt model identity")
        rows = [
            evaluate_response(packet, row["response"], row["elapsed_ms"])
            for packet, row in zip(packets, receipt["rows"], strict=True)
        ]
        if rows != receipt["rows"] or summarise(rows) != receipt["summary"]:
            raise ValueError("Receipt verification mismatch")
        if receipt["locked_evaluated"] is not False or receipt["split"] != "development":
            raise ValueError("Unexpected evaluation scope")
        print("[PASS] Existing model receipt verified; no additional model calls")
    else:
        if args.verify_only:
            raise ValueError("Missing model receipt")
        with httpx.Client(base_url=BASE_URL, trust_env=False, timeout=180) as client:
            model = metadata(client)
            rows = []
            for index, packet in enumerate(packets, 1):
                rows.append(infer(client, packet))
                print(f"[PASS] Inference response {index}/{len(packets)} recorded", flush=True)
            if metadata(client) != model:
                raise ValueError("Model changed during inference")
        receipt = {
            "prompt_version": PROMPT_VERSION,
            "model": model,
            "split": "development",
            "locked_evaluated": False,
            "rows": rows,
            "summary": summarise(rows),
        }
        preserve(output, json.dumps(receipt, indent=2, sort_keys=True) + "\n", False)
    print(json.dumps(receipt["summary"], indent=2, sort_keys=True))
    print("ALL STAGE 9B LOCAL MODEL RECEIPT CONTROLS PASSED")


if __name__ == "__main__":
    main()
