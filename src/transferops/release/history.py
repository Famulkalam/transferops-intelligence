"""Recreate a historical checkout without changing the operator's Git index."""

import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

ARCHIVE = Path("research/historical")
CHECKPOINT_SUBJECT = "feat: preserve verified local model pilot"
SCRIPT_NAMES = (
    "transferops-stage9c-experiment.py",
    "transferops-stage10a-evaluation.py",
    "transferops-stage11a-simulation.py",
    "transferops-stage12a-dashboard.py",
    "transferops-stage12b-live.py",
    "transferops-stage12b-acceptance.py",
)
# The two public synthetic report hashes receive narrowly scoped scanner comments
# in the readable archival copy. Undo only these documented annotations on replay.
PUBLIC_HASH_COMMENT = b"  # pragma: allowlist secret"


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def git(root: Path, *args: str) -> bytes:
    env = dict(os.environ)
    for key in (
        "GIT_DIR",
        "GIT_WORK_TREE",
        "GIT_INDEX_FILE",
        "GIT_PREFIX",
        "GIT_COMMON_DIR",
        "GIT_OBJECT_DIRECTORY",
        "GIT_ALTERNATE_OBJECT_DIRECTORIES",
    ):
        env.pop(key, None)
    return subprocess.check_output(["git", *args], cwd=root, env=env)


def require(ok: bool, message: str) -> None:
    if not ok:
        raise ValueError(message)


def manifest(path: Path) -> dict[str, str]:
    result: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        digest, sep, name = line.partition("  ")
        p = Path(name)
        require(
            bool(sep)
            and bool(re.fullmatch(r"[0-9a-f]{64}", digest))
            and bool(name)
            and not p.is_absolute()
            and ".." not in p.parts
            and p.as_posix() == name
            and name not in result,
            "Invalid historical manifest entry",
        )
        result[name] = digest
    require(bool(result), "Empty historical manifest")
    return result


def original_script(name: str, raw: bytes) -> bytes:
    require(name in SCRIPT_NAMES, "Unknown historical script")
    if name == "transferops-stage11a-simulation.py":
        require(raw.count(PUBLIC_HASH_COMMENT) == 2, "Public hash annotations changed")
        raw = raw.replace(PUBLIC_HASH_COMMENT, b"")
    return raw


def materialize(archive: Path, destination: Path) -> None:
    expected = manifest(archive / "scripts.sha256")
    require(set(expected) == set(SCRIPT_NAMES), "Historical script inventory changed")
    for name in SCRIPT_NAMES:
        raw = original_script(name, (archive / (name + ".txt")).read_bytes())
        require(sha(raw) == expected[name], f"Historical script changed: {name}")
        compile(raw, name, "exec")
        (destination / name).write_bytes(raw)


def snapshot(root: Path) -> dict[str, str]:
    status = git(root, "status", "--porcelain").decode()
    require(not git(root, "diff", "--name-only"), "Unstaged historical changes")
    require(not any(line.startswith("??") for line in status.splitlines()), "Untracked files")
    return {
        "head": git(root, "rev-parse", "HEAD").decode().strip(),
        "index_diff_sha256": sha(git(root, "diff", "--cached", "--binary")),
        "status": status,
    }


def verify_tree(root: Path, expected: dict[str, str]) -> None:
    actual = set(git(root, "ls-files", "-z").decode().rstrip("\0").split("\0"))
    require(actual == set(expected), "Historical source inventory differs")
    for name, digest in expected.items():
        path = root / name
        require(not path.is_symlink() and path.is_file(), f"Invalid source path: {name}")
        require(sha(path.read_bytes()) == digest, f"Historical source changed: {name}")


def find_baseline(root: Path, head: str) -> str:
    commits = (
        git(root, "log", "--all", "--format=%H", "--grep=^" + CHECKPOINT_SUBJECT + "$")
        .decode()
        .splitlines()
    )
    require(len(commits) == 1, "Expected one preserved model-pilot commit in Git history")
    baseline = commits[0]
    require(git(root, "rev-parse", baseline + "^").decode().strip() == head, "Wrong parent")
    return baseline


@contextmanager
def historical_checkout(root: Path, expected: dict[str, str]) -> Iterator[Path]:
    """Recreate the exact original index in a disposable detached worktree."""
    report = json.loads((root / "data/generated/stage11a/summary.json").read_bytes())
    checkpoint = report["checkpoint"]
    head = checkpoint["head"]
    require(isinstance(head, str) and bool(re.fullmatch(r"[0-9a-f]{40}", head)), "Invalid head")
    baseline = find_baseline(root, head)
    with tempfile.TemporaryDirectory(prefix="transferops-history-") as tmp:
        checkout = Path(tmp) / "checkout"
        git(root, "worktree", "add", "--detach", str(checkout), head)
        try:
            git(checkout, "read-tree", "--reset", "-u", baseline)
            verify_tree(checkout, expected)
            require(snapshot(checkout) == checkpoint, "Historical staged checkpoint differs")
            # Only link the named accepted operational report directories, never locked data.
            generated = checkout / "data/generated"
            generated.mkdir(parents=True, exist_ok=True)
            for stage in (
                "stage34b2",
                "stage56",
                "stage9a",
                "stage9b",
                "stage9c",
                "stage10a",
                "stage11a",
                "stage12a",
            ):
                source = root / "data/generated" / stage
                require(source.is_dir(), f"Missing local accepted reports: {stage}")
                (generated / stage).symlink_to(source.resolve(), target_is_directory=True)
            config = root / ".env.stage2"
            require(config.is_file(), "Missing existing local database configuration")
            (checkout / ".env.stage2").symlink_to(config.resolve())
            require(snapshot(checkout) == checkpoint, "Historical local links not ignored")
            yield checkout
        finally:
            # Remove only the disposable worktree we created; no database or user files.
            git(root, "worktree", "remove", "--force", str(checkout))


def run_console(root: Path, *, serve: bool, allow_reviews: bool, port: int) -> None:
    archive = root / ARCHIVE
    expected = manifest(archive / "source.sha256")
    with tempfile.TemporaryDirectory(prefix="transferops-scripts-") as tmp:
        scripts = Path(tmp)
        materialize(archive, scripts)
        with historical_checkout(root, expected) as checkout:
            args = [
                sys.executable,
                str(scripts / "transferops-stage12b-live.py"),
                "--root",
                str(checkout),
                "--dashboard-script",
                str(scripts / "transferops-stage12a-dashboard.py"),
                "--simulation-script",
                str(scripts / "transferops-stage11a-simulation.py"),
                "--port",
                str(port),
            ]
            if serve:
                args.append("--serve")
            if allow_reviews:
                args.append("--allow-reviews")
            env = {**os.environ, "PYTHONPATH": str(checkout / "src")}
            try:
                subprocess.run(args, cwd=checkout, env=env, check=True)
            except KeyboardInterrupt:
                if not serve:
                    raise
