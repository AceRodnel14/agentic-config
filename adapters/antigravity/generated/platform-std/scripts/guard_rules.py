"""Tool-agnostic guard rules for platform-std.

Each tool's hook entry (Claude Code, Kiro, Antigravity) turns its event into a Call and asks check().

Always denies: pushing to main/master, pushing branches that don't start with "ai/",
MRs whose title doesn't start with "AI-ed: ", merging MRs, commits without the "AI-ed: " prefix,
any access to /mnt/ (Windows drives and WSL internals), and touching an infra repo's
.substitute file (real sensitive values; only the user edits it), and kubectl/helm commands
that change a cluster (apply, create, delete, install, upgrade, ...; only reads, rendering
and linting run).
Board commands (flash, erase, monitor, esptool, usbipd) are denied unless the entry reports the
board as unlocked (only Claude Code has the esp-board skill that unlocks it).
Asks first: other Windows executables (*.exe, PowerShell, cmd), or every change when the entry
says it is not on the trusted WSL host.

check() reads no environment and does no I/O except git in call.cwd; it never raises.
"""

import re
import shlex
import subprocess
from dataclasses import dataclass
from pathlib import Path

PROTECTED = {"main", "master"}
COMMIT_PREFIX = "AI-ed: "
BRANCH_PREFIX = "ai/"
WINDOWS_HOST = re.compile(r"\.exe\b|\bpowershell\b|\bpwsh\b|\bcmd\s+/c\b", re.I)
MNT = re.compile(r"(^|[\s'\"=:(])/mnt(/|$|[\s'\"])")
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


@dataclass(frozen=True)
class Call:
    """What a tool is about to do, in tool-independent terms."""

    kind: str  # "shell" | "write" | "read" | "other"
    command: str = ""  # shell command line (kind "shell" only)
    paths: tuple[str, ...] = ()  # every file path the call touches
    cwd: str = ""
    trusted_host: bool | None = None  # None: the tool cannot tell, so no trusted-host rule
    board: str = "unsupported"  # "locked" | "unlocked" | "unsupported"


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
            index = tokens.index("-C") + 1
            if index < len(tokens):
                git_dir = tokens[index]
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


def _check(call: Call) -> tuple[str, str]:
    command = call.command if call.kind == "shell" else ""
    cwd = call.cwd or "."
    is_commit = re.search(r"\bgit\b[^\n;&|]*\bcommit\b", command)

    if any(p.startswith("/mnt/") or p == "/mnt" for p in call.paths) or (MNT.search(command) and not is_commit):
        return "deny", "Access to /mnt/ (Windows drives) is not allowed. Work inside the WSL filesystem."
    is_push = re.search(r"\bgit\b[^\n;&|]*\bpush\b", command)
    searched = SUBSTITUTE.search(SUBSTITUTE_EXCLUDED.sub("", command))
    if any(Path(p).name == ".substitute" for p in call.paths) or (searched and not (is_commit or is_push)):
        return (
            "deny",
            ".substitute holds real sensitive values: only the user reads or edits it. "
            "Tell them which values need a mapping instead.",
        )

    if command:
        reason = push_violation(command, cwd)
        if reason:
            return "deny", reason
        change = cluster_change(command)
        if change:
            return (
                "deny",
                f"`{change}` changes a cluster. Validate offline instead (kubeconform, kube-linter, "
                "helm lint/template, kubectl kustomize; containers.md) and ship it through the "
                "manifests repo's MR.",
            )
        if glab_mr_create_without_title(command):
            return "deny", f'MR titles must start with "{COMMIT_PREFIX}": glab mr create --title "{COMMIT_PREFIX}..."'
        if re.search(r"\bglab\s+mr\s+merge\b|merge_request\.merge_when_pipeline_succeeds", command):
            return "deny", "Merging is done by the user. Open or update the MR instead."
        if is_commit and "--no-edit" not in command and COMMIT_PREFIX not in command:
            return "deny", f'Commit messages must start with "{COMMIT_PREFIX}". Use git commit -m "{COMMIT_PREFIX}..."'

    if call.kind in ("shell", "write") and call.trusted_host is False:
        return "ask", "Not on the trusted WSL host: confirm this change."
    if DEVICE.search(command):
        if call.board == "locked":
            return (
                "deny",
                "Board control isn't started in this session. Ask the user whether to "
                "start controlling the board, then run the platform-std:esp-board skill.",
            )
        if call.board != "unlocked":
            return "deny", "Board control is only available in Claude Code (platform-std:esp-board)"
        command = re.sub(r"\busbipd\.exe\b", "usbipd", command)  # usbipd is part of board control
    if WINDOWS_HOST.search(command):
        return "ask", "This touches the Windows host: confirm before it runs."
    return "allow", ""


def check(call: Call) -> tuple[str, str]:
    """(decision, reason): decision is "allow", "ask" or "deny"; the first matching rule wins."""
    try:
        return _check(call)
    except Exception as exc:  # never raise: an unexpected failure must not let a call through
        return "deny", f"platform-std guard error: {exc}"
