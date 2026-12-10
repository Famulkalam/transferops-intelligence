"""Manage the local PostgreSQL service and the Stage 2 operational import."""

import argparse
import json
import os
import secrets
import subprocess
from pathlib import Path

from sqlalchemy import text

from transferops.database.repository import load, verify
from transferops.database.settings import make_engine, read_settings

ROOT = Path(__file__).resolve().parents[1]


def prepare_env() -> None:
    path = ROOT / ".env.stage2"
    if not path.exists():
        subprocess.run(
            ["git", "check-ignore", "-q", "--no-index", ".env.stage2"],
            cwd=ROOT,
            check=True,
        )
        descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(descriptor, "w", encoding="utf-8") as file:
            file.write(f"TRANSFEROPS_STAGE2_PASSWORD={secrets.token_hex(24)}\n")
            file.write("TRANSFEROPS_STAGE2_PORT=55432\n")
    path.chmod(0o600)
    read_settings(ROOT)


def compose(*args: str) -> None:
    settings = read_settings(ROOT)
    subprocess.run(
        ["docker", "compose", "--env-file", ".env.stage2", *args],
        cwd=ROOT,
        env={**os.environ, **settings},
        check=True,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("up", "migrate", "load", "verify", "status", "stop"))
    args = parser.parse_args()
    if args.action == "up":
        prepare_env()
        subprocess.run(["docker", "info", "--format", "{{.ServerVersion}}"], check=True)
        compose("up", "-d", "--wait", "--wait-timeout", "120", "postgres")
        compose("ps")
        return
    if args.action == "stop":
        compose("stop", "postgres")
        return
    if args.action == "migrate":
        subprocess.run(
            ["uv", "run", "--locked", "alembic", "upgrade", "head"],
            cwd=ROOT,
            check=True,
        )
        return
    engine = make_engine(ROOT)
    try:
        if args.action == "status":
            with engine.connect() as conn:
                version = conn.execute(text("SHOW server_version")).scalar_one()
                print(f"PostgreSQL server version: {version}")
            compose("ps")
        else:
            result = load(engine, ROOT) if args.action == "load" else verify(engine, ROOT)
            print(json.dumps(result, indent=2, sort_keys=True))
            if args.action == "verify":
                output = ROOT / "data/generated/stage2"
                output.mkdir(parents=True, exist_ok=True)
                (output / "verification_summary.json").write_text(
                    json.dumps(result, indent=2, sort_keys=True) + "\n",
                    encoding="utf-8",
                )
                print("ALL STAGE 2 DATABASE ROUND-TRIP CONTROLS PASSED")
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
