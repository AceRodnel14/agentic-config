#!/usr/bin/env python3
"""SessionStart hook: print the core standards and this repo's saved context.
Plain stdout on exit 0 is added to Claude's context."""

import json
import os
import subprocess
import sys
from pathlib import Path


def repo_root(cwd: str) -> Path:
    try:
        top = subprocess.run(
            ["git", "-C", cwd, "rev-parse", "--show-toplevel"], capture_output=True, text=True, timeout=5
        ).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        top = ""
    return Path(top or cwd)


def esp_reminder(root: Path, plugin_root: str) -> str:
    # PlatformIO project: board control starts only after the user agrees.
    if not (root / "platformio.ini").is_file():
        return ""
    return (
        "\n# PlatformIO project\nBoard control is off for this session. Before the first "
        "action that needs the physical board (flash, erase, monitor), ask the user whether "
        "to start controlling the board; if yes, run the platform-std:esp-board skill. "
        f"Details: {plugin_root}/standards/embedded.md\n"
    )


def main() -> int:
    event = json.load(sys.stdin)
    root = os.environ.get("CLAUDE_PLUGIN_ROOT", "")
    core = Path(root, "standards", "core.md").read_text(encoding="utf-8")
    print(core.replace("{{PLUGIN_ROOT}}", root))
    project = repo_root(event.get("cwd") or os.getcwd())
    print(esp_reminder(project, root))

    context_repo = os.environ.get("CLAUDE_PLUGIN_OPTION_CONTEXT_REPO_PATH")
    if not context_repo:
        return 0
    name = project.name
    context_file = Path(os.path.expanduser(context_repo), "context", f"{name}.md")
    if context_file.is_file():
        print(f"\n# Saved project context ({context_file})\n")
        print(context_file.read_text(encoding="utf-8"))
    else:
        print(f"\nNo saved project context yet; checkpoints will create {context_file}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
