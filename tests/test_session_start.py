"""Smoke tests for the SessionStart hook's stale-plugin warning: fake repo + install record in, warning (or not) out."""

import json
import subprocess
import sys
from pathlib import Path

HOOK = Path(__file__).resolve().parents[1] / "adapters/claude/platform-std/scripts/session_start.py"
PLUGIN_ROOT = HOOK.parents[1]


def git(repo: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, check=True).stdout.strip()


def commit_plugin(repo: Path, version: str, hooks: dict | None = None) -> str:
    manifest = repo / "adapters/claude/demo/.claude-plugin/plugin.json"
    manifest.parent.mkdir(parents=True, exist_ok=True)
    manifest.write_text(json.dumps({"name": "demo", "version": version}))
    if hooks is not None:
        (repo / "adapters/claude/demo/hooks").mkdir(parents=True, exist_ok=True)
        (repo / "adapters/claude/demo/hooks/hooks.json").write_text(json.dumps(hooks))
    git(repo, "add", "-A")
    git(repo, "-c", "user.name=t", "-c", "user.email=t@example.com", "commit", "-qm", version)
    git(repo, "update-ref", "refs/remotes/origin/main", "HEAD")
    return git(repo, "rev-parse", "HEAD")


def run_hook(tmp_path: Path, repo: Path, record: dict, marketplace: str | None = None) -> dict:
    config = tmp_path / "config"
    (config / "plugins").mkdir(parents=True, exist_ok=True)
    if marketplace:  # "directory" or "github": how the agentic-config marketplace was added
        source = {"source": "directory", "path": str(repo)} if marketplace == "directory" else {"source": marketplace}
        (config / "plugins/known_marketplaces.json").write_text(json.dumps({"agentic-config": {"source": source}}))
    (config / "plugins/installed_plugins.json").write_text(json.dumps({"plugins": {"demo@agentic-config": [record]}}))
    env = {
        "PATH": "/usr/bin:/bin",
        "CLAUDE_CONFIG_DIR": str(config),
        "CLAUDE_PLUGIN_ROOT": str(PLUGIN_ROOT),
        "CLAUDE_PLUGIN_OPTION_CONTEXT_REPO_PATH": str(repo),
    }
    out = subprocess.run(
        [sys.executable, str(HOOK)],
        input=json.dumps({"cwd": str(tmp_path)}),
        capture_output=True,
        text=True,
        env=env,
        check=True,
    ).stdout
    return json.loads(out)


def make_repo(tmp_path: Path) -> Path:
    repo = tmp_path / "agentic-config"
    repo.mkdir()
    git(repo, "init", "-q")
    return repo


def test_current_install_has_no_warning(tmp_path):
    repo = make_repo(tmp_path)
    sha = commit_plugin(repo, "0.1.0")
    out = run_hook(tmp_path, repo, {"version": "0.1.0", "gitCommitSha": sha})
    assert "systemMessage" not in out
    assert "Platform standards" in out["hookSpecificOutput"]["additionalContext"]


def test_same_version_newer_commit_warns(tmp_path):
    repo = make_repo(tmp_path)
    sha = commit_plugin(repo, "0.1.0")
    commit_plugin(repo, "0.1.0 ")  # same version, later commit
    out = run_hook(tmp_path, repo, {"version": "0.1.0", "gitCommitSha": sha})
    assert "demo 0.1.0" in out["systemMessage"]


def test_version_compare_without_commit(tmp_path):
    repo = make_repo(tmp_path)
    commit_plugin(repo, "0.2.0")
    out = run_hook(tmp_path, repo, {"version": "0.1.0"})
    assert "demo 0.1.0 (main: 0.2.0)" in out["systemMessage"]


def test_mod_is_never_flagged(tmp_path):
    repo = make_repo(tmp_path)
    sha = commit_plugin(repo, "0.1.0", {"modules": ["./register.tsx"]})
    commit_plugin(repo, "0.2.0")
    out = run_hook(tmp_path, repo, {"version": "0.1.0", "gitCommitSha": sha})
    assert "systemMessage" not in out


def test_directory_source_behind_origin_main_warns_with_pull(tmp_path):
    repo = make_repo(tmp_path)
    sha = commit_plugin(repo, "0.1.0")
    commit_plugin(repo, "0.2.0")
    git(repo, "reset", "-q", "--hard", sha)  # checkout is behind; origin/main kept the newer commit
    out = run_hook(tmp_path, repo, {"version": "0.1.0", "gitCommitSha": sha}, marketplace="directory")
    assert f"git -C {repo} pull --ff-only" in out["systemMessage"]
    assert "/reload-plugins" in out["systemMessage"]
    assert "marketplace update" not in out["systemMessage"]


def test_directory_source_up_to_date_ignores_stale_record(tmp_path):
    repo = make_repo(tmp_path)
    old = commit_plugin(repo, "0.1.0")
    commit_plugin(repo, "0.2.0")  # checkout and origin/main agree; the install record is old
    out = run_hook(tmp_path, repo, {"version": "0.1.0", "gitCommitSha": old}, marketplace="directory")
    assert "systemMessage" not in out
    out = run_hook(tmp_path, repo, {"version": "0.1.0"}, marketplace="directory")
    assert "systemMessage" not in out


def test_git_source_keeps_record_check(tmp_path):
    repo = make_repo(tmp_path)
    old = commit_plugin(repo, "0.1.0")
    commit_plugin(repo, "0.2.0")
    out = run_hook(tmp_path, repo, {"version": "0.1.0", "gitCommitSha": old}, marketplace="github")
    assert "demo 0.1.0" in out["systemMessage"]
    assert "marketplace update agentic-config" in out["systemMessage"]


def run_context_hook(tmp_path: Path, repo: Path) -> str:
    project = tmp_path / "myproj"
    project.mkdir(exist_ok=True)
    env = {
        "PATH": "/usr/bin:/bin",
        "CLAUDE_CONFIG_DIR": str(tmp_path / "config"),
        "CLAUDE_PLUGIN_ROOT": str(PLUGIN_ROOT),
        "CLAUDE_PLUGIN_OPTION_CONTEXT_REPO_PATH": str(repo),
    }
    out = subprocess.run(
        [sys.executable, str(HOOK)],
        input=json.dumps({"cwd": str(project)}),
        capture_output=True,
        text=True,
        env=env,
        check=True,
    ).stdout
    return json.loads(out)["hookSpecificOutput"]["additionalContext"]


def test_context_from_origin_main_wins_over_checkout(tmp_path):
    repo = make_repo(tmp_path)
    (repo / "context").mkdir()
    (repo / "context/myproj.md").write_text("merged on main\n")
    commit_plugin(repo, "0.1.0")  # commits everything and points origin/main at it
    (repo / "context/myproj.md").write_text("stale checkout\n")
    ctx = run_context_hook(tmp_path, repo)
    assert "merged on main" in ctx and "stale checkout" not in ctx


def test_context_falls_back_to_working_tree(tmp_path):
    repo = make_repo(tmp_path)
    commit_plugin(repo, "0.1.0")
    (repo / "context").mkdir()
    (repo / "context/myproj.md").write_text("# My project\n\n## Overview\nlocal only\n")
    assert "local only" in run_context_hook(tmp_path, repo)


def test_context_uses_explicit_summary_and_points_to_merged_details(tmp_path):
    repo = make_repo(tmp_path)
    (repo / "context").mkdir()
    (repo / "context/myproj.md").write_text("## Session summary\nQuick start.\n\n## Gotchas\nDetailed history.\n")
    commit_plugin(repo, "0.1.0")
    ctx = run_context_hook(tmp_path, repo)
    assert "Quick start." in ctx
    assert "Detailed history." not in ctx
    assert "show origin/main:context/myproj.md" in ctx


def test_no_context_mentions_mr(tmp_path):
    repo = make_repo(tmp_path)
    commit_plugin(repo, "0.1.0")
    assert "context/myproj.md to agentic-config through an MR" in run_context_hook(tmp_path, repo)
