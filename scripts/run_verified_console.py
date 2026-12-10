"""Verify or serve the accepted local console from a preserved historical checkout."""

import argparse
from pathlib import Path

from transferops.release.history import run_console

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--serve", action="store_true")
    parser.add_argument("--allow-reviews", action="store_true")
    parser.add_argument("--port", type=int, default=8766)
    args = parser.parse_args()
    if not 1024 <= args.port <= 65535:
        parser.error("Invalid local port")
    if args.allow_reviews and not args.serve:
        parser.error("Review writes require explicit serve mode")
    run_console(ROOT, serve=args.serve, allow_reviews=args.allow_reviews, port=args.port)


if __name__ == "__main__":
    main()
