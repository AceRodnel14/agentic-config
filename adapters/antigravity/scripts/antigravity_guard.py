#!/usr/bin/env python3
"""PreToolUse guard for platform-std (Antigravity entry).

Turns the hook event (toolCall{name,args}, workspacePaths) into a guard_rules.Call and prints Antigravity's
decision JSON on stdout: {"decision": "deny"|"ask"|"allow", "reason": ...}. Antigravity does not document what
a crashing hook does, so every error here (bad stdin, unexpected shape, crash) prints a deny instead.
"""

import json
import os
import posixpath
import re
import sys
from urllib.parse import unquote, urlparse

import guard_rules

CONV_ID = re.compile(r"^[A-Za-z0-9_.-]+$")

COMMAND_KEYS = ("CommandLine", "command", "commandLine")
WRITE_TOOLS = {"write_file", "edit_file", "write_to_file", "replace_file_content", "multi_replace_file_content"}
URL_KEYS = {"url", "targeturl", "starturl", "openurl", "href", "uri"}
PATH_KEYS = {
    "path",
    "paths",
    "targetfile",
    "target_file",
    "filepath",
    "file_path",
    "absolutepath",
    "absolute_path",
    "searchpath",
    "search_path",
    "searchdirectory",
    "search_directory",
    "directory",
    "directorypath",
    "directory_path",
    "targetdirectory",
    "target_directory",
    "cwd",
    "workdir",
    "workingdirectory",
    "working_directory",
}


def file_url_to_path(value: str) -> str | None:
    """Decode a file:// URL into a normalised POSIX path, or return None for non-file URLs."""
    parsed = urlparse(value.strip())
    if parsed.scheme.lower() != "file":
        return None
    path = unquote(parsed.path)
    netloc = unquote(parsed.netloc)
    if netloc and netloc.lower() != "localhost":
        path = f"/{netloc}{path if path.startswith('/') else '/' + path}"
    if not path:
        return None
    norm = posixpath.normpath(path)
    return "/" + norm.lstrip("/") if norm.startswith("//") else norm


def collect_paths(args: dict[str, object], found: list[str], *, inspect_mcp_args: bool = False) -> None:
    for key, value in args.items():
        low = key.lower()
        if inspect_mcp_args and low == "arguments":
            if value is None:
                continue
            nested: object = value
            if isinstance(value, str):
                if not value.strip():
                    continue
                try:
                    nested = json.loads(value)
                except ValueError as exc:
                    raise ValueError("call_mcp_tool Arguments is not valid JSON") from exc
            if not isinstance(nested, dict):
                raise ValueError("call_mcp_tool Arguments must be a JSON object")
            collect_paths(nested, found)
            continue
        if low in PATH_KEYS:
            items = [value] if isinstance(value, str) else value if isinstance(value, list) else []
            for item in items:
                if isinstance(item, str) and item:
                    decoded = file_url_to_path(item)
                    found.append(decoded if decoded is not None else item)
        elif low in URL_KEYS:
            items = [value] if isinstance(value, str) else value if isinstance(value, list) else []
            for item in items:
                if isinstance(item, str) and item:
                    decoded = file_url_to_path(item)
                    if decoded is not None:
                        found.append(decoded)


def extract_paths(args: dict[str, object], tool_name: str = "") -> tuple[str, ...]:
    """Return file/directory path strings from known path and file:// URL keys (ignoring file contents)."""
    found: list[str] = []
    collect_paths(args, found, inspect_mcp_args=tool_name == "call_mcp_tool")
    return tuple(found)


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
    home = os.environ.get("HOME", "")
    raw_tmp = os.environ.get("TMPDIR", "")
    tmpdir = raw_tmp if raw_tmp.startswith("/") and os.path.normpath(raw_tmp) != "/" else ""
    temp_roots = ["/tmp", os.path.realpath("/tmp")]
    if tmpdir:
        temp_roots.extend([tmpdir, os.path.realpath(tmpdir)])
    conv_id = event.get("conversationId")
    if isinstance(conv_id, str) and CONV_ID.fullmatch(conv_id) and home.startswith("/"):
        temp_roots.append(os.path.join(home, ".gemini", "antigravity", "brain", conv_id, "scratch"))
    call = guard_rules.Call(
        kind=kind,
        command=command,
        paths=extract_paths(args, name),
        cwd=cwd or os.getcwd(),
        trusted_host=None,
        board="unsupported",
        temp_dirs=tuple(dict.fromkeys(temp_roots)),
        tmpdir=tmpdir,
        home=home,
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
