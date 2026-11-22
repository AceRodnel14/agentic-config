"""Shared helpers for the SessionStart hooks: find the project's repo and its saved context file."""

import subprocess
from pathlib import Path


def repo_root(cwd: str) -> Path:
    try:
        top = subprocess.run(
            ["git", "-C", cwd, "rev-parse", "--show-toplevel"], capture_output=True, text=True, timeout=5
        ).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        top = ""
    return Path(top or cwd)


def git(repo: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, timeout=5)


def saved_context(repo: Path, name: str) -> tuple[str, str] | None:
    """(source, text) of the project's context file: merged main first (context ships as MRs,
    so the checkout may be behind or on another branch), else the working tree."""
    rel = f"context/{name}.md"
    try:
        shown = git(repo, "show", f"origin/main:{rel}")
    except (OSError, subprocess.SubprocessError):
        shown = None
    if shown is not None and shown.returncode == 0 and shown.stdout.strip():
        return f"origin/main:{rel} in {repo}", shown.stdout
    path = repo / rel
    if path.is_file():
        return str(path), path.read_text(encoding="utf-8")
    return None
