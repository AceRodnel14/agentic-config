#!/usr/bin/env python3
"""SessionStart hook for platform-std (Kiro CLI entry).

Prints the saved context/<repo>.md of the project in the session's cwd (origin/main first, then the
working tree of the context repo) so Kiro adds it to the agent's context. Always exits 0 and prints
nothing on any error or when there is no saved context.

Usage: kiro_session_start.py --context-repo PATH   (stdin: the hook event JSON with "cwd")
"""

import argparse
import json
import os
import sys
from pathlib import Path

from context import repo_root, saved_context


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--context-repo", default="")
    args, _ = parser.parse_known_args()
    if not args.context_repo or "{{" in args.context_repo:
        return
    event = json.load(sys.stdin)
    cwd = event.get("cwd") if isinstance(event, dict) else None
    project = repo_root(cwd if isinstance(cwd, str) and cwd else os.getcwd())
    context = saved_context(Path(os.path.expanduser(args.context_repo)), project.name)
    if context:
        text = f"# Saved project context ({context[0]})\n\n{context[1]}"
        sys.stdout.buffer.write(text.encode("utf-8"))
        sys.stdout.buffer.flush()


if __name__ == "__main__":
    try:
        main()
    except BaseException:  # never break session start
        pass
    sys.exit(0)
