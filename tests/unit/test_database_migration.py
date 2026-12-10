"""Offline migration generation and isolated database settings checks."""

import subprocess
import sys
from pathlib import Path

import pytest

from transferops.database.settings import database_url, read_settings

ROOT = Path(__file__).resolve().parents[2]
pytestmark = pytest.mark.unit


def test_offline_migration() -> None:
    result = subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head", "--sql"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
        timeout=30,
    )
    sql = result.stdout
    for schema in ("ops_development", "ops_validation"):
        assert f"CREATE SCHEMA {schema}" in sql
        assert f"CREATE TABLE {schema}.canonical_events" in sql
        assert f"CREATE VIEW {schema}.canonical_evidence" in sql
    assert "ops_locked" not in sql
    assert "CREATE TABLE" in sql and "NUMERIC NOT NULL" in sql
    assert "0001_stage2" in sql


def test_local_url_and_invalid_port(tmp_path: Path) -> None:
    env = tmp_path / ".env.stage2"
    password = "0" * 48
    env.write_text(
        f"TRANSFEROPS_STAGE2_PASSWORD={password}\nTRANSFEROPS_STAGE2_PORT=55432\n",
    )
    url = database_url(tmp_path)
    assert url.host == "127.0.0.1" and url.port == 55432
    assert url.drivername == "postgresql+psycopg"
    assert password not in str(url)
    env.write_text(f"TRANSFEROPS_STAGE2_PASSWORD={password}\nTRANSFEROPS_STAGE2_PORT=99999\n")
    with pytest.raises(ValueError, match="Invalid local database port"):
        read_settings(tmp_path)
