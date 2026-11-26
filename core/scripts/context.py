"""Shared helpers for the SessionStart hooks: find the project's repo and its saved context file."""

import re
import shlex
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


def session_context(repo: Path, name: str) -> str:
    """A short startup view and a pointer to the full note on merged main or in the checkout."""
    rel = f"context/{name}.md"
    try:
        shown = git(repo, "show", f"origin/main:{rel}")
    except (OSError, subprocess.SubprocessError):
        shown = None
    if shown is not None and shown.returncode == 0 and shown.stdout.strip():
        text = shown.stdout
        source = f"Use {shlex.join(['git', '-C', str(repo), 'show', f'origin/main:{rel}'])}"
    else:
        path = repo / rel
        if not path.is_file():
            return ""
        text = path.read_text(encoding="utf-8")
        source = f"Read {str(path)!r}"
    if not text.strip():
        return ""

    # Top-level sections follow the checkpoint template. Legacy notes without a
    # summary keep the parts needed to begin work. Small free-form notes still work.
    preamble, *sections = re.split(r"^##[ \t]+([^\n]+)\n", text, flags=re.M)
    by_title = {title.strip(): body.strip() for title, body in zip(sections[::2], sections[1::2], strict=True)}
    summary = by_title.get("Session summary")
    if not summary:
        summary = "\n\n".join(
            f"## {title}\n{by_title[title]}"
            for title in ("Purpose", "How to build, test, run", "Conventions")
            if by_title.get(title)
        )
    if not summary:
        fallback = text if len(text) <= 1200 else preamble
        summary = fallback.strip() if len(fallback) <= 1200 else ""

    return (
        f"# Saved project context\n\n{summary}\n\n"
        f"{source} for task-specific details when needed. Consult relevant conventions and gotchas.\n"
    )
