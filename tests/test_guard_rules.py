"""guard_rules.check(): one table case per rule, independent of any tool's hook format."""

import subprocess
import sys
from pathlib import Path

import pytest

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "core/scripts"))

from guard_rules import Call, check  # noqa: E402

LOCKED = "Board control isn't started"
UNSUPPORTED = "Board control is only available in Claude Code (platform-std:esp-board)"


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    def git(*args: str) -> None:
        subprocess.run(["git", "-C", str(tmp_path), *args], check=True, capture_output=True)

    git("init", "-q", "-b", "main")
    git("-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-q", "--allow-empty", "-m", "init")
    git("checkout", "-q", "-b", "ai/topic")
    return tmp_path


def shell(command: str, cwd: Path | str = "", **kwargs: object) -> tuple[str, str]:
    return check(Call("shell", command=command, cwd=str(cwd), **kwargs))  # type: ignore[arg-type]


@pytest.mark.parametrize(
    ("call", "decision", "needle"),
    [
        (Call("shell", command="ls /mnt/c"), "deny", "/mnt/"),
        (Call("shell", command="cat '/mnt/c/x'"), "deny", "/mnt/"),
        (Call("read", paths=("/mnt/c/x",)), "deny", "/mnt/"),
        (Call("write", paths=("/mnt",)), "deny", "/mnt/"),
        (Call("write", paths=("/home/u/.substitute",)), "deny", ".substitute"),
        (Call("shell", command="cat infra/.substitute"), "deny", ".substitute"),
        (Call("shell", command="git push origin main"), "deny", "main/master"),
        (Call("shell", command="git push origin HEAD:master"), "deny", "main/master"),
        (Call("shell", command="git push origin feature"), "deny", 'start with "ai/"'),
        (Call("shell", command="git push -o merge_request.create origin ai/x"), "deny", "title"),
        (Call("shell", command="git push -o merge_request.title=nope origin ai/x"), "deny", "MR titles"),
        (Call("shell", command="kubectl apply -f x.yaml"), "deny", "kubectl apply"),
        (Call("shell", command="helm install x y"), "deny", "helm install"),
        (Call("shell", command="glab mr create --title nope"), "deny", "MR titles"),
        (Call("shell", command="glab mr merge 3"), "deny", "Merging"),
        (Call("shell", command="git commit -m fix"), "deny", "AI-ed: "),
    ],
)
def test_deny_rules(call: Call, decision: str, needle: str) -> None:
    got, reason = check(call)
    assert got == decision
    assert needle in reason


@pytest.mark.parametrize(
    "command",
    [
        "ls",
        "git status",
        'git commit -m "AI-ed: fix"',
        "git commit --amend --no-edit",
        'git commit -m "AI-ed: x /mnt/c is fine in a message"',
        "kubectl get pods",
        "kubectl config view",
        "helm template x y",
        "grep -r foo --exclude=.substitute .",
        'glab mr create --title "AI-ed: x"',
        "git push origin v1.0.0:refs/tags/v1.0.0",
    ],
)
def test_allowed(command: str, tmp_path: Path) -> None:
    assert shell(command, tmp_path) == ("allow", "")


def test_push_current_branch_rules(repo: Path) -> None:
    assert shell("git push origin", repo) == ("allow", "")
    subprocess.run(["git", "-C", str(repo), "checkout", "-q", "main"], check=True, capture_output=True)
    assert shell("git push origin", repo)[0] == "deny"
    assert shell("git push origin HEAD", repo)[0] == "deny"


def test_push_dash_c_as_last_token_does_not_raise(repo: Path) -> None:
    assert shell("git push -C", repo)[0] in ("allow", "deny")


@pytest.mark.parametrize("trusted", [True, None])
def test_trusted_host_no_ask(trusted: bool | None) -> None:
    assert check(Call("write", paths=("a.txt",), trusted_host=trusted)) == ("allow", "")
    assert check(Call("shell", command="ls", trusted_host=trusted)) == ("allow", "")


@pytest.mark.parametrize("kind", ["shell", "write"])
def test_untrusted_host_asks_for_changes(kind: str) -> None:
    got, reason = check(Call(kind, command="ls" if kind == "shell" else "", trusted_host=False))
    assert got == "ask"
    assert "trusted" in reason


@pytest.mark.parametrize("kind", ["read", "other"])
def test_untrusted_host_ignores_reads(kind: str) -> None:
    assert check(Call(kind, trusted_host=False)) == ("allow", "")


def test_deny_beats_untrusted_ask() -> None:
    assert check(Call("shell", command="ls /mnt/c", trusted_host=False))[0] == "deny"


@pytest.mark.parametrize("command", ["pio run -t upload", "pio device monitor", "esptool.py flash_id", "usbipd list"])
def test_board_states(command: str) -> None:
    assert shell(command, board="locked")[0] == "deny"
    assert LOCKED in shell(command, board="locked")[1]
    assert shell(command, board="unsupported") == ("deny", UNSUPPORTED)
    assert shell(command) == ("deny", UNSUPPORTED)  # default board is "unsupported"
    assert shell(command, board="unlocked") == ("allow", "")


def test_board_command_without_device_is_not_blocked() -> None:
    assert shell("pio run", board="locked") == ("allow", "")


def test_untrusted_host_ask_comes_before_board_deny() -> None:
    assert shell("usbipd list", trusted_host=False, board="locked")[0] == "ask"


def test_usbipd_exe_is_board_control_when_unlocked() -> None:
    assert shell("usbipd.exe list", board="unlocked") == ("allow", "")
    assert shell("usbipd.exe list", board="locked")[0] == "deny"


@pytest.mark.parametrize("command", ["foo.exe", "powershell -c x", "pwsh", "cmd /c dir"])
def test_windows_host_asks(command: str) -> None:
    got, reason = shell(command)
    assert got == "ask"
    assert "Windows host" in reason


def test_command_is_ignored_for_non_shell_calls() -> None:
    assert check(Call("read", command="git push origin main")) == ("allow", "")


def test_check_never_raises() -> None:
    bad = Call("shell", command=None, paths=(None,))  # type: ignore[arg-type]
    decision, reason = check(bad)
    assert decision == "deny"
    assert reason
