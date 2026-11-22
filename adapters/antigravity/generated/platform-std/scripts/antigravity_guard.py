#!/usr/bin/env python3
"""PreToolUse guard for platform-std (Antigravity entry).

Turns the hook event (toolCall{name,args}, workspacePaths) into a guard_rules.Call and prints Antigravity's
decision JSON on stdout: {"decision": "deny"|"ask"|"allow", "reason": ...}. Antigravity does not document what
a crashing hook does, so every error here (bad stdin, unexpected shape, crash) prints a deny instead.
"""

import json
import os
import sys

import guard_rules

COMMAND_KEYS = ("CommandLine", "command", "commandLine")
WRITE_TOOLS = {"write_to_file", "replace_file_content", "multi_replace_file_content"}


def respond(decision: str, reason: str = "") -> None:
    out = {"decision": decision}
    if reason:
        out["reason"] = reason
    print(json.dumps(out))
    sys.exit(0)


def main() -> None:
    event = json.load(sys.stdin)
    if not isinstance(event, dict):
        respond("deny", "platform-std: hook event is not an object")
    tool_call = event.get("toolCall")
    if not isinstance(tool_call, dict):
        respond("deny", "platform-std: toolCall is missing or not an object")
    name = tool_call.get("name")
    args = tool_call.get("args", {})
    if not isinstance(name, str) or not isinstance(args, dict):
        respond("deny", "platform-std: toolCall has no name or its args are not an object")
    command = ""
    if name == "run_command":
        found = next((args[key] for key in COMMAND_KEYS if isinstance(args.get(key), str)), None)
        if found is None:
            respond("deny", "platform-std: run_command without a command string")
        command = found
        kind = "shell"
    else:
        kind = "write" if name in WRITE_TOOLS else "read"
    workspaces = event.get("workspacePaths")
    cwd = workspaces[0] if isinstance(workspaces, list) and workspaces and isinstance(workspaces[0], str) else ""
    call = guard_rules.Call(
        kind=kind,
        command=command,
        paths=tuple(value for value in args.values() if isinstance(value, str) and value),
        cwd=cwd or os.getcwd(),
        trusted_host=None,
        board="unsupported",
    )
    decision, reason = guard_rules.check(call)
    respond(decision, f"platform-std: {reason}" if reason else "")


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception as exc:
        respond("deny", f"platform-std: guard error: {exc}")
