#!/usr/bin/env python3
"""PreToolUse guard for platform-std (Claude Code entry).

Turns the hook event into a guard_rules.Call and prints Claude's permissionDecision JSON.
The rules themselves (what is denied or asked about) live in guard_rules.py.
Env: AGENTIC_TRUSTED_HOST=1 (user settings of the trusted WSL host) marks the host as trusted;
CLAUDE_PLUGIN_DATA/board-sessions/<session_id> is the marker the esp-board skill creates.
"""

import json
import os
import sys
from pathlib import Path

import guard_rules

KINDS = {
    "Bash": "shell",
    "Edit": "write",
    "Write": "write",
    "NotebookEdit": "write",
    "Read": "read",
    "Grep": "read",
    "Glob": "read",
}


def decide(decision: str, reason: str) -> None:
    print(
        json.dumps(
            {
                "hookSpecificOutput": {
                    "hookEventName": "PreToolUse",
                    "permissionDecision": decision,
                    "permissionDecisionReason": reason,
                }
            }
        )
    )
    sys.exit(0)


def main() -> None:
    event = json.load(sys.stdin)
    tool = event.get("tool_name", "")
    data = event.get("tool_input") or {}
    kind = KINDS.get(tool, "other")
    path = data.get("file_path") or data.get("notebook_path") or data.get("path") or ""
    marker = Path(
        os.environ.get("CLAUDE_PLUGIN_DATA") or "/nonexistent",
        "board-sessions",
        event.get("session_id") or "unknown",
    )
    home = os.environ.get("HOME", "")
    raw_tmp = os.environ.get("TMPDIR", "")
    tmpdir = raw_tmp if raw_tmp.startswith("/") and os.path.normpath(raw_tmp) != "/" else ""
    temp_roots = ["/tmp", os.path.realpath("/tmp")]
    if tmpdir:
        temp_roots.extend([tmpdir, os.path.realpath(tmpdir)])
    call = guard_rules.Call(
        kind=kind,
        command=data.get("command", "") if tool == "Bash" else "",
        paths=(path,) if path else (),
        cwd=event.get("cwd") or os.getcwd(),
        trusted_host=os.environ.get("AGENTIC_TRUSTED_HOST") == "1",
        board="unlocked" if marker.exists() else "locked",
        temp_dirs=tuple(dict.fromkeys(temp_roots)),
        tmpdir=tmpdir,
        home=home,
    )
    decision, reason = guard_rules.check(call)
    if decision != "allow":
        decide(decision, reason)


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception as exc:  # fail open, but tell the user
        print(f"platform-std guard error: {exc}", file=sys.stderr)
        sys.exit(1)
