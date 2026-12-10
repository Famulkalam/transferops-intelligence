"""Verify exact historical source replay and isolation from the active checkout."""

import json
import subprocess
from pathlib import Path

import pytest

from transferops.release.history import (
    ARCHIVE,
    CHECKPOINT_SUBJECT,
    SCRIPT_NAMES,
    git,
    historical_checkout,
    manifest,
    materialize,
    sha,
    snapshot,
    verify_tree,
)

ROOT = Path(__file__).resolve().parents[2]


def test_materialize_original_sources(tmp_path: Path) -> None:
    archive = ROOT / ARCHIVE
    materialize(archive, tmp_path)
    expected = manifest(archive / "scripts.sha256")
    assert set(expected) == set(SCRIPT_NAMES)
    assert {p.name: sha(p.read_bytes()) for p in tmp_path.iterdir()} == expected


@pytest.mark.parametrize("name", ["../outside", "/absolute", "a/../b", "a//b"])
def test_manifest_rejects_unsafe_paths(tmp_path: Path, name: str) -> None:
    path = tmp_path / "manifest"
    path.write_text("a" * 64 + "  " + name + "\n")
    with pytest.raises(ValueError, match="Invalid historical manifest"):
        manifest(path)


def test_manifest_rejects_duplicate(tmp_path: Path) -> None:
    path = tmp_path / "manifest"
    path.write_text(("a" * 64 + "  file\n") * 2)
    with pytest.raises(ValueError, match="Invalid historical manifest"):
        manifest(path)


def test_source_tampering_detected(tmp_path: Path) -> None:
    git(tmp_path, "init", "-q")
    path = tmp_path / "example"
    path.write_text("original")
    git(tmp_path, "add", "example")
    expected = {"example": sha(path.read_bytes())}
    verify_tree(tmp_path, expected)
    path.write_text("changed")
    with pytest.raises(ValueError, match="Historical source changed"):
        verify_tree(tmp_path, expected)


def test_historical_checkpoint_survives_new_commits(tmp_path: Path) -> None:
    root = tmp_path / "repo"
    root.mkdir()
    git(root, "init", "-q")
    git(root, "config", "user.name", "Synthetic Test")
    git(root, "config", "user.email", "synthetic@example.invalid")
    git(root, "config", "core.hooksPath", str(tmp_path / "no-hooks"))
    (root / ".gitignore").write_text("data/generated/\n.env.stage2\n")
    (root / "source").write_text("prior")
    git(root, "add", ".")
    git(root, "commit", "-qm", "prior")
    (root / "source").write_text("accepted")
    (root / "new").write_text("accepted addition")
    git(root, "add", ".")
    checkpoint = snapshot(root)
    expected = {name: sha((root / name).read_bytes()) for name in (".gitignore", "source", "new")}
    git(root, "commit", "-qm", CHECKPOINT_SUBJECT)
    (root / "source").write_text("future change")
    git(root, "add", "source")
    git(root, "commit", "-qm", "future")
    current = snapshot(root)
    generated = root / "data/generated"
    for stage in (
        "stage34b2",
        "stage56",
        "stage9a",
        "stage9b",
        "stage9c",
        "stage10a",
        "stage11a",
        "stage12a",
        "stage1/locked",
    ):
        (generated / stage).mkdir(parents=True)
    (generated / "stage11a/summary.json").write_text(json.dumps({"checkpoint": checkpoint}))
    (generated / "stage12a/test").write_text("preserved")
    (root / ".env.stage2").write_text("synthetic fixture")
    with historical_checkout(root, expected) as checkout:
        assert snapshot(checkout) == checkpoint
        assert (checkout / "source").read_text() == "accepted"
        assert (checkout / "data/generated/stage12a/test").read_text() == "preserved"
        assert not (checkout / "data/generated/stage1/locked").exists()
        assert (checkout / ".env.stage2").is_symlink()
    assert not checkout.exists()
    assert snapshot(root) == current
    assert (generated / "stage12a/test").read_text() == "preserved"
    assert (root / ".env.stage2").read_text() == "synthetic fixture"


def test_historical_research_self_tests(tmp_path: Path) -> None:
    import sys

    materialize(ROOT / ARCHIVE, tmp_path)
    for name in ("transferops-stage11a-simulation.py", "transferops-stage12b-live.py"):
        subprocess.run([sys.executable, str(tmp_path / name), "--self-test"], check=True)
