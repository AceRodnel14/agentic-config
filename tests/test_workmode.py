"""Work mode: detection from known_marketplaces.json (fails closed) and what the hooks do in it."""

import json
import subprocess
import sys
from pathlib import Path

import pytest
from marketplace import make_config

SCRIPTS = Path(__file__).resolve().parents[1] / "plugins/platform-std/scripts"
PLUGIN_ROOT = SCRIPTS.parent
GITHUB_ORIGIN = "git@github.com:owner/agentic-config.git"


def run(script: str, event: dict, config: Path, **env: str) -> str:
    return subprocess.run(
        [sys.executable, str(SCRIPTS / script)],
        input=json.dumps(event),
        capture_output=True,
        text=True,
        env={"PATH": "/usr/bin:/bin", "CLAUDE_CONFIG_DIR": str(config), "AGENTIC_TRUSTED_HOST": "1", **env},
        check=True,
    ).stdout


def is_work(config: Path) -> bool:
    code = f"import sys; sys.path.insert(0, {str(SCRIPTS)!r}); from workmode import is_work_mode; print(is_work_mode())"
    out = subprocess.run(
        [sys.executable, "-c", code],
        capture_output=True,
        text=True,
        env={"PATH": "/usr/bin:/bin", "CLAUDE_CONFIG_DIR": str(config)},
        check=True,
    ).stdout.strip()
    return out == "True"


@pytest.mark.parametrize(
    ("origin", "source", "work"),
    [
        ("https://gitlab.example.invalid/x/agentic-config.git", None, False),
        (GITHUB_ORIGIN, None, True),
        ("https://github.com/x/agentic-config", None, True),
        (None, None, True),  # clone without origin
        ("https://gitlab.example.invalid/x/a.git", {"source": "github", "repo": "x/agentic-config"}, True),
        ("https://gitlab.example.invalid/x/a.git", {"source": "git", "url": "https://github.com/x/a.git"}, True),
        (
            "https://gitlab.example.invalid/x/a.git",
            {"source": "git", "url": "https://gitlab.example.invalid/x/a.git"},
            False,
        ),
    ],
)
def test_detection(tmp_path, origin, source, work):
    assert is_work(make_config(tmp_path, origin, source)) is work


def test_detection_fails_closed(tmp_path):
    assert is_work(tmp_path / "missing")
    (tmp_path / "plugins").mkdir()
    (tmp_path / "plugins/known_marketplaces.json").write_text("{not json")
    assert is_work(tmp_path)
    (tmp_path / "plugins/known_marketplaces.json").write_text(json.dumps({"other": {}}))
    assert is_work(tmp_path)
    (tmp_path / "plugins/known_marketplaces.json").write_text(
        json.dumps({"agentic-config": {"source": {"source": "directory", "path": str(tmp_path / "nope")}}})
    )
    assert is_work(tmp_path)


@pytest.fixture
def work(tmp_path) -> dict:
    config = make_config(tmp_path / "config", GITHUB_ORIGIN)
    repo = tmp_path / "agentic-config"
    (repo / "research").mkdir(parents=True)
    project = tmp_path / "workrepo"
    project.mkdir()
    return {"config": config, "repo": repo, "project": project}


def guard(work: dict, tool: str = "Bash", cwd: Path | None = None, **tool_input) -> str:
    event = {"tool_name": tool, "tool_input": tool_input, "cwd": str(cwd or work["project"]), "session_id": "t"}
    out = run("guard.py", event, work["config"], CLAUDE_PLUGIN_OPTION_CONTEXT_REPO_PATH=str(work["repo"]))
    return json.loads(out)["hookSpecificOutput"]["permissionDecision"] if out else "allow"


@pytest.mark.parametrize(
    "command",
    [
        'git commit -m "AI-ed: x"',
        "git -C repo commit -am x",
        "git add . && git commit -m x",
        "git push -u origin ai/x",
        "sudo git push",
        "git merge ai/x",
        "git rebase main",
        "git worktree add ../wt",
        "gh pr create --fill",
        'glab mr create --title "AI-ed: x"',
        "bb pr create",
        "curl -X POST https://api.bitbucket.org/2.0/repositories/w/r/pullrequests -d @pr.json",
        "curl -X POST https://bitbucket.example.invalid/rest/api/1.0/projects/P/repos/r/pull-requests",
        # review/qa bypasses
        "bash -c 'git push'",
        "sh -c \"git commit -m 'AI-ed: x'\"",
        "env bash -c 'git commit -m \"AI-ed: x\"'",
        "(git push)",
        "eval 'git push'",
        "find . -exec git push \\;",
        "git pull",
        "git send-email HEAD~1",
        "git -c user.name=x push",
        "gh -R a/b pr create",
        "bash -c 'gh pr create'",
        "gh api -X POST repos/a/b/pulls -f title=x",
    ],
)
def test_work_denies_git_and_prs(work, command):
    assert guard(work, command=command) == "deny"


@pytest.mark.parametrize(
    "command",
    ["git status", "git diff", "git log --oneline -5", "git worktree list", "gh pr view 1", "ls", "go test ./..."],
)
def test_work_allows_reading_and_editing(work, command):
    assert guard(work, command=command) == "allow"


def test_work_denies_writes_to_agentic_config(work):
    repo = work["repo"]
    assert guard(work, "Write", file_path=str(repo / "context/x.md"), content="x") == "deny"
    assert guard(work, "Edit", file_path=str(repo / "research/n.md"), old_string="a", new_string="b") == "deny"
    assert guard(work, command=f"echo x > {repo}/research/n.md") == "deny"
    assert guard(work, command=f"cp a {repo}/context/") == "deny"
    assert guard(work, command="touch research/n.md", cwd=repo) == "deny"
    link = work["project"].parent / "link"
    link.symlink_to(repo)
    assert guard(work, command=f"echo x > {link}/a") == "deny"
    assert guard(work, command="cd ../agentic-config && rm -r .") == "deny"
    assert guard(work, command="cd .. && touch agentic-config/q") == "deny"
    assert guard(work, command=f"find {repo} -execdir rm {{}} +") == "deny"
    assert guard(work, command=f"git -C {repo} branch -D main") == "deny"
    assert guard(work, command=f"git -C {repo} remote add x y") == "deny"
    assert guard(work, command=f"git -C {repo} remote -v") == "allow"
    assert guard(work, "Read", file_path=str(repo / "research/n.md")) == "allow"
    assert guard(work, command=f"ls {repo}/research") == "allow"
    assert guard(work, command=f"grep foo {repo}/research/n.md") == "allow"
    assert guard(work, "Write", file_path=str(work["project"] / "main.go"), content="x") == "allow"


def test_work_denies_worktrees_remote_agents_and_artifacts(work):
    assert guard(work, "EnterWorktree") == "deny"
    assert guard(work, "Agent", prompt="x", isolation="worktree") == "deny"
    assert guard(work, "Agent", prompt="x", isolation="remote") == "deny"
    assert guard(work, "Agent", prompt="x") == "allow"
    assert guard(work, "Artifact", file_path="/tmp/x.html") == "deny"
    assert guard(work, "Artifact", action="list") == "allow"
    assert guard(work, "Artifact", action=None, file_path="/tmp/x.html") == "deny"
    assert guard(work, "ArtifactData", action="batch", url="u") == "deny"
    assert guard(work, "ArtifactData", action="query", url="u") == "allow"
    assert guard(work, "ArtifactComments", action="reply", url="u") == "deny"
    assert guard(work, "ArtifactComments", action="list", url="u") == "allow"
    assert guard(work, "mcp__docs__batch") == "deny"
    assert guard(work, "mcp__docs__create") == "deny"
    assert guard(work, "mcp__docs__read") == "allow"
    assert guard(work, "mcp__jira__get_issue") == "allow"


def test_home_allows_what_work_denies(tmp_path):
    home = {"config": make_config(tmp_path / "config"), "repo": tmp_path / "ac", "project": tmp_path}
    assert guard(home, command='git commit -m "AI-ed: x"') == "allow"
    assert guard(home, "Agent", prompt="x", isolation="worktree") == "allow"
    assert guard(home, "Artifact", file_path="/tmp/x.html") == "allow"


def test_checkpoint_silent_in_work_mode(work, tmp_path):
    transcript = tmp_path / "t.jsonl"
    transcript.write_text(json.dumps({"type": "assistant", "message": {"usage": {"input_tokens": 190000}}}))
    event = {"session_id": "w", "transcript_path": str(transcript)}
    assert run("context_checkpoint.py", event, work["config"], CLAUDE_PLUGIN_DATA=str(tmp_path / "d")) == ""


def test_session_start_work_notice(work):
    (work["repo"] / "context").mkdir()
    (work["repo"] / "context/workrepo.md").write_text("home context\n")
    out = json.loads(
        run(
            "session_start.py",
            {"cwd": str(work["project"])},
            work["config"],
            CLAUDE_PLUGIN_ROOT=str(PLUGIN_ROOT),
            CLAUDE_PLUGIN_OPTION_CONTEXT_REPO_PATH=str(work["repo"]),
        )
    )
    ctx = out["hookSpecificOutput"]["additionalContext"]
    assert "# WORK MODE" in ctx
    assert "home context" not in ctx and "context checkpoint will add" not in ctx
    assert "work mode" in out["systemMessage"]
