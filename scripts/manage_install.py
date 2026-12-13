"""Manage Codex guidance and remove user-scoped agentic-config installations."""

import fcntl
import json
import os
import re
import shutil
import stat
import subprocess
import sys
from contextlib import contextmanager
from pathlib import Path
from tempfile import NamedTemporaryFile

BEGIN = b"<!-- agentic-config:begin -->"
BEGIN_AFTER_NEWLINE = b"<!-- agentic-config:begin added-newline -->"
END = b"<!-- agentic-config:end -->"
MANAGED = re.compile(
    rb"^(?P<begin><!-- agentic-config:begin(?: added-newline)? -->)\r?\n"
    rb".*?^<!-- agentic-config:end -->(?:\r?\n|\Z)",
    flags=re.M | re.S,
)
CODEX_FILES = ("AGENTS.override.md", "AGENTS.md")
AGY_HOOKS = {"platform-std-guard", "platform-std-session-start"}


def user_home(variable: str, default: str) -> Path:
    return Path(os.environ.get(variable) or Path.home() / default).expanduser()


@contextmanager
def profile_lock(target: Path):
    fd = os.open(target, os.O_RDONLY | os.O_DIRECTORY)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        yield
    finally:
        os.close(fd)


def write_atomic(path: Path, data: bytes) -> None:
    mode = stat.S_IMODE(path.stat().st_mode) if path.is_file() and not path.is_symlink() else 0o644
    with NamedTemporaryFile(dir=path.parent, delete=False) as handle:
        pending = Path(handle.name)
        try:
            handle.write(data)
            handle.flush()
            os.chmod(pending, mode)
            os.replace(pending, path)
        finally:
            pending.unlink(missing_ok=True)


def change_codex_file(path: Path, source: Path, workflow: bytes | None) -> bool:
    if path.is_symlink():
        # Adopt the direct symlink recommended before Codex had an installer.
        if path.resolve() == source.resolve():
            if workflow is None:
                path.unlink()
                return True
            original = b""
        elif workflow is None:
            return False
        else:
            raise ValueError(f"{path} is a personal symlink. Install into a regular instructions file.")
    else:
        if path.resolve() == source.resolve():
            if workflow is None:
                return False
            raise ValueError(f"{path} is the source workflow. Choose a separate CODEX_HOME.")
        original = path.read_bytes() if path.exists() else b""

    match = MANAGED.search(original)
    starts = original.count(BEGIN) + original.count(BEGIN_AFTER_NEWLINE)
    ends = original.count(END)
    expected = int(match is not None)
    if starts != expected or ends != expected:
        raise ValueError(f"{path} has incomplete or duplicate agentic-config markers.")

    if match:
        start, end = match.span()
        begin = match["begin"]
        if workflow is None:
            suffix = original[end:]
            if begin == BEGIN_AFTER_NEWLINE and original[start - 1 : start] == b"\n" and not suffix:
                start -= 1
            updated = original[:start] + suffix
        else:
            updated = original[:start] + begin + b"\n" + workflow + b"\n" + END + b"\n" + original[end:]
    elif workflow is not None:
        extra = b"\n" if original and not original.endswith(b"\n") else b""
        begin = BEGIN_AFTER_NEWLINE if extra else BEGIN
        updated = original + extra + begin + b"\n" + workflow + b"\n" + END + b"\n"
    else:
        return False

    if updated == original:
        return False
    if updated:
        write_atomic(path, updated)
    else:
        path.unlink()
    return True


def manage_codex(action: str, repo: Path) -> None:
    target = user_home("CODEX_HOME", ".codex")
    source = repo / "AGENTS.md"
    if action == "install":
        target.mkdir(parents=True, exist_ok=True)
    elif not target.exists():
        print(f"codex: nothing to remove ({target})")
        return

    with profile_lock(target):
        if action == "install":
            override, normal = (target / name for name in CODEX_FILES)
            active = override if override.is_file() and override.read_bytes().strip() else normal
            reference = (
                f"For projects that use platform-std, apply `{repo / 'core/standards/core.md'}` and read applicable "
                f"standards in `{repo / 'core/standards'}/` (including `delivery.md` for GitLab MRs, versioning, and "
                "`CHANGELOG.md`). Resolve `{{STANDARDS}}` references against that directory."
            )
            workflow = source.read_bytes().rstrip(b"\n") + b"\n\n" + reference.encode()
            if any(marker in workflow for marker in (BEGIN, BEGIN_AFTER_NEWLINE, END)):
                raise ValueError(f"{source} contains reserved agentic-config markers.")
            changed = change_codex_file(active, source, workflow)
            print(f"codex: {'updated' if changed else 'unchanged'} {active}")
        else:
            removed = sum(change_codex_file(target / name, source, None) for name in CODEX_FILES)
            print(f"codex: removed guidance from {removed} file(s) ({target})")


def remove_antigravity_hooks(target: Path) -> int:
    path = target / "hooks.json"
    if not path.exists():
        return 0
    raw = path.read_bytes()
    try:
        hooks = json.loads(raw)
    except ValueError as exc:
        if not any(name.encode() in raw for name in AGY_HOOKS):
            return 0
        raise ValueError(f"{path} contains invalid JSON. Repair it before uninstalling.") from exc
    if not isinstance(hooks, dict) or not AGY_HOOKS.intersection(hooks):
        return 0
    if path.is_symlink():
        raise ValueError(f"{path} is a symlink. Remove the platform-std hooks from its target before uninstalling.")
    for name in AGY_HOOKS:
        hooks.pop(name, None)
    if hooks:
        write_atomic(path, (json.dumps(hooks, indent=2, ensure_ascii=False) + "\n").encode())
    else:
        path.unlink()
    return 1


def remove_kiro_default(target: Path) -> int:
    path = target / "settings/cli.json"
    if not path.is_file():
        return 0
    try:
        settings = json.loads(path.read_bytes())
    except ValueError:
        print(f"kiro: could not check chat.defaultAgent in {path}", file=sys.stderr)
        return 0
    key = "chat.defaultAgent"
    if not isinstance(settings, dict) or settings.get(key) != "platform-std-orchestrator":
        return 0
    if path.is_symlink() or path.parent.is_symlink():
        print(f"kiro: left {path} in place. Reset chat.defaultAgent with the Kiro CLI.", file=sys.stderr)
        return 0
    del settings[key]
    write_atomic(path, (json.dumps(settings, indent=2, ensure_ascii=False) + "\n").encode())
    return 1


def uninstall_files(tool: str) -> None:
    if tool == "kiro":
        target = user_home("KIRO_HOME", ".kiro")
        patterns = [("agents", "platform-std-*"), ("steering", "platform-std-*"), ("hooks", "platform-std*.json")]
        cleanup = remove_kiro_default
    else:
        target = user_home("AGY_HOME", ".gemini/config")
        patterns = [("agents", "platform-std-*"), ("rules", "platform-std-*")]
        cleanup = remove_antigravity_hooks

    if not target.exists():
        print(f"{tool}: nothing to remove ({target})")
        return
    with profile_lock(target):
        count = cleanup(target)
        for name, pattern in patterns:
            directory = target / name
            if directory.is_symlink():
                if any(directory.glob(pattern)):
                    print(f"{tool}: left files in symlinked directory {directory}", file=sys.stderr)
                continue
            for path in directory.glob(pattern):
                if path.is_file() or path.is_symlink():
                    path.unlink()
                    count += 1

        owned = target / "platform-std"
        if owned.is_symlink():
            print(f"{tool}: left symlink {owned} in place", file=sys.stderr)
        elif owned.is_dir():
            shutil.rmtree(owned)
            count += 1
    print(f"{tool}: cleaned {count} installed path(s) ({target})")


def claude_list(*args: str) -> list[dict]:
    result = subprocess.run(["claude", "plugin", *args, "--json"], check=True, stdout=subprocess.PIPE)
    data = json.loads(result.stdout)
    if not isinstance(data, list) or any(not isinstance(item, dict) for item in data):
        raise ValueError("Claude returned an unexpected plugin or marketplace list.")
    return data


def uninstall_claude() -> None:
    plugins = [item for item in claude_list("list") if str(item.get("id", "")).endswith("@agentic-config")]
    marketplace = any(item.get("name") == "agentic-config" for item in claude_list("marketplace", "list"))
    for plugin in plugins:
        if plugin.get("scope") == "user":
            subprocess.run(
                ["claude", "plugin", "uninstall", plugin["id"], "--scope", "user", "--keep-data"], check=True
            )
    if marketplace:
        if any(plugin.get("scope") != "user" for plugin in plugins):
            print("claude: kept the marketplace because agentic-config plugins are installed at other scopes")
        else:
            result = subprocess.run(
                ["claude", "plugin", "marketplace", "remove", "agentic-config", "--scope", "user", "--json"],
                capture_output=True,
                text=True,
            )
            if result.returncode:
                lines = result.stdout.splitlines()
                try:
                    detail = json.loads(lines[-1]) if lines else {}
                except ValueError:
                    detail = {}
                if isinstance(detail, dict) and detail.get("failureCode") == "not_configured":
                    print("claude: no user marketplace registration to remove")
                    return
                print(result.stderr.rstrip(), file=sys.stderr)
                result.check_returncode()
            print("claude: removed the user marketplace registration")
    elif not plugins:
        print("claude: nothing to remove")


def main() -> int:
    action, tool, repo = sys.argv[1:]
    try:
        if tool == "codex":
            manage_codex(action, Path(repo))
        elif tool == "claude":
            uninstall_claude()
        else:
            uninstall_files(tool)
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        print(f"{action}.sh: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
