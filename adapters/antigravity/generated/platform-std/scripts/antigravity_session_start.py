#!/usr/bin/env python3
"""SessionStart hook for platform-std (Antigravity entry).

Prints {"injectSteps": [{"systemMessage": {"systemMessage": <context summary>}}]} for the project in the
session's first workspace path (context/<repo>.md of the context repo: origin/main first, then its working
tree), or {"injectSteps": []} when there is nothing to add or anything goes wrong. Always exits 0.

Usage: antigravity_session_start.py --context-repo PATH   (stdin: the hook event JSON)
"""

import argparse
import json
import os
import sys
from pathlib import Path

from context import repo_root, session_context


def injected_text() -> str:
    parser = argparse.ArgumentParser()
    parser.add_argument("--context-repo", default="")
    args, _ = parser.parse_known_args()
    if not args.context_repo or "{{" in args.context_repo:
        return ""
    event = json.load(sys.stdin)
    if not isinstance(event, dict):
        return ""
    workspaces = event.get("workspacePaths")
    cwd = workspaces[0] if isinstance(workspaces, list) and workspaces and isinstance(workspaces[0], str) else ""
    project = repo_root(cwd or os.getcwd())
    return session_context(Path(os.path.expanduser(args.context_repo)), project.name)


def main() -> None:
    try:
        text = injected_text()
    except Exception:  # never break session start
        text = ""
    steps = [{"systemMessage": {"systemMessage": text}}] if text else []
    sys.stdout.buffer.write(json.dumps({"injectSteps": steps}).encode("utf-8"))
    sys.stdout.buffer.flush()


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        pass
    sys.exit(0)
