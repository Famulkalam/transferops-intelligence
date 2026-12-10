"""Independent command-line execution tests."""

import subprocess
import sys
from pathlib import Path

import pytest

from transferops.cli import get_version

pytestmark = pytest.mark.unit


def test_module_execution() -> None:
    """The application must support direct Python module execution."""
    result = subprocess.run(
        [sys.executable, "-m", "transferops.cli"],
        capture_output=True,
        text=True,
        check=True,
        timeout=30,
    )

    assert result.stdout.splitlines() == [
        f"TransferOps Intelligence v{get_version()}",
        "Project foundation - development in progress.",
    ]
    assert result.stderr == ""


def test_installed_console_script() -> None:
    """The installed console entry point must execute successfully."""
    executable_name = (
        "transferops-intelligence.exe" if sys.platform == "win32" else "transferops-intelligence"
    )

    executable = Path(sys.executable).parent / executable_name

    assert executable.is_file()

    result = subprocess.run(
        [str(executable)],
        capture_output=True,
        text=True,
        check=True,
        timeout=30,
    )

    assert result.returncode == 0
    assert f"TransferOps Intelligence v{get_version()}" in result.stdout
    assert result.stderr == ""
