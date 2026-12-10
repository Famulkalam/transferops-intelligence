"""Independently verify the TransferOps engineering foundation."""

import json
import platform
import sqlite3
import ssl
import subprocess
import sys
import tomllib
from decimal import Decimal
from importlib.metadata import version
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DISTRIBUTION = "transferops-intelligence"


def require(condition: bool, message: str) -> None:
    """Fail explicitly when a foundation control is violated."""
    if not condition:
        raise RuntimeError(f"[FAIL] {message}")

    print(f"[PASS] {message}")


def verify_environment() -> None:
    """Validate the interpreter and isolated project environment."""
    expected_version = (ROOT / ".python-version").read_text().strip()

    require(
        platform.python_version() == expected_version,
        "Pinned Python version",
    )
    require(
        sys.prefix != sys.base_prefix,
        "Isolated virtual environment",
    )
    require(
        Path(sys.prefix).resolve() == (ROOT / ".venv").resolve(),
        "Correct project virtual environment",
    )
    require(
        sys.version_info[:2] == (3, 12),
        "Supported Python series",
    )

    print(f"       Python: {platform.python_version()}")
    print(f"       Platform: {platform.system()}")
    print(f"       Architecture: {platform.machine()}")
    print(f"       Interpreter: {sys.executable}")


def verify_configuration() -> None:
    """Validate packaging and dependency configuration."""
    with (ROOT / "pyproject.toml").open("rb") as file:
        config = tomllib.load(file)

    project = config["project"]
    build_backend = config["tool"]["uv"]["build-backend"]

    require(
        project["name"] == DISTRIBUTION,
        "Distribution name",
    )
    require(
        build_backend["module-name"] == "transferops",
        "Python package mapping",
    )
    require(
        project["scripts"]["transferops-intelligence"] == "transferops.cli:main",
        "Console entry point",
    )
    require(
        version(DISTRIBUTION) == project["version"],
        "Installed package version matches project metadata",
    )

    with (ROOT / "uv.toml").open("rb") as file:
        uv_config = tomllib.load(file)

    require(
        uv_config["python-preference"] == "only-managed",
        "Managed Python selection policy",
    )

    require(
        (ROOT / "uv.lock").is_file(),
        "Dependency lockfile exists",
    )


def verify_financial_arithmetic() -> None:
    """Verify basic exact monetary arithmetic."""
    require(
        Decimal("0.1") + Decimal("0.2") == Decimal("0.3"),
        "Exact decimal addition",
    )
    require(
        Decimal("12500.00") - Decimal("12450.00") == Decimal("50.00"),
        "Exact cash discrepancy",
    )
    require(
        sum(
            [Decimal("100.25"), Decimal("200.50"), Decimal("300.75")],
            Decimal("0.00"),
        )
        == Decimal("601.50"),
        "Exact monetary aggregation",
    )


def verify_standard_library() -> None:
    """Verify database, TLS and serialisation functionality."""
    with sqlite3.connect(":memory:") as connection:
        connection.execute("CREATE TABLE checks (id INTEGER PRIMARY KEY, value INTEGER)")
        connection.execute(
            "INSERT INTO checks VALUES (?, ?)",
            (1, 12500),
        )

        result = connection.execute(
            "SELECT value FROM checks WHERE id = ?",
            (1,),
        ).fetchone()

        require(
            result == (12500,),
            "SQLite database operation",
        )

    context = ssl.create_default_context()

    require(
        context.check_hostname and context.verify_mode == ssl.CERT_REQUIRED,
        "Default TLS verification",
    )

    payload = {"transfer_id": "TR-000001", "quantity": 100}

    require(
        json.loads(json.dumps(payload)) == payload,
        "JSON serialisation",
    )


def verify_repository() -> None:
    """Check repository identity and important security exclusions."""
    git_root = subprocess.run(
        ["git", "rev-parse", "--show-toplevel"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()

    require(
        Path(git_root).resolve() == ROOT,
        "Correct Git repository root",
    )

    protected_paths = [
        ".env",
        ".env.local",
        ".venv/bin/python",
        "data/generated/example.csv",
        "data/private/example.csv",
        "credentials/example.json",
        "secrets/example.pem",
        "logs/example.log",
        ".streamlit/secrets.toml",
    ]

    for path in protected_paths:
        result = subprocess.run(
            ["git", "check-ignore", "-q", "--no-index", path],
            cwd=ROOT,
            check=False,
        )

        require(
            result.returncode == 0,
            f"Git exclusion: {path}",
        )

    example = subprocess.run(
        ["git", "check-ignore", "-q", "--no-index", ".env.example"],
        cwd=ROOT,
        check=False,
    )

    require(
        example.returncode == 1,
        "Environment example remains eligible for version control",
    )


def verify_project_files() -> None:
    """Check the presence of required foundation files."""
    required_files = [
        "README.md",
        "pyproject.toml",
        "uv.toml",
        "uv.lock",
        ".python-version",
        ".gitignore",
        ".env.example",
        ".pre-commit-config.yaml",
        "Makefile",
        ".vscode/settings.json",
        ".github/workflows/ci.yml",
        "src/transferops/__init__.py",
        "src/transferops/cli.py",
        "src/transferops/py.typed",
        "tests/unit/test_foundation.py",
        "tests/unit/test_decimal_properties.py",
        "tests/unit/test_cli_execution.py",
        "docs/development_log.md",
    ]

    for path in required_files:
        require(
            (ROOT / path).is_file(),
            f"Required file: {path}",
        )


def main() -> None:
    """Execute all engineering foundation controls."""
    print("=" * 65)
    print("TRANSFEROPS INTELLIGENCE - FOUNDATION VERIFICATION")
    print("=" * 65)

    verify_environment()
    verify_configuration()
    verify_financial_arithmetic()
    verify_standard_library()
    verify_repository()
    verify_project_files()

    print("=" * 65)
    print("ALL FOUNDATION CONTROLS PASSED")
    print("=" * 65)


if __name__ == "__main__":
    main()
