#!/usr/bin/env python3
"""PreToolUse guard for platform-std (Kiro CLI entry).

Turns the hook event into a guard_rules.Call. A denied call exits 2 with `platform-std: <reason>` on stderr
(Kiro's block contract). Kiro has no "ask" for PreToolUse, so ask becomes deny. Any error (bad stdin,
unexpected shape, crash) also exits 2: the guard fails closed. Allowed calls exit 0 with no output.
"""

import json
import os
import re
import sys

import guard_rules

PATH_KEYS = ("path", "file_path", "filePath")
SHELL_TOOLS = {"shell", "execute_bash", "execute_pwsh", "execute_cmd"}
WRITE_TOOL = re.compile(r"write|edit|replace|append|create|delete|patch", re.I)


def block(reason: str) -> None:
    print(f"platform-std: {reason}", file=sys.stderr)
    sys.exit(2)


def collect_paths(data: dict) -> tuple[str, ...]:
    found = [data[key] for key in PATH_KEYS if isinstance(data.get(key), str) and data[key]]
    listed = data.get("paths")
    if isinstance(listed, list):
        found += [p for p in listed if isinstance(p, str) and p]
    return tuple(found)


def main() -> None:
    event = json.load(sys.stdin)
    if not isinstance(event, dict):
        block("hook event is not an object")
    data = event.get("tool_input")
    if data is None:
        data = {}
    if not isinstance(data, dict):
        block("tool_input is not an object")
    tool = str(event.get("tool_name") or "")
    command = data.get("command")
    if command is not None and not isinstance(command, str):
        block("shell command is not a string")
    if command is None and tool in SHELL_TOOLS:
        block("shell call without a command string")
    if isinstance(command, str):
        kind = "shell"
    elif WRITE_TOOL.search(tool):
        kind = "write"
    else:
        kind = "read"
    cwd = event.get("cwd")
    home = os.environ.get("HOME", "")
    raw_tmp = os.environ.get("TMPDIR", "")
    tmpdir = raw_tmp if raw_tmp.startswith("/") and os.path.normpath(raw_tmp) != "/" else ""
    temp_roots = ["/tmp", os.path.realpath("/tmp")]
    if tmpdir:
        temp_roots.extend([tmpdir, os.path.realpath(tmpdir)])
    call = guard_rules.Call(
        kind=kind,
        command=command or "",
        paths=collect_paths(data),
        cwd=cwd if isinstance(cwd, str) and cwd else os.getcwd(),
        trusted_host=None,
        board="unsupported",
        temp_dirs=tuple(dict.fromkeys(temp_roots)),
        tmpdir=tmpdir,
        home=home,
    )
    decision, reason = guard_rules.check(call)
    if decision != "allow":  # ask has no Kiro equivalent: treat it as deny
        block(reason)


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception as exc:
        print(f"platform-std: guard error: {exc}", file=sys.stderr)
        sys.exit(2)
