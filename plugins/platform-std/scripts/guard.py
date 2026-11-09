#!/usr/bin/env python3
"""PreToolUse guard for platform-std.

Always denies: pushing to main/master, pushing branches that don't start with "ai/",
MRs whose title doesn't start with "AI-ed: ", merging MRs, commits without the "AI-ed: " prefix,
any access to /mnt/ (Windows drives and WSL internals), and touching an infra repo's
.substitute file (real sensitive values; only the user edits it), and kubectl/helm commands
that change a cluster (apply, create, delete, install, upgrade, ...; only reads, rendering
and linting run).
Board commands (flash, erase, monitor, esptool, usbipd) are denied until the user agreed
and the esp-board skill unlocked this session; after that they run without prompts.
Asks first: other Windows executables (*.exe, PowerShell, cmd), or every change when not on
the trusted WSL host (AGENTIC_TRUSTED_HOST=1 in that host's user settings).
"""

import json
import os
import re
import shlex
import subprocess
import sys
from pathlib import Path

from workmode import is_work_mode

PROTECTED = {"main", "master"}
COMMIT_PREFIX = "AI-ed: "
BRANCH_PREFIX = "ai/"
WINDOWS_HOST = re.compile(r"\.exe\b|\bpowershell\b|\bpwsh\b|\bcmd\s+/c\b", re.I)
MNT = re.compile(r"(^|[\s'\"=:(])/mnt(/|$|[\s'\"])")
MUTATING = {"Bash", "Edit", "Write", "NotebookEdit"}
DEVICE = re.compile(r"\b(pio|platformio)\b[^\n;&|]*(\b(upload|uploadfs|erase|monitor)\b)|\besptool(\.py)?\b|\busbipd\b")
SUBSTITUTE = re.compile(r"\.substitute(?![\w.])")
# Keeping the file out of a search is fine: grep --exclude[=]..., rg -g '!...', git pathspec ':!...'.
SUBSTITUTE_EXCLUDED = re.compile(
    r"--exclude(=|\s+)['\"]?\.substitute['\"]?(?=\s|$)|-g\s+['\"]!\.substitute['\"]|['\"]:(!|\(exclude\))\.substitute['\"]"
)
REDIRECT = re.compile(r"^\d*[<>]|^&>")
SEGMENT_SPLIT = re.compile(r"&&|\|\||;|\||\n")
PUSH_OPTS_WITH_VALUE = {"-o", "--push-option", "--repo", "--receive-pack", "--exec"}
# Cluster changes go through the manifests repo's MR, never from here: only these subcommands
# (reading, rendering, linting) may run; everything else (apply, delete, install, ...) is denied.
CLUSTER_READ_ONLY = {
    "kubectl": set(
        "get describe logs explain api-resources api-versions version kustomize diff top events auth "
        "cluster-info config completion".split()
    ),
    "helm": set(
        "template lint show inspect search repo dependency dep version list ls status get history env "
        "package pull verify completion".split()
    ),
}
CLUSTER_READ_ONLY_ACTIONS = {
    "kubectl config": ("view", "get-", "current-context"),
    "kubectl auth": ("can-i", "whoami"),
}
HEREDOC_BODY = re.compile(r"<<-?\s*(['\"]?)(\w+)\1([^\n]*)\n.*?\n\s*\2(?=\n|$)", re.S)
COMMAND_WRAPPERS = {"sudo", "env", "xargs", "time", "command", "exec", "nohup", "timeout", "watch"}
CLUSTER_FLAGS_WITH_VALUE = set(
    "-n --namespace --context --kubeconfig --cluster --user -s --server --token --kube-context "
    "--kube-apiserver --kube-token --registry-config --repository-cache --repository-config".split()
)
# Work mode (workmode.py): the user commits and handles PRs; agents only edit the working tree.
WORK = "Work mode:"
GIT_OPTS_WITH_VALUE = {"-C", "-c", "--git-dir", "--work-tree", "--namespace"}
GIT_HISTORY = set(
    "commit commit-tree push pull merge rebase cherry-pick revert am worktree send-email request-pull "
    "update-ref send-pack fast-import".split()
)
# git [-C dir | -c k=v | --opt[=v]]... <history subcommand> [next word], anywhere in the command text.
GIT_HISTORY_TEXT = re.compile(
    r"(?<![\w.-])git(?:\s+(?:-[Cc]\s+\S+|--?[\w-]+(?:=\S+)?))*\s+("
    + "|".join(sorted(map(re.escape, GIT_HISTORY), key=len, reverse=True))
    + r")(?![\w.-])(?:\s+(\S+))?"
)
PR_API = re.compile(r"pull-?requests|/pulls\b", re.I)
READ_VERB = re.compile(r"(read|get|list|query|search|view|fetch|export|guide|describe|find|show)(_|$)", re.I)
GIT_READ = set("log show diff status rev-parse ls-files grep fetch blame".split())  # + remote [-v|get-url]
WRITE_HINT = re.compile(r">|\btee\b|-delete\b|-exec(dir)?\b|-ok(dir)?\b|-fprint|-fls\b")
GH_PR_READ = {"view", "list", "diff", "status", "checks"}
GLAB_MR_READ = {"view", "list", "diff"}
HTTP_CLIENTS = {"curl", "wget", "http", "https", "xh", "httpie"}
READ_ONLY = set("cat ls head tail grep rg find wc less file stat".split())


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


def current_branch(cwd: str) -> str:
    try:
        out = subprocess.run(
            ["git", "-C", cwd, "rev-parse", "--abbrev-ref", "HEAD"], capture_output=True, text=True, timeout=5
        )
        return out.stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return ""


def is_tag(ref: str, cwd: str) -> bool:
    if ref.startswith("refs/tags/"):
        return True
    try:
        return (
            subprocess.run(
                ["git", "-C", cwd, "show-ref", "--verify", "--quiet", f"refs/tags/{ref}"], timeout=5
            ).returncode
            == 0
        )
    except (OSError, subprocess.SubprocessError):
        return False


def push_violation(command: str, cwd: str) -> str:
    """Deny reason if a git push breaks the branch or MR-title rules, else ""."""
    for segment in SEGMENT_SPLIT.split(command):
        try:
            tokens = shlex.split(segment)
        except ValueError:
            continue
        if "git" not in tokens or "push" not in tokens:
            continue
        git_dir = cwd
        if "-C" in tokens[: tokens.index("push")]:
            git_dir = tokens[tokens.index("-C") + 1]
        positional, options, skip = [], [], ""
        for tok in tokens[tokens.index("push") + 1 :]:
            if skip:
                if skip in ("-o", "--push-option"):
                    options.append(tok)
                skip = ""
            elif tok in PUSH_OPTS_WITH_VALUE:
                skip = tok
            elif tok.startswith("--push-option="):
                options.append(tok.split("=", 1)[1])
            elif not tok.startswith("-") and not REDIRECT.match(tok):
                positional.append(tok)
        refspecs = positional[1:]  # first positional is the remote
        if refspecs:
            targets = [(ref.lstrip("+").split(":")[-1].removeprefix("refs/heads/"), ref) for ref in refspecs]
        elif "--tags" in tokens:
            targets = []
        else:
            targets = [(current_branch(git_dir), "")]
        deleting = "--delete" in tokens or "-d" in tokens
        for dst, ref in targets:
            if dst == "HEAD":
                dst = current_branch(git_dir)
            if dst in PROTECTED:
                return "Never push to main/master. Push a branch and open a merge request."
            if deleting or ref.startswith(":") or is_tag(dst, git_dir):
                continue
            if not dst.startswith(BRANCH_PREFIX):
                return (
                    f'AI-assisted branches must start with "{BRANCH_PREFIX}" (got "{dst}"). '
                    f"Rename it first: git branch -m {BRANCH_PREFIX}<topic>"
                )
        titles = [o.split("=", 1)[1] for o in options if o.startswith("merge_request.title=")]
        if "merge_request.create" in options and not titles:
            return f'Give the MR a title starting with "{COMMIT_PREFIX}": -o merge_request.title="{COMMIT_PREFIX}..."'
        if any(not t.startswith(COMMIT_PREFIX) for t in titles):
            return f'MR titles must start with "{COMMIT_PREFIX}".'
    return ""


def glab_mr_create_without_title(command: str) -> bool:
    for segment in SEGMENT_SPLIT.split(command):
        try:
            tokens = shlex.split(segment)
        except ValueError:
            continue
        if tokens[:3] != ["glab", "mr", "create"]:
            continue
        titles = [tokens[i + 1] for i, tok in enumerate(tokens[:-1]) if tok in ("--title", "-t")]
        titles += [tok.split("=", 1)[1] for tok in tokens if tok.startswith("--title=")]
        if not titles or any(not t.startswith(COMMIT_PREFIX) for t in titles):
            return True
    return False


def cluster_change(command: str) -> str:
    # Returns "kubectl apply"-style text for the first cluster-changing command, else "".
    command = HEREDOC_BODY.sub("", command)  # heredoc text is data, not commands
    for segment in SEGMENT_SPLIT.split(command):
        try:
            tokens = shlex.split(segment)
        except ValueError:
            tokens = segment.split()
        for i, tok in enumerate(tokens):
            if i and tokens[i - 1] == "-c":
                found = cluster_change(tok)  # bash -c "...", sh -c '...'
                if found:
                    return found
            tool = Path(tok).name
            if tool not in CLUSTER_READ_ONLY:
                continue
            # Only in command position (after sudo/env/xargs/...), not as an argument (grep kubectl).
            if any(not (t in COMMAND_WRAPPERS or t.startswith("-") or "=" in t or t.isdigit()) for t in tokens[:i]):
                continue
            rest = iter(tokens[i + 1 :])
            sub = ""
            for arg in rest:
                if arg in CLUSTER_FLAGS_WITH_VALUE:
                    next(rest, None)
                elif not arg.startswith("-"):
                    sub = arg
                    break
            if sub and sub not in CLUSTER_READ_ONLY[tool]:
                return f"{tool} {sub}"
            allowed = CLUSTER_READ_ONLY_ACTIONS.get(f"{tool} {sub}")
            action = next((a for a in rest if not a.startswith("-")), "")
            if allowed and action and not any(action == a or action.startswith(a) for a in allowed):
                return f"{tool} {sub} {action}"
    return ""


def git_subcommand(tokens: list[str]) -> tuple[str, list[str]]:
    """("commit", rest) for git in command position (after sudo/env/...), else ("", [])."""
    for i, tok in enumerate(tokens):
        if Path(tok).name == "git":
            if any(not (t in COMMAND_WRAPPERS or t.startswith("-") or "=" in t or t.isdigit()) for t in tokens[:i]):
                return "", []
            rest = iter(tokens[i + 1 :])
            for arg in rest:
                if arg in GIT_OPTS_WITH_VALUE:
                    next(rest, None)
                elif not arg.startswith("-"):
                    return arg, list(rest)
            return "", []
    return "", []


def work_violation(tool: str, data: dict, command: str, cwd: str, path: str) -> str:
    """Deny reason for work mode (agentic-config from GitHub), else ""."""
    if tool == "EnterWorktree" or (tool == "Agent" and data.get("isolation") in ("worktree", "remote")):
        return f"{WORK} no git worktrees or remote agents at work. Run the agent in the user's repo folder."
    if tool == "Artifact" and (data.get("action") or "publish") == "publish":
        return f"{WORK} nothing is published from work sessions. Give the result in chat or as a local file."
    # Artifact data/comments and MCP connectors: only reads (fails closed on unknown actions).
    if tool in ("ArtifactData", "ArtifactComments") and not READ_VERB.match(str(data.get("action") or "")):
        return f"{WORK} nothing is sent from work sessions. Give the result in chat or as a local file."
    if tool.startswith("mcp__") and not READ_VERB.match(tool.rsplit("__", 1)[-1]):
        return f"{WORK} MCP tools may only read at work; nothing is sent from work sessions."
    repo = os.environ.get("CLAUDE_PLUGIN_OPTION_CONTEXT_REPO_PATH", "")
    repo = os.path.realpath(os.path.expanduser(repo)) if repo else ""

    def in_repo(p: str) -> bool:
        p = os.path.realpath(os.path.join(cwd, os.path.expanduser(p)))
        return bool(repo) and (p == repo or p.startswith(repo + os.sep))

    if tool in ("Edit", "Write", "NotebookEdit") and path and in_repo(path):
        return f"{WORK} nothing is written to agentic-config (no context or research notes). Report it in chat."
    if not command:
        return ""
    command = HEREDOC_BODY.sub("", command)
    # Git history anywhere in the text: also inside bash -c '...', eval, ( ... ), find -exec, xargs.
    for match in GIT_HISTORY_TEXT.finditer(command):
        if not (match.group(1) == "worktree" and match.group(2) == "list"):
            return (
                f"{WORK} no `git {match.group(1)}`. The user commits and opens the PR in Bitbucket: leave "
                "the changes in the working tree and summarise them in chat."
            )
    return work_command_violation(command, cwd, in_repo if repo else None, repo)


def work_command_violation(command: str, cwd: str, in_repo, repo: str) -> str:
    for segment in SEGMENT_SPLIT.split(command):
        try:
            tokens = shlex.split(segment.strip(" \t(){}"))
        except ValueError:
            tokens = segment.split()
        if not tokens:
            continue
        # Commands inside bash -c "..." / sh -c '...' / eval '...' get the same checks.
        inner = [tok for i, tok in enumerate(tokens) if i and tokens[i - 1] == "-c"]
        if Path(tokens[0]).name == "eval":
            inner.append(" ".join(tokens[1:]))
        for text in inner:
            found = work_command_violation(text, cwd, in_repo, repo)
            if found:
                return found
        names = [Path(t).name for t in tokens]
        for cli, group, read_only in (("gh", "pr", GH_PR_READ), ("glab", "mr", GLAB_MR_READ)):
            if cli in names:
                after = tokens[names.index(cli) + 1 :]  # also gh -R owner/repo pr create
                action = after[after.index(group) + 1 : after.index(group) + 2] if group in after else []
                if action and action[0] not in read_only:
                    return f"{WORK} no PRs or MRs; the user opens them in Bitbucket."
        if names[0] in ("bb", "bitbucket") or (
            (set(names) & HTTP_CLIENTS or "api" in names) and PR_API.search(segment)
        ):
            return f"{WORK} no PRs through a CLI or API; the user opens them."
        if names[0] == "cd" and len(tokens) > 1:
            cwd = os.path.join(cwd, os.path.expanduser(tokens[1]))
            continue
        if in_repo and touches(tokens, cwd, in_repo, repo):
            sub, rest = git_subcommand(tokens)
            git_read = names[0] == "git" and (
                sub in GIT_READ
                or (sub == "remote" and all(a in ("get-url", "-v", "--verbose", "origin") for a in rest))
            )
            if not (names[0] in READ_ONLY or git_read) or WRITE_HINT.search(segment):
                return f"{WORK} nothing is written to agentic-config (no context or research notes). Read only."
    return ""


def touches(tokens: list[str], cwd: str, in_repo, repo: str) -> bool:
    """True when the segment runs inside the agentic-config checkout or names a path in it
    (absolute, ~/, relative to the tracked cwd, or through a symlink)."""
    if in_repo(cwd):
        return True
    for tok in tokens:
        for part in re.split(r"[=:]", tok):
            if part and ("/" in part or part in (".", "..") or os.path.lexists(os.path.join(cwd, part))):
                if repo in os.path.expanduser(part) or in_repo(os.path.join(cwd, os.path.expanduser(part))):
                    return True
    return False


def main() -> None:
    event = json.load(sys.stdin)
    tool = event.get("tool_name", "")
    data = event.get("tool_input") or {}
    cwd = event.get("cwd") or os.getcwd()
    command = data.get("command", "") if tool == "Bash" else ""
    path = data.get("file_path") or data.get("notebook_path") or data.get("path") or ""
    is_commit = re.search(r"\bgit\b[^\n;&|]*\bcommit\b", command)

    if path.startswith("/mnt/") or path == "/mnt" or (MNT.search(command) and not is_commit):
        decide("deny", "Access to /mnt/ (Windows drives) is not allowed. Work inside the WSL filesystem.")
    is_push = re.search(r"\bgit\b[^\n;&|]*\bpush\b", command)
    searched = SUBSTITUTE.search(SUBSTITUTE_EXCLUDED.sub("", command))
    if Path(path).name == ".substitute" or (searched and not (is_commit or is_push)):
        decide(
            "deny",
            ".substitute holds real sensitive values: only the user reads or edits it. "
            "Tell them which values need a mapping instead.",
        )

    if is_work_mode():
        reason = work_violation(tool, data, command, cwd, path)
        if reason:
            decide("deny", reason)

    if command:
        reason = push_violation(command, cwd)
        if reason:
            decide("deny", reason)
        change = cluster_change(command)
        if change:
            decide(
                "deny",
                f"`{change}` changes a cluster. Validate offline instead (kubeconform, kube-linter, "
                "helm lint/template, kubectl kustomize; containers.md) and ship it through the "
                "manifests repo's MR.",
            )
        if glab_mr_create_without_title(command):
            decide("deny", f'MR titles must start with "{COMMIT_PREFIX}": glab mr create --title "{COMMIT_PREFIX}..."')
        if re.search(r"\bglab\s+mr\s+merge\b|merge_request\.merge_when_pipeline_succeeds", command):
            decide("deny", "Merging is done by the user. Open or update the MR instead.")
        if (
            re.search(r"\bgit\b[^\n;&|]*\bcommit\b", command)
            and "--no-edit" not in command
            and COMMIT_PREFIX not in command
        ):
            decide("deny", f'Commit messages must start with "{COMMIT_PREFIX}". Use git commit -m "{COMMIT_PREFIX}..."')

    if tool in MUTATING and os.environ.get("AGENTIC_TRUSTED_HOST") != "1":
        decide("ask", "Not on the trusted WSL host: confirm this change.")
    if DEVICE.search(command):
        marker = Path(
            os.environ.get("CLAUDE_PLUGIN_DATA") or "/nonexistent",
            "board-sessions",
            event.get("session_id") or "unknown",
        )
        if not marker.exists():
            decide(
                "deny",
                "Board control isn't started in this session. Ask the user whether to "
                "start controlling the board, then run the platform-std:esp-board skill.",
            )
        command = re.sub(r"\busbipd\.exe\b", "usbipd", command)  # usbipd is part of board control
    if WINDOWS_HOST.search(command):
        decide("ask", "This touches the Windows host: confirm before it runs.")


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception as exc:  # fail open, but tell the user
        print(f"platform-std guard error: {exc}", file=sys.stderr)
        sys.exit(1)
