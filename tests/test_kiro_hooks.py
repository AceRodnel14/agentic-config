"""Kiro hook scripts: pipe hook JSON in, check exit code, stderr/stdout and the hook file shape."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

GENERATED = Path(__file__).resolve().parents[1] / "adapters/kiro/generated"
GUARD = GENERATED / "platform-std/scripts/kiro_guard.py"
SESSION = GENERATED / "platform-std/scripts/kiro_session_start.py"


def run(script: Path, stdin: str, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-B", str(script), *args], input=stdin, capture_output=True, text=True, check=False
    )


def guard(tool_input: object, tool: str = "execute_bash", cwd: str = "/tmp") -> subprocess.CompletedProcess:
    return run(GUARD, json.dumps({"tool_name": tool, "tool_input": tool_input, "cwd": cwd, "session_id": "t"}))


@pytest.mark.parametrize(
    ("tool_input", "needle"),
    [
        ({"command": "git commit -m fix"}, "AI-ed: "),
        ({"command": "ls /mnt/c"}, "/mnt/"),
        ({"command": "glab mr merge 4"}, "Merging"),
        ({"command": "git push origin main"}, "main/master"),
        ({"command": "kubectl apply -f x.yaml"}, "kubectl apply"),
        ({"command": "pio run -t upload"}, "Board control is only available in Claude Code"),
        ({"command": "powershell -c dir"}, "Windows host"),  # rules say ask; Kiro has no ask, so deny
        ({"command": "setup.exe"}, "Windows host"),
        ({"command": ["ls"]}, "not a string"),
    ],
)
def test_shell_denies(tool_input: dict, needle: str) -> None:
    result = guard(tool_input)
    assert result.returncode == 2
    assert result.stderr.startswith("platform-std: ")
    assert needle in result.stderr
    assert result.stdout == ""


@pytest.mark.parametrize(
    ("tool_input", "tool"),
    [
        ({"path": "/mnt/c/x.txt", "text": "x"}, "fs_write"),
        ({"file_path": "/mnt/c/x.txt"}, "write"),
        ({"paths": ["/home/u/a", "/mnt/d/b"]}, "read_file"),
        ({"path": "/repo/infra/.substitute"}, "read"),
    ],
)
def test_path_denies(tool_input: dict, tool: str) -> None:
    result = guard(tool_input, tool)
    assert result.returncode == 2
    assert result.stderr.startswith("platform-std: ")


@pytest.mark.parametrize(
    "tool_input",
    [
        {"command": "ls"},
        {"command": 'git commit -m "AI-ed: fix"'},
        {"command": "kubectl get pods"},
    ],
)
def test_allows(tool_input: object) -> None:
    result = guard(tool_input)
    assert (result.returncode, result.stdout, result.stderr) == (0, "", "")


@pytest.mark.parametrize("tool_input", [{"path": "/home/u/repo/main.go"}, {}, None])
def test_allows_non_shell_tools_without_command(tool_input: object) -> None:
    result = guard(tool_input, "read_file")
    assert (result.returncode, result.stdout, result.stderr) == (0, "", "")


@pytest.mark.parametrize("stdin", ["", "not json", "[]", '"x"', "null"])
def test_malformed_stdin_blocks(stdin: str) -> None:
    result = run(GUARD, stdin)
    assert result.returncode == 2
    assert result.stderr.startswith("platform-std: ")


@pytest.mark.parametrize("tool", ["shell", "execute_bash", "execute_pwsh", "execute_cmd"])
@pytest.mark.parametrize("tool_input", [{}, {"cmd": "ls"}, None])
def test_shell_tool_without_command_blocks(tool: str, tool_input: object) -> None:
    result = guard(tool_input, tool)
    assert result.returncode == 2
    assert "without a command" in result.stderr


@pytest.mark.parametrize("tool_input", ["ls", ["ls"], 5])
def test_non_dict_tool_input_blocks(tool_input: object) -> None:
    result = guard(tool_input)
    assert result.returncode == 2
    assert "not an object" in result.stderr


def test_push_to_non_ai_branch_denied_in_cwd(tmp_path: Path) -> None:
    git = ["git", "-C", str(tmp_path)]
    subprocess.run([*git, "init", "-q", "-b", "feature"], check=True, capture_output=True)
    result = guard({"command": "git push origin"}, cwd=str(tmp_path))
    assert result.returncode == 2
    assert 'start with "ai/"' in result.stderr


def test_hook_file_shape() -> None:
    hooks = json.loads((GENERATED / "hooks/platform-std.json").read_text(encoding="utf-8"))
    assert hooks["version"] == "v1"
    by_trigger: dict[str, list[dict]] = {}
    for hook in hooks["hooks"]:
        by_trigger.setdefault(hook["trigger"], []).append(hook)
        assert hook["action"]["type"] == "command"
        assert hook["timeout"] == 10
    assert sorted(h["matcher"] for h in by_trigger["PreToolUse"]) == ["read", "shell", "write"]
    for hook in by_trigger["PreToolUse"]:
        assert hook["action"]["command"] == 'python3 -B "{{KIRO_HOME}}/platform-std/scripts/kiro_guard.py"'
    (start,) = by_trigger["SessionStart"]
    assert start["action"]["command"] == (
        'python3 -B "{{KIRO_HOME}}/platform-std/scripts/kiro_session_start.py" --context-repo "{{CONTEXT_REPO}}"'
    )


@pytest.fixture
def context_repo(tmp_path: Path) -> Path:
    repo = tmp_path / "ctx"
    (repo / "context").mkdir(parents=True)
    subprocess.run(["git", "-C", str(repo), "init", "-q", "-b", "main"], check=True, capture_output=True)
    return repo


def test_session_start_prints_saved_context(tmp_path: Path, context_repo: Path) -> None:
    project = tmp_path / "myproj"
    project.mkdir()
    note = context_repo / "context/myproj.md"
    note.write_text(
        "# myproj\n## Purpose\nhello context\n## How to build, test, run\npytest\n"
        "## Conventions\nstay in scope\n## Current work\nfull history\n",
        encoding="utf-8",
    )
    result = run(SESSION, json.dumps({"cwd": str(project)}), "--context-repo", str(context_repo))
    assert result.returncode == 0
    assert "Saved project context" in result.stdout
    assert "hello context" in result.stdout
    assert "pytest" in result.stdout and "stay in scope" in result.stdout
    assert "full history" not in result.stdout
    assert str(note) in result.stdout


def test_session_start_prefers_origin_main(tmp_path: Path, context_repo: Path) -> None:
    project = tmp_path / "myproj"
    project.mkdir()
    file = context_repo / "context/myproj.md"
    file.write_text("merged\n", encoding="utf-8")
    git = ["git", "-C", str(context_repo)]
    subprocess.run([*git, "add", "-A"], check=True, capture_output=True)
    subprocess.run(
        [*git, "-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-qm", "ctx"],
        check=True,
        capture_output=True,
    )
    subprocess.run([*git, "update-ref", "refs/remotes/origin/main", "HEAD"], check=True)
    file.write_text("stale checkout\n", encoding="utf-8")
    result = run(SESSION, json.dumps({"cwd": str(project)}), "--context-repo", str(context_repo))
    assert "merged" in result.stdout and "stale checkout" not in result.stdout


@pytest.mark.parametrize(
    ("stdin", "args"),
    [
        ("not json", ["--context-repo", "/nonexistent"]),
        ("{}", ["--context-repo", "/nonexistent"]),
        ('{"cwd": "/tmp"}', []),
        ('{"cwd": "/tmp"}', ["--context-repo", "{{CONTEXT_REPO}}"]),
        ("[]", ["--context-repo", "/tmp"]),
    ],
)
def test_session_start_never_fails_or_prints_on_error(stdin: str, args: list[str]) -> None:
    result = run(SESSION, stdin, *args)
    assert (result.returncode, result.stdout) == (0, "")


def test_kiro_guard_delete_boundary() -> None:
    deny = run(
        GUARD, json.dumps({"tool_name": "shell", "cwd": "/home/u/repo", "tool_input": {"command": "rm -rf /etc/x"}})
    )
    assert deny.returncode == 2
    assert "manually" in deny.stderr
    allow = run(
        GUARD, json.dumps({"tool_name": "shell", "cwd": "/home/u/repo", "tool_input": {"command": "rm -f a.tmp"}})
    )
    assert allow.returncode == 0
