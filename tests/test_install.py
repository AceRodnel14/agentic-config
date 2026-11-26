"""install.sh: copies the generated trees into a temp HOME, fills tokens, prunes, never touches unrelated files."""

import hashlib
import json
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
INSTALL = ROOT / "install.sh"
UNINSTALL = ROOT / "uninstall.sh"

pytestmark = pytest.mark.skipif(shutil.which("bash") is None, reason="bash not installed")


def install(home: Path, *args: str, script: Path = INSTALL, **env: str) -> subprocess.CompletedProcess:
    full_env = {**os.environ, "HOME": str(home), **env}
    for name in ("KIRO_HOME", "AGY_HOME", "CODEX_HOME"):
        if name not in env:
            full_env.pop(name, None)
    return subprocess.run(["bash", str(script), *args], capture_output=True, text=True, env=full_env, check=False)


def digest(base: Path) -> dict[str, str]:
    return {
        p.relative_to(base).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(base.rglob("*"))
        if p.is_file()
    }


@pytest.fixture
def home(tmp_path: Path) -> Path:
    path = tmp_path / "home"
    path.mkdir()
    return path


def test_usage_errors_exit_2(home: Path) -> None:
    assert install(home).returncode == 2
    assert install(home, "bogus").returncode == 2
    result = install(home, "kiro", "extra")
    assert result.returncode == 2
    assert "usage" in result.stderr
    assert install(home, "bogus", script=UNINSTALL).returncode == 2


def test_kiro_installs_filled_tree(home: Path) -> None:
    result = install(home, "kiro")
    assert result.returncode == 0, result.stderr
    assert "kiro-cli settings --global chat.defaultAgent platform-std-orchestrator" in result.stdout
    target = home / ".kiro"
    generated = ROOT / "adapters/kiro/generated"
    expected = {p.relative_to(generated).as_posix() for p in generated.rglob("*") if p.is_file()}
    assert set(digest(target)) == expected
    for path in target.rglob("*"):
        assert not path.is_symlink()
        if path.is_file():
            text = path.read_text(encoding="utf-8")
            assert not re.search(r"\{\{(KIRO_HOME|AGY_HOME|CONTEXT_REPO)\}\}", text), path
    hooks = json.loads((target / "hooks/platform-std.json").read_text(encoding="utf-8"))
    commands = [h["action"]["command"] for h in hooks["hooks"]]
    assert f'python3 -B "{target}/platform-std/scripts/kiro_guard.py"' in commands
    assert f'python3 -B "{target}/platform-std/scripts/kiro_session_start.py" --context-repo "{ROOT}"' in commands
    agent = (target / "agents/platform-std-orchestrator.md").read_text(encoding="utf-8")
    assert f"file://{target}/steering/platform-std-core.md" in agent


def test_kiro_rerun_is_idempotent(home: Path) -> None:
    assert install(home, "kiro").returncode == 0
    first = digest(home / ".kiro")
    assert install(home, "kiro").returncode == 0
    assert digest(home / ".kiro") == first


def test_kiro_prunes_stale_files_and_keeps_unrelated(home: Path) -> None:
    assert install(home, "kiro").returncode == 0
    target = home / ".kiro"
    stale = [
        "steering/platform-std-old.md",
        "agents/platform-std-old.md",
        "hooks/platform-std-old.json",
        "platform-std/scripts/old.py",
    ]
    unrelated = {
        "steering/mine.md": b"my steering\n",
        "agents/mine.md": b"my agent\n",
        "hooks/other.json": b'{"version": "v1", "hooks": []}\n',
        "settings/mcp.json": b'{"mcpServers": {}}\n',
        "settings/permissions.yaml": b"rules: []\n",
    }
    for rel in stale:
        (target / rel).write_text("old\n", encoding="utf-8")
    for rel, data in unrelated.items():
        (target / rel).parent.mkdir(parents=True, exist_ok=True)
        (target / rel).write_bytes(data)
    result = install(home, "kiro")
    assert result.returncode == 0, result.stderr
    for rel in stale:
        assert not (target / rel).exists(), rel
    for rel, data in unrelated.items():
        assert (target / rel).read_bytes() == data, rel


def test_kiro_honours_kiro_home_and_replaces_symlinks(tmp_path: Path, home: Path) -> None:
    target = tmp_path / "custom"
    (target / "steering").mkdir(parents=True)
    (target / "steering/platform-std-go.md").symlink_to(tmp_path / "elsewhere.md")
    result = install(home, "kiro", KIRO_HOME=str(target))
    assert result.returncode == 0, result.stderr
    go = target / "steering/platform-std-go.md"
    assert go.is_file() and not go.is_symlink()
    assert not (tmp_path / "elsewhere.md").exists()
    assert not (home / ".kiro").exists()


@pytest.mark.parametrize("bad", ["$x", "a`b", 'a"b', "a\\b", "a\nb"])
def test_kiro_refuses_unsafe_target(tmp_path: Path, home: Path, bad: str) -> None:
    result = install(home, "kiro", KIRO_HOME=str(tmp_path / bad))
    assert result.returncode == 1
    assert not (tmp_path / bad).exists()


def test_antigravity_installs_and_protects_foreign_hooks(home: Path) -> None:
    target = home / ".gemini/config"
    target.mkdir(parents=True)
    foreign = b'{"hooks": {"PreToolUse": []}}\n'
    (target / "hooks.json").write_bytes(foreign)
    result = install(home, "antigravity")
    assert result.returncode != 0
    assert (target / "hooks.json").read_bytes() == foreign
    assert "hooks.json" in result.stderr
    for name in ("GEMINI.md", "AGENTS.md", "antigravity-cli/settings.json"):
        assert not (target / name).exists()


def test_antigravity_fresh_install_is_idempotent(home: Path) -> None:
    assert install(home, "antigravity").returncode == 0
    target = home / ".gemini/config"
    first = digest(target)
    assert (target / "hooks.json").is_file()
    assert not re.search(
        r"\{\{(KIRO_HOME|AGY_HOME|CONTEXT_REPO)\}\}",
        "".join(p.read_text(encoding="utf-8") for p in target.rglob("*") if p.is_file()),
    )
    assert install(home, "antigravity").returncode == 0
    assert digest(target) == first


FAKE_CLAUDE = """#!/bin/sh
echo "$@" >> "$FAKE_CLAUDE_LOG"
case "$*" in
  "plugin marketplace list"|"plugin marketplace list --json") printf '%s\\n' "$FAKE_MARKETPLACES" ;;
  "plugin list"|"plugin list --json") printf '%s\\n' "$FAKE_PLUGINS" ;;
  "plugin marketplace remove agentic-config --scope user --json")
    if [ -n "${FAKE_REMOVE_ERROR:-}" ]; then
      printf '%s\\n' "$FAKE_REMOVE_ERROR"
      exit 1
    fi
    ;;
esac
exit 0
"""


def run_claude(
    tmp_path: Path, home: Path, marketplaces: str, plugins: str, script: Path = INSTALL, **env: str
) -> tuple[subprocess.CompletedProcess, list[str]]:
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    fake = bin_dir / "claude"
    fake.write_text(FAKE_CLAUDE, encoding="utf-8")
    fake.chmod(0o755)
    log = tmp_path / "claude.log"
    result = install(
        home,
        "claude",
        script=script,
        PATH=f"{bin_dir}:{os.environ['PATH']}",
        FAKE_CLAUDE_LOG=str(log),
        FAKE_MARKETPLACES=marketplaces,
        FAKE_PLUGINS=plugins,
        **env,
    )
    return result, log.read_text(encoding="utf-8").splitlines() if log.exists() else []


def test_claude_first_install_adds_marketplace_and_plugin(tmp_path: Path, home: Path) -> None:
    result, calls = run_claude(tmp_path, home, "other-market", "")
    assert result.returncode == 0, result.stderr
    assert "plugin marketplace list" in calls
    assert f"plugin marketplace add {ROOT}" in calls
    assert "plugin install platform-std@agentic-config" in calls
    assert not any(c.startswith("plugin marketplace update") for c in calls)
    assert "reload" in result.stdout.lower()


def test_claude_rerun_updates_marketplace_and_installed_plugins(tmp_path: Path, home: Path) -> None:
    plugins = "platform-std@agentic-config\nchime@agentic-config\nelse@other-market"
    result, calls = run_claude(tmp_path, home, "agentic-config", plugins)
    assert result.returncode == 0, result.stderr
    assert "plugin marketplace update agentic-config" in calls
    assert "plugin update platform-std@agentic-config" in calls
    assert "plugin update chime@agentic-config" in calls
    assert not any(c.startswith("plugin marketplace add") or c.startswith("plugin install") for c in calls)
    assert "plugin update else@other-market" not in calls


def test_claude_missing_cli_fails(home: Path) -> None:
    result = install(home, "claude", PATH="/usr/bin:/bin")
    if (Path("/usr/bin/claude").exists() or Path("/bin/claude").exists()) and result.returncode == 0:
        pytest.skip("a real claude is on the minimal PATH")
    assert result.returncode == 1


def test_codex_fresh_install_and_uninstall(home: Path) -> None:
    result = install(home, "codex")
    assert result.returncode == 0, result.stderr
    target = home / ".codex/AGENTS.md"
    first = target.read_bytes()
    assert (ROOT / "AGENTS.md").read_bytes().rstrip() in first
    assert str(ROOT / "core/standards").encode() in first
    result = install(home, "codex")
    assert result.returncode == 0 and "unchanged" in result.stdout
    assert first == target.read_bytes()
    for _ in range(2):
        result = install(home, "codex", script=UNINSTALL)
        assert result.returncode == 0, result.stderr
        assert not target.exists()


@pytest.mark.parametrize("name", ["AGENTS.md", "AGENTS.override.md"])
def test_codex_updates_only_its_block_in_active_file(home: Path, tmp_path: Path, name: str) -> None:
    profile = tmp_path / "codex custom"
    profile.mkdir()
    env = {"CODEX_HOME": str(profile)}
    target = profile / name
    # Personal instructions without a trailing newline round-trip verbatim.
    original = b"Personal guidance."
    target.write_bytes(original)
    target.chmod(0o600)
    settings = profile / "config.toml"
    settings.write_text("# personal config\n")
    result = install(home, "codex", **env)
    assert result.returncode == 0, result.stderr
    first = target.read_bytes()
    target.write_bytes(first.replace(b"The main session owns", b"Old installed guidance:"))
    result = install(home, "codex", **env)
    assert result.returncode == 0, result.stderr
    assert target.read_bytes() == first
    assert target.stat().st_mode & 0o777 == 0o600
    assert not (home / ".codex").exists()
    result = install(home, "codex", script=UNINSTALL, **env)
    assert result.returncode == 0, result.stderr
    assert target.read_bytes() == original
    assert settings.read_text() == "# personal config\n"


def test_codex_adopts_its_old_symlink_but_leaves_personal_links(home: Path) -> None:
    profile = home / ".codex"
    profile.mkdir()
    target = profile / "AGENTS.md"
    target.symlink_to(ROOT / "AGENTS.md")
    before = target.read_bytes()
    assert install(home, "codex").returncode == 0
    assert not target.is_symlink()
    assert (ROOT / "AGENTS.md").read_bytes() == before
    own = profile / "my-guide.md"
    own.write_text("Personal guidance.\n")
    override = profile / "AGENTS.override.md"
    override.symlink_to(own)
    assert install(home, "codex").returncode == 1
    assert install(home, "codex", script=UNINSTALL).returncode == 0
    assert not target.exists()
    assert override.is_symlink() and own.read_text() == "Personal guidance.\n"


def test_codex_refuses_incomplete_markers(home: Path) -> None:
    profile = home / ".codex"
    profile.mkdir()
    target = profile / "AGENTS.md"
    original = b"<!-- agentic-config:begin -->\nIncomplete block.\n"
    target.write_bytes(original)
    for script in (INSTALL, UNINSTALL):
        result = install(home, "codex", script=script)
        assert result.returncode == 1 and "markers" in result.stderr
        assert target.read_bytes() == original


def test_codex_source_is_not_an_install_target(home: Path) -> None:
    original = (ROOT / "AGENTS.md").read_bytes()
    result = install(home, "codex", CODEX_HOME=str(ROOT))
    assert result.returncode == 1 and "source workflow" in result.stderr
    assert (ROOT / "AGENTS.md").read_bytes() == original


@pytest.mark.parametrize(("tool", "variable"), [("kiro", "KIRO_HOME"), ("antigravity", "AGY_HOME")])
def test_uninstall_file_adapters_keeps_unrelated_files(home: Path, tmp_path: Path, tool: str, variable: str) -> None:
    target = tmp_path / "profile"
    env = {variable: str(target)}
    result = install(home, tool, **env)
    assert result.returncode == 0, result.stderr
    unrelated = target / "agents/mine.md"
    unrelated.write_text("My custom agent.\n")
    settings = target / "settings.json"
    settings.write_text('{"personal":true}\n')
    for _ in range(2):
        result = install(home, tool, script=UNINSTALL, **env)
        assert result.returncode == 0, result.stderr
        assert set(digest(target)) == {"agents/mine.md", "settings.json"}
        assert settings.read_text() == '{"personal":true}\n'


def test_uninstall_antigravity_keeps_other_hooks_in_merged_file(home: Path) -> None:
    assert install(home, "antigravity").returncode == 0
    path = home / ".gemini/config/hooks.json"
    hooks = json.loads(path.read_bytes())
    personal = {"my-hook": {"SessionStart": [{"type": "command", "command": "echo my own hook"}]}}
    path.write_text(json.dumps(hooks | personal))
    result = install(home, "antigravity", script=UNINSTALL)
    assert result.returncode == 0, result.stderr
    assert json.loads(path.read_bytes()) == personal


@pytest.mark.parametrize("default_agent", ["platform-std-orchestrator", "another-agent"])
def test_uninstall_kiro_clears_only_its_default_agent(home: Path, default_agent: str) -> None:
    path = home / ".kiro/settings/cli.json"
    path.parent.mkdir(parents=True)
    personal = {"chat.defaultModel": "auto"}
    path.write_text(json.dumps(personal | {"chat.defaultAgent": default_agent}))
    result = install(home, "kiro", script=UNINSTALL)
    assert result.returncode == 0, result.stderr
    if default_agent == "another-agent":
        personal["chat.defaultAgent"] = default_agent
    assert json.loads(path.read_bytes()) == personal


def test_uninstall_claude_only_removes_its_user_plugins(tmp_path: Path, home: Path) -> None:
    plugins = [
        {"id": "platform-std@agentic-config", "scope": "user"},
        {"id": "chime@agentic-config", "scope": "user"},
        {"id": "other@example-market", "scope": "user"},
    ]
    markets = [{"name": "agentic-config"}, {"name": "example-market"}]
    result, calls = run_claude(tmp_path, home, json.dumps(markets), json.dumps(plugins), script=UNINSTALL)
    assert result.returncode == 0, result.stderr
    assert calls == [
        "plugin list --json",
        "plugin marketplace list --json",
        "plugin uninstall platform-std@agentic-config --scope user --keep-data",
        "plugin uninstall chime@agentic-config --scope user --keep-data",
        "plugin marketplace remove agentic-config --scope user --json",
    ]


def test_uninstall_claude_leaves_project_marketplace(tmp_path: Path, home: Path) -> None:
    plugins = [{"id": "platform-std@agentic-config", "scope": "project"}]
    markets = [{"name": "agentic-config"}]
    result, calls = run_claude(tmp_path, home, json.dumps(markets), json.dumps(plugins), script=UNINSTALL)
    assert result.returncode == 0, result.stderr
    assert calls == ["plugin list --json", "plugin marketplace list --json"]


def test_uninstall_claude_project_only_registration_is_a_noop(tmp_path: Path, home: Path) -> None:
    result, calls = run_claude(
        tmp_path,
        home,
        '[{"name":"agentic-config"}]',
        "[]",
        script=UNINSTALL,
        FAKE_REMOVE_ERROR='{"failureCode":"not_configured"}',
    )
    assert result.returncode == 0, result.stderr
    assert calls[-1] == "plugin marketplace remove agentic-config --scope user --json"
