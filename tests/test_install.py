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

pytestmark = pytest.mark.skipif(shutil.which("bash") is None, reason="bash not installed")


def install(home: Path, *args: str, **env: str) -> subprocess.CompletedProcess:
    full_env = {**os.environ, "HOME": str(home), **env}
    for name in ("KIRO_HOME", "AGY_HOME"):
        if name not in env:
            full_env.pop(name, None)
    return subprocess.run(["bash", str(INSTALL), *args], capture_output=True, text=True, env=full_env, check=False)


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
  "plugin marketplace list") printf '%s\\n' "$FAKE_MARKETPLACES" ;;
  "plugin list") printf '%s\\n' "$FAKE_PLUGINS" ;;
esac
exit 0
"""


def run_claude(
    tmp_path: Path, home: Path, marketplaces: str, plugins: str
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
        PATH=f"{bin_dir}:{os.environ['PATH']}",
        FAKE_CLAUDE_LOG=str(log),
        FAKE_MARKETPLACES=marketplaces,
        FAKE_PLUGINS=plugins,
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
