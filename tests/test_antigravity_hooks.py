"""Antigravity hook scripts: pipe hook JSON in, check the decision JSON on stdout and the hooks.json shape."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

GENERATED = Path(__file__).resolve().parents[1] / "adapters/antigravity/generated"
GUARD = GENERATED / "platform-std/scripts/antigravity_guard.py"
SESSION = GENERATED / "platform-std/scripts/antigravity_session_start.py"
FILE_TOOLS = [
    "write_to_file",
    "replace_file_content",
    "multi_replace_file_content",
    "view_file",
    "list_dir",
    "find_by_name",
    "grep_search",
]
MERGE = "glab mr " + "merge 4"


def run(script: Path, stdin: str, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-B", str(script), *args], input=stdin, capture_output=True, text=True, check=False
    )


def guard(name: str, args: object, workspace: str = "/tmp") -> dict:
    event = {
        "toolCall": {"name": name, "args": args},
        "stepIdx": 1,
        "conversationId": "c",
        "workspacePaths": [workspace],
    }
    result = run(GUARD, json.dumps(event))
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout)


@pytest.mark.parametrize(
    ("command", "needle"),
    [
        ("git commit -m fix", "AI-ed: "),
        ("ls /mnt/c", "/mnt/"),
        (MERGE, "Merging"),
        ("git push origin main", "main/master"),
        ("pio run -t upload", "only available in Claude Code"),
    ],
)
def test_run_command_denies(command: str, needle: str) -> None:
    out = guard("run_command", {"CommandLine": command, "Cwd": "/tmp"})
    assert out["decision"] == "deny"
    assert needle in out["reason"]


@pytest.mark.parametrize("key", ["CommandLine", "command", "commandLine"])
def test_command_key_variants(key: str) -> None:
    assert guard("run_command", {key: "git commit -m fix"})["decision"] == "deny"
    assert guard("run_command", {key: "ls"}) == {"decision": "allow"}


@pytest.mark.parametrize("command", ["setup.exe", "powershell -c dir"])
def test_windows_host_asks(command: str) -> None:
    out = guard("run_command", {"CommandLine": command})
    assert out["decision"] == "ask"
    assert "Windows host" in out["reason"]


def test_allows() -> None:
    assert guard("run_command", {"CommandLine": "ls", "Cwd": "/tmp"}) == {"decision": "allow"}
    assert guard("run_command", {"CommandLine": 'git commit -m "AI-ed: x"'}) == {"decision": "allow"}
    assert guard("view_file", {"AbsolutePath": "/home/u/repo/main.go"}) == {"decision": "allow"}


@pytest.mark.parametrize("args", [{}, {"CommandLine": 5}, {"Cwd": "/tmp"}, {"CommandLine": ["ls"]}])
def test_run_command_without_command_string_denies(args: dict) -> None:
    out = guard("run_command", args)
    assert out["decision"] == "deny"
    assert "without a command" in out["reason"]


@pytest.mark.parametrize("tool", FILE_TOOLS)
def test_host_mount_paths_denied_for_file_tools(tool: str) -> None:
    out = guard(tool, {"TargetFile": "/mnt/c/x", "AbsolutePath": "/mnt/c/x", "SearchPath": "/mnt/c"})
    assert out["decision"] == "deny"
    assert "/mnt/" in out["reason"]


def test_substitute_file_denied() -> None:
    assert guard("view_file", {"AbsolutePath": "/repo/infra/.substitute"})["decision"] == "deny"


def test_push_rules_use_first_workspace(tmp_path: Path) -> None:
    subprocess.run(["git", "-C", str(tmp_path), "init", "-q", "-b", "feature"], check=True, capture_output=True)
    out = guard("run_command", {"CommandLine": "git push origin"}, workspace=str(tmp_path))
    assert out["decision"] == "deny"
    assert 'start with "ai/"' in out["reason"]


@pytest.mark.parametrize(
    "stdin",
    ["", "not json", "[]", "null", "{}", '{"toolCall": []}', '{"toolCall": {"name": "run_command", "args": "ls"}}'],
)
def test_malformed_input_denies(stdin: str) -> None:
    result = run(GUARD, stdin)
    assert result.returncode == 0
    assert json.loads(result.stdout)["decision"] == "deny"


def test_hooks_json_shape() -> None:
    hooks = json.loads((GENERATED / "hooks.json").read_text(encoding="utf-8"))
    pre = [entry for group in hooks.values() for entry in group.get("PreToolUse", [])]
    assert sorted(e["matcher"] for e in pre) == sorted(["run_command", *FILE_TOOLS])
    for entry in pre:
        (handler,) = entry["hooks"]
        assert handler == {
            "type": "command",
            "command": 'python3 -B "{{AGY_HOME}}/platform-std/scripts/antigravity_guard.py"',
            "timeout": 10,
        }
    (start,) = [e for group in hooks.values() for e in group.get("SessionStart", [])]
    assert start["command"] == (
        'python3 -B "{{AGY_HOME}}/platform-std/scripts/antigravity_session_start.py" --context-repo "{{CONTEXT_REPO}}"'
    )


@pytest.fixture
def context_repo(tmp_path: Path) -> Path:
    repo = tmp_path / "ctx"
    (repo / "context").mkdir(parents=True)
    subprocess.run(["git", "-C", str(repo), "init", "-q", "-b", "main"], check=True, capture_output=True)
    return repo


def test_session_start_injects_saved_context(tmp_path: Path, context_repo: Path) -> None:
    project = tmp_path / "myproj"
    project.mkdir()
    (context_repo / "context/myproj.md").write_text("# myproj\nhello context\n", encoding="utf-8")
    event = json.dumps({"workspacePaths": [str(project)], "conversationId": "c"})
    result = run(SESSION, event, "--context-repo", str(context_repo))
    assert result.returncode == 0
    (step,) = json.loads(result.stdout)["injectSteps"]
    assert "hello context" in step["systemMessage"]["systemMessage"]


def test_session_start_without_context_injects_nothing(tmp_path: Path, context_repo: Path) -> None:
    project = tmp_path / "nothing"
    project.mkdir()
    result = run(SESSION, json.dumps({"workspacePaths": [str(project)]}), "--context-repo", str(context_repo))
    assert (result.returncode, json.loads(result.stdout)) == (0, {"injectSteps": []})


@pytest.mark.parametrize(
    ("stdin", "args"),
    [
        ("not json", ["--context-repo", "/nonexistent"]),
        ("[]", ["--context-repo", "/tmp"]),
        ("{}", []),
        ("{}", ["--context-repo", "{{CONTEXT_REPO}}"]),
    ],
)
def test_session_start_errors_give_empty_steps(stdin: str, args: list[str]) -> None:
    result = run(SESSION, stdin, *args)
    assert (result.returncode, json.loads(result.stdout)) == (0, {"injectSteps": []})
