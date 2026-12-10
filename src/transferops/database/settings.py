"""Local-only database configuration, with credentials outside version control."""

import re
from pathlib import Path

from sqlalchemy import URL, Engine, create_engine


def read_settings(root: Path) -> dict[str, str]:
    """Read the dedicated Stage 2 environment file without printing secrets."""
    values: dict[str, str] = {}
    for line in (root / ".env.stage2").read_text(encoding="utf-8").splitlines():
        if not line or line.startswith("#"):
            continue
        key, separator, value = line.partition("=")
        if not separator or key in values:
            raise ValueError("Invalid local database configuration")
        values[key] = value
    if set(values) != {"TRANSFEROPS_STAGE2_PASSWORD", "TRANSFEROPS_STAGE2_PORT"}:
        raise ValueError("Unexpected local database configuration keys")
    if not re.fullmatch(r"[0-9a-f]{48}", values["TRANSFEROPS_STAGE2_PASSWORD"]):
        raise ValueError("Invalid local database password format")
    port = int(values["TRANSFEROPS_STAGE2_PORT"])
    if not 1024 <= port <= 65535:
        raise ValueError("Invalid local database port")
    return values


def database_url(root: Path) -> URL:
    """Use the explicit psycopg 3 dialect and loopback-only host."""
    values = read_settings(root)
    return URL.create(
        "postgresql+psycopg",
        username="transferops",
        password=values["TRANSFEROPS_STAGE2_PASSWORD"],
        host="127.0.0.1",
        port=int(values["TRANSFEROPS_STAGE2_PORT"]),
        database="transferops",
    )


def make_engine(root: Path) -> Engine:
    return create_engine(database_url(root), pool_pre_ping=True, hide_parameters=True)
