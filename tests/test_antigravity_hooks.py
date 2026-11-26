"""Antigravity hook scripts: pipe hook JSON in, check the decision JSON on stdout and the hooks.json shape."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

GENERATED = Path(__file__).resolve().parents[1] / "adapters/antigravity/generated"
GUARD = GENERATED / "platform-std/scripts/antigravity_guard.py"
SESSION = GENERATED / "platform-std/scripts/antigravity_session_start.py"
FILE_TOOL_KEYS = [
    ("read_file", "Path"),
    ("write_file", "Path"),
    ("edit_file", "Path"),
    ("write_to_file", "TargetFile"),
    ("replace_file_content", "TargetFile"),
    ("multi_replace_file_content", "TargetFile"),
    ("view_file", "AbsolutePath"),
    ("list_dir", "DirectoryPath"),
    ("find_by_name", "SearchDirectory"),
    ("grep_search", "SearchPath"),
]
FILE_TOOLS = [tool for tool, _ in FILE_TOOL_KEYS]
BROWSER_AND_MCP_MATCHERS = ["open_browser_url", "browser_.*", "call_mcp_tool", "mcp_.*"]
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
        ("rm -rf /etc/hosts", "outside the project directory"),
        ("rm -rf /tmp/*", "temporary directory root"),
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
    assert guard("run_command", {"CommandLine": "rm -rf /tmp/my-run", "Cwd": "/tmp"}) == {"decision": "allow"}
    assert guard("run_command", {"CommandLine": "rm -f build.log"}, workspace="/home/u/repo") == {"decision": "allow"}
    assert guard("run_command", {"CommandLine": 'git commit -m "AI-ed: mention .substitute"', "Cwd": "/tmp"}) == {
        "decision": "allow"
    }
    assert guard(
        "run_command",
        {
            "CommandLine": (
                "uv run --with playwright python -c '\n"
                "from playwright.sync_api import sync_playwright\n"
                "with sync_playwright() as p:\n"
                '    b = p.chromium.connect_over_cdp("http://127.0.0.1:9222")\n'
                "'"
            ),
            "Cwd": "/tmp",
        },
    ) == {"decision": "allow"}
    assert guard("view_file", {"AbsolutePath": "/home/u/repo/main.go"}) == {"decision": "allow"}
    assert guard("read_file", {"Path": "/home/u/repo/main.go"}) == {"decision": "allow"}
    assert guard("write_file", {"Path": "/tmp/notes.md", "Content": "/mnt/c/example\ninfra/.substitute"}) == {
        "decision": "allow"
    }
    assert guard(
        "edit_file",
        {"Path": "/home/u/repo/guard.py", "Target": "/mnt/c", "Replacement": "repo/.substitute"},
    ) == {"decision": "allow"}


@pytest.mark.parametrize("args", [{}, {"CommandLine": 5}, {"Cwd": "/tmp"}, {"CommandLine": ["ls"]}])
def test_run_command_without_command_string_denies(args: dict) -> None:
    out = guard("run_command", args)
    assert out["decision"] == "deny"
    assert "without a command" in out["reason"]


@pytest.mark.parametrize(("tool", "key"), FILE_TOOL_KEYS)
def test_host_mount_paths_denied_for_file_tools(tool: str, key: str) -> None:
    out = guard(tool, {key: "/mnt/c/x"})
    assert out["decision"] == "deny"
    assert "/mnt/" in out["reason"]


def test_run_command_cwd_under_mnt_denied() -> None:
    out = guard("run_command", {"CommandLine": "ls", "Cwd": "/mnt/c"})
    assert out["decision"] == "deny"
    assert "/mnt/" in out["reason"]


@pytest.mark.parametrize(("tool", "key"), FILE_TOOL_KEYS)
def test_substitute_file_denied(tool: str, key: str) -> None:
    assert guard(tool, {key: "/repo/infra/.substitute"})["decision"] == "deny"


@pytest.mark.parametrize(
    ("tool", "args", "needle"),
    [
        ("open_browser_url", {"Url": "file:///mnt/c/secret.txt"}, "/mnt/"),
        ("open_browser_url", {"Url": "file:////mnt/c/secret.txt"}, "/mnt/"),
        ("browser_navigate", {"url": "file://localhost/mnt/c/secret.txt"}, "/mnt/"),
        ("browser_navigate", {"url": "file://localhost//mnt/c/secret.txt"}, "/mnt/"),
        ("browser_navigate", {"url": "file://mnt/c/secret.txt"}, "/mnt/"),
        ("open_browser_url", {"targetUrl": "file:///tmp/../mnt/c/secret.txt"}, "/mnt/"),
        ("mcp_chrome_devtools_navigate_page", {"url": "file:///%6dnt/c/secret.txt"}, "/mnt/"),
        ("open_browser_url", {"url": "file:///repo/infra/%2esubstitute?q=1#f"}, ".substitute"),
        ("call_mcp_tool", {"ServerName": "chrome", "Arguments": {"url": "file:///mnt/c/x"}}, "/mnt/"),
        (
            "call_mcp_tool",
            {"ServerName": "chrome", "Arguments": '{"url": "file:///repo/infra/.substitute"}'},
            ".substitute",
        ),
        ("call_mcp_tool", {"ServerName": "chrome", "Arguments": "{bad json"}, "not valid JSON"),
        ("call_mcp_tool", {"ServerName": "chrome", "Arguments": '["file:///mnt/c/x"]'}, "JSON object"),
        ("call_mcp_tool", {"ServerName": "chrome", "Arguments": ["file:///mnt/c/x"]}, "JSON object"),
    ],
)
def test_browser_and_mcp_file_urls_denied(tool: str, args: dict, needle: str) -> None:
    out = guard(tool, args)
    assert out["decision"] == "deny"
    assert needle in out["reason"]


@pytest.mark.parametrize(
    ("tool", "args"),
    [
        ("open_browser_url", {"Url": "https://example.com"}),
        ("mcp_chrome_devtools_navigate_page", {"url": "http://127.0.0.1:8080/healthz"}),
        ("call_mcp_tool", {"ServerName": "chrome", "Arguments": '{"url": "http://localhost:3000"}'}),
        ("call_mcp_tool", {"ServerName": "chrome", "Arguments": {"url": "https://example.com"}}),
    ],
)
def test_browser_and_mcp_http_urls_allowed(tool: str, args: dict) -> None:
    assert guard(tool, args) == {"decision": "allow"}


def test_push_rules_use_first_workspace(tmp_path: Path) -> None:
    subprocess.run(["git", "-C", str(tmp_path), "init", "-q", "-b", "feature"], check=True, capture_output=True)
    out = guard("run_command", {"CommandLine": "git push origin"}, workspace=str(tmp_path))
    assert out["decision"] == "deny"
    assert 'start with "ai/"' in out["reason"]


@pytest.mark.parametrize(
    "stdin",
    [
        "",
        "not json",
        "[]",
        "null",
        "{}",
        '{"toolCall": []}',
        '{"toolCall": {"name": "run_command", "args": "ls"}}',
        '{"toolCall": {"name": "read_file", "args": null}}',
    ],
)
def test_malformed_input_denies(stdin: str) -> None:
    result = run(GUARD, stdin)
    assert result.returncode == 0
    assert json.loads(result.stdout)["decision"] == "deny"


def test_hooks_json_shape() -> None:
    hooks = json.loads((GENERATED / "hooks.json").read_text(encoding="utf-8"))
    pre = [entry for group in hooks.values() for entry in group.get("PreToolUse", [])]
    assert sorted(e["matcher"] for e in pre) == sorted(["run_command", *FILE_TOOLS, *BROWSER_AND_MCP_MATCHERS])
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
    (context_repo / "context/myproj.md").write_text(
        "# myproj\n## Session summary\nhello context\n## Gotchas\nfull history\n", encoding="utf-8"
    )
    event = json.dumps({"workspacePaths": [str(project)], "conversationId": "c"})
    result = run(SESSION, event, "--context-repo", str(context_repo))
    assert result.returncode == 0
    (step,) = json.loads(result.stdout)["injectSteps"]
    text = step["systemMessage"]["systemMessage"]
    assert "hello context" in text
    assert "full history" not in text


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
