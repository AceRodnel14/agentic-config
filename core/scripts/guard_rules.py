"""Tool-agnostic guard rules for platform-std.

Each tool's hook entry (Claude Code, Kiro, Antigravity) turns its event into a Call and asks check().

Always denies: pushing to main/master, pushing branches that don't start with "ai/",
MRs whose title doesn't start with "AI-ed: ", merging MRs, commits without the "AI-ed: " prefix,
any access to /mnt/ (Windows drives and WSL internals), touching an infra repo's
.substitute file (real sensitive values; only the user edits it), kubectl/helm commands
that change a cluster (apply, create, delete, install, upgrade, ...; only reads, rendering
and linting run), and deleting files outside the active project directory or temporary folders
(or deleting/globbing a project or temp directory root).
Board commands (flash, erase, monitor, esptool, usbipd) are denied unless the entry reports the
board as unlocked (only Claude Code has the esp-board skill that unlocks it).
Asks first: other Windows executables (*.exe, PowerShell, cmd), or every change when the entry
says it is not on the trusted WSL host.

check() reads no environment and does no I/O except git in call.cwd; it never raises.
"""

import posixpath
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
DELETE_WRAPPERS = {"sudo", "env", "time", "command", "exec", "nohup", "timeout", "watch", "nice"}
DELETE_VERBS = {"rm", "rmdir", "unlink", "shred"}
INLINE_SHELLS = {"sh", "bash", "zsh", "dash"}
VAR_ASSIGN = re.compile(r"^[A-Za-z_]\w*=.*")
XARGS_VALUE_FLAGS = {"-I", "-L", "-n", "-P", "-d", "-E", "-a", "-s", "-R"}
GIT_VALUE_FLAGS = {"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--config-env"}
UNKNOWN_BASE = "\0UNKNOWN"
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
    temp_dirs: tuple[str, ...] = ("/tmp",)  # allowed absolute temporary directory roots
    tmpdir: str = ""  # normalized absolute $TMPDIR (for resolving $TMPDIR in commands)
    home: str = ""  # normalized absolute $HOME (for resolving ~ in commands)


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


def _norm_abs(path: str) -> str:
    if not path or not path.startswith("/"):
        return ""
    norm = posixpath.normpath(path)
    return "/" + norm.lstrip("/") if norm.startswith("//") else norm


def _is_strictly_inside(path: str, root: str) -> bool:
    return bool(root) and path.startswith(root + "/")


def _find_matching_paren(text: str, open_idx: int) -> int:
    depth = 0
    quote = ""
    i = open_idx
    n = len(text)
    while i < n:
        ch = text[i]
        if quote == "'":
            if ch == "'":
                quote = ""
        elif quote == '"':
            if ch == "\\" and i + 1 < n:
                i += 2
                continue
            if ch == '"':
                quote = ""
        else:
            if ch == "\\" and i + 1 < n:
                i += 2
                continue
            if ch in ("'", '"'):
                quote = ch
            elif ch == "(":
                depth += 1
            elif ch == ")":
                depth -= 1
                if depth == 0:
                    return i
        i += 1
    return n


def _split_shell_commands(command: str) -> list[tuple[str, bool]]:
    """Split a shell string into (segment, in_subshell) pairs, tracking quotes and () / $() nesting."""
    segments: list[tuple[str, bool]] = []
    buf: list[str] = []
    depth = 0
    quote = ""
    i = 0
    n = len(command)

    def flush(in_sub: bool) -> None:
        text = "".join(buf).strip()
        buf.clear()
        if text:
            segments.append((text, in_sub))

    while i < n:
        ch = command[i]
        if quote == "'":
            buf.append(ch)
            if ch == "'":
                quote = ""
            i += 1
            continue
        if quote == '"':
            if ch == "\\" and i + 1 < n:
                buf.append(ch)
                buf.append(command[i + 1])
                i += 2
                continue
            if ch == "$" and i + 1 < n and command[i + 1] == "(":
                end = _find_matching_paren(command, i + 1)
                inner = command[i + 2 : end]
                segments.extend((seg, True) for seg, _ in _split_shell_commands(inner))
                buf.append(command[i : end + 1])
                i = end + 1
                continue
            buf.append(ch)
            if ch == '"':
                quote = ""
            i += 1
            continue
        if ch == "\\" and i + 1 < n:
            buf.append(ch)
            buf.append(command[i + 1])
            i += 2
            continue
        if ch in ("'", '"'):
            quote = ch
            buf.append(ch)
            i += 1
            continue
        if ch == "$" and i + 1 < n and command[i + 1] == "(":
            end = _find_matching_paren(command, i + 1)
            inner = command[i + 2 : end]
            segments.extend((seg, True) for seg, _ in _split_shell_commands(inner))
            buf.append(command[i : end + 1])
            i = end + 1
            continue
        if ch == "(":
            flush(depth > 0)
            depth += 1
            i += 1
            continue
        if ch == ")":
            flush(depth > 0)
            depth = max(0, depth - 1)
            i += 1
            continue
        if ch in (";", "\n"):
            flush(depth > 0)
            i += 1
            continue
        if ch in ("&", "|"):
            if i + 1 < n and command[i + 1] == ch:
                flush(depth > 0)
                i += 2
                continue
            if ch == "|":
                flush(depth > 0)
                i += 1
                continue
        buf.append(ch)
        i += 1
    flush(depth > 0)
    return segments


def _expand_target(raw: str, call: Call) -> str | None:
    """Expand ~ and leading $TMPDIR / ${TMPDIR}; return None if any unresolvable expansion remains."""
    home_norm = _norm_abs(call.home)
    tmpdir_norm = _norm_abs(call.tmpdir)
    text = raw
    if text == "~" or text.startswith("~/"):
        if not home_norm:
            return None
        text = home_norm + text[1:]
    elif text.startswith("~"):
        return None
    for prefix in ("$TMPDIR", "${TMPDIR}"):
        if text == prefix or text.startswith(prefix + "/"):
            if not tmpdir_norm or tmpdir_norm == "/":
                return None
            text = tmpdir_norm + text[len(prefix) :]
            break
    if "$" in text or "`" in text:
        return None
    return text


def _classify_delete_target(raw: str, base: str, call: Call, *, allow_cwd_root: bool) -> str:
    """Return a deny reason if deleting `raw` leaves cwd / temp_dirs, else ''."""
    outside = (
        f"Deletion outside the project directory or temporary folders is not allowed ({raw}). "
        "Give the delete command to the user to run manually."
    )
    temp_root_msg = (
        f"Deleting or globbing a temporary directory root is not allowed ({raw}). "
        "Delete only specific paths this session created, or give the command to the user to run manually."
    )
    cwd_norm = _norm_abs(call.cwd)
    if not cwd_norm or cwd_norm == "/":
        return outside
    temp_roots = tuple(t for t in (_norm_abs(p) for p in call.temp_dirs) if t and t != "/")
    home_norm = _norm_abs(call.home)
    expanded = _expand_target(raw, call)
    if expanded is None or not expanded:
        return outside
    if expanded.startswith("/"):
        full = expanded
    else:
        if base == UNKNOWN_BASE or not base.startswith("/"):
            return outside
        full = f"{base}/{expanded}"
    norm = _norm_abs(full)
    if not norm:
        return outside
    has_glob = any(ch in norm for ch in "*?[")
    if has_glob:
        parts = [p for p in norm.split("/") if p]
        prefix_parts: list[str] = []
        for part in parts:
            if any(ch in part for ch in "*?["):
                break
            prefix_parts.append(part)
        fixed_prefix = "/" + "/".join(prefix_parts) if prefix_parts else "/"
        if fixed_prefix in temp_roots:
            return temp_root_msg
        if fixed_prefix == "/" or (home_norm and fixed_prefix == home_norm):
            return outside
        if fixed_prefix == cwd_norm or _is_strictly_inside(fixed_prefix, cwd_norm):
            return ""
        if any(_is_strictly_inside(fixed_prefix, t) for t in temp_roots):
            return ""
        return outside
    if norm in temp_roots:
        return temp_root_msg
    if norm == "/" or (home_norm and norm == home_norm):
        return outside
    if _is_strictly_inside(norm, cwd_norm) or (allow_cwd_root and norm == cwd_norm):
        return ""
    if any(_is_strictly_inside(norm, t) for t in temp_roots):
        return ""
    return outside


def _strip_redirections(tokens: list[str]) -> list[str]:
    cleaned: list[str] = []
    skip_next = False
    for tok in tokens:
        if skip_next:
            skip_next = False
            continue
        if REDIRECT.match(tok):
            if tok in ("<", ">", ">>", "&>", "1>", "2>", "2>>", "1>>"):
                skip_next = True
            continue
        cleaned.append(tok)
    return cleaned


def _positional_operands(tokens: list[str]) -> list[str]:
    operands: list[str] = []
    after_dd = False
    for tok in _strip_redirections(tokens):
        if after_dd:
            operands.append(tok)
        elif tok == "--":
            after_dd = True
        elif not tok.startswith("-") or tok == "-":
            operands.append(tok)
    return operands


def _delete_violation_in_script(command: str, call: Call, initial_base: str) -> str:
    base = initial_base
    for seg, in_subshell in _split_shell_commands(command):
        try:
            tokens = shlex.split(seg)
        except ValueError:
            if re.search(r"\b(rm|rmdir|unlink|shred)\b|\bfind\b.*-delete\b|\bgit\s+(rm|clean)\b", seg):
                return (
                    "Deletion outside the project directory or temporary folders is not allowed "
                    "(unparseable delete command). Give the delete command to the user to run manually."
                )
            continue
        idx = 0
        while idx < len(tokens) and VAR_ASSIGN.match(tokens[idx]):
            idx += 1
        while idx < len(tokens):
            name = Path(tokens[idx]).name
            if name not in DELETE_WRAPPERS:
                break
            idx += 1
            while idx < len(tokens) and (tokens[idx].startswith("-") or VAR_ASSIGN.match(tokens[idx])):
                if (
                    name in ("sudo", "timeout", "nice", "watch")
                    and tokens[idx] in ("-u", "-g", "-n", "-s", "-k", "--interval")
                    and idx + 1 < len(tokens)
                ):
                    idx += 2
                    continue
                idx += 1
            if name == "timeout" and idx < len(tokens):
                idx += 1  # skip positional duration argument
        if idx >= len(tokens):
            continue
        cmd = Path(tokens[idx]).name
        rest = tokens[idx + 1 :]

        if cmd in ("pushd", "popd"):
            base = UNKNOWN_BASE
            continue
        if cmd == "cd":
            args = _positional_operands(rest)
            if in_subshell or len(args) != 1 or args[0] == "-" or base == UNKNOWN_BASE:
                base = UNKNOWN_BASE
                continue
            expanded = _expand_target(args[0], call)
            if expanded is None:
                base = UNKNOWN_BASE
            else:
                base = _norm_abs(expanded if expanded.startswith("/") else f"{base}/{expanded}") or UNKNOWN_BASE
            continue

        if cmd in INLINE_SHELLS:
            for i, tok in enumerate(rest):
                if tok == "--":
                    break
                if (
                    tok == "-c" or (tok.startswith("-") and not tok.startswith("--") and "c" in tok[1:])
                ) and i + 1 < len(rest):
                    reason = _delete_violation_in_script(rest[i + 1], call, base)
                    if reason:
                        return reason
                    break
            continue

        if cmd == "xargs":
            j = 0
            while j < len(rest):
                tok = rest[j]
                if tok == "--":
                    j += 1
                    break
                if tok in XARGS_VALUE_FLAGS:
                    j += 2
                    continue
                if tok.startswith("-"):
                    j += 1
                    continue
                break
            if j < len(rest) and Path(rest[j]).name in DELETE_VERBS:
                return (
                    f"Deletion outside the project directory or temporary folders is not allowed (xargs {rest[j]}). "
                    "Give the delete command to the user to run manually."
                )
            continue

        if cmd in DELETE_VERBS:
            for target in _positional_operands(rest):
                reason = _classify_delete_target(target, base, call, allow_cwd_root=False)
                if reason:
                    return reason
            continue

        if cmd == "find":
            deletes = "-delete" in rest
            if not deletes:
                for i, tok in enumerate(rest):
                    if tok in ("-exec", "-execdir"):
                        k = i + 1
                        while k < len(rest) and Path(rest[k]).name in DELETE_WRAPPERS:
                            k += 1
                        if k < len(rest) and Path(rest[k]).name in DELETE_VERBS:
                            deletes = True
                            break
            if deletes:
                roots: list[str] = []
                j = 0
                while j < len(rest) and rest[j] in ("-H", "-L", "-P"):
                    j += 1
                while j < len(rest) and not rest[j].startswith("-") and rest[j] not in ("(", ")", "!", ","):
                    roots.append(rest[j])
                    j += 1
                for root in roots or ["."]:
                    reason = _classify_delete_target(root, base, call, allow_cwd_root=True)
                    if reason:
                        return reason
            continue

        if cmd == "git":
            git_dir = base
            j = 0
            while j < len(rest):
                tok = rest[j]
                if tok == "-C" and j + 1 < len(rest):
                    if git_dir != UNKNOWN_BASE:
                        expanded = _expand_target(rest[j + 1], call)
                        if expanded is None:
                            git_dir = UNKNOWN_BASE
                        else:
                            git_dir = (
                                _norm_abs(expanded if expanded.startswith("/") else f"{git_dir}/{expanded}")
                                or UNKNOWN_BASE
                            )
                    j += 2
                    continue
                if tok in GIT_VALUE_FLAGS and j + 1 < len(rest):
                    j += 2
                    continue
                if tok.startswith("-"):
                    j += 1
                    continue
                break
            if j >= len(rest):
                continue
            sub = rest[j]
            sub_args = rest[j + 1 :]
            if sub == "rm":
                for target in _positional_operands(sub_args):
                    reason = _classify_delete_target(target, git_dir, call, allow_cwd_root=False)
                    if reason:
                        return reason
            elif sub == "clean":
                dry = any(
                    t in ("-n", "--dry-run") or (t.startswith("-") and not t.startswith("--") and "n" in t[1:])
                    for t in sub_args
                )
                force = any(
                    t == "--force" or (t.startswith("-") and not t.startswith("--") and "f" in t[1:]) for t in sub_args
                )
                if force and not dry:
                    targets = _positional_operands(sub_args) or ["."]
                    for target in targets:
                        reason = _classify_delete_target(target, git_dir, call, allow_cwd_root=True)
                        if reason:
                            return reason
    return ""


def delete_violation(command: str, call: Call) -> str:
    """Deny reason if a shell command deletes outside cwd or temp_dirs, else ''."""
    cleaned = HEREDOC_BODY.sub("", command)
    base = _norm_abs(call.cwd) or UNKNOWN_BASE
    return _delete_violation_in_script(cleaned, call, base)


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
        del_reason = delete_violation(command, call)
        if del_reason:
            return "deny", del_reason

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
