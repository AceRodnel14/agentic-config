"""build.py: committed generated trees match a fresh build, and bad core/mapping input fails loudly."""

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / "build.py"
TOOLS = ["claude", "kiro", "antigravity"]


def build(*args: str, root: Path = ROOT) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(BUILD), "--root", str(root), *args], capture_output=True, text=True, check=False
    )


def files(base: Path) -> dict[str, bytes]:
    return {
        p.relative_to(base).as_posix(): p.read_bytes()
        for p in sorted(base.rglob("*"))
        if p.is_file() and "__pycache__" not in p.parts
    }


@pytest.fixture
def work(tmp_path: Path) -> Path:
    """A scratch repo root holding core/ and the adapters' hand-written inputs (not generated trees)."""
    root = tmp_path / "repo"
    shutil.copytree(ROOT / "core", root / "core")
    shutil.copy(ROOT / "AGENTS.md", root / "AGENTS.md")
    for mapping in (ROOT / "adapters").glob("*/mapping.json"):
        target = root / "adapters" / mapping.parent.name
        target.mkdir(parents=True)
        shutil.copy(mapping, target / "mapping.json")
        for extra in ("source", "extra", "scripts"):
            if (mapping.parent / extra).is_dir():
                shutil.copytree(mapping.parent / extra, target / extra)
    return root


@pytest.mark.parametrize("tool", TOOLS)
def test_committed_tree_matches_fresh_build(tool: str, tmp_path: Path) -> None:
    mapping = json.loads((ROOT / "adapters" / tool / "mapping.json").read_text(encoding="utf-8"))
    result = build("--tool", tool, "--out", str(tmp_path / "out"))
    assert result.returncode == 0, result.stderr
    committed = files(ROOT / mapping["out"])
    fresh = files(tmp_path / "out")
    assert sorted(fresh) == sorted(committed)  # both directions: nothing missing, nothing extra
    assert [name for name in fresh if fresh[name] != committed[name]] == []


@pytest.mark.parametrize("tool", TOOLS)
def test_output_is_clean_text(tool: str, tmp_path: Path) -> None:
    build("--tool", tool, "--out", str(tmp_path / "out"))
    for name, data in files(tmp_path / "out").items():
        assert not data.startswith(b"\xef\xbb\xbf"), name
        assert b"\r" not in data, name
        assert data.endswith(b"\n"), name
        data.decode("utf-8")


@pytest.mark.parametrize("tool", TOOLS)
def test_orchestrator_points_to_shared_workflow_without_inlining_it(tool: str, work: Path) -> None:
    with (work / "AGENTS.md").open("a", encoding="utf-8") as handle:
        handle.write("\nUse the task's acceptance checks.\n")
    out = work / "out"
    result = build("--tool", tool, "--out", str(out), root=work)
    assert result.returncode == 0, result.stderr
    name = "orchestrator" if tool == "claude" else "platform-std-orchestrator"
    role = (out / "agents" / f"{name}.md").read_text(encoding="utf-8")
    mapping = json.loads((work / "adapters" / tool / "mapping.json").read_text(encoding="utf-8"))
    standards = mapping["standards"]
    workflow = (out / standards["dest"].replace("{name}", "workflow")).read_text(encoding="utf-8")
    assert (work / "AGENTS.md").read_text(encoding="utf-8") in workflow
    assert "Use the task's acceptance checks." not in role
    role_ref = mapping["roles"].get("ref", standards["ref"])
    assert role_ref.replace("{name}", "workflow") in role
    assert f"\nmodel: {mapping['roles']['models']['sonnet']}\n" in role


def test_check_passes_on_committed_trees() -> None:
    result = build("--check")
    assert result.returncode == 0, result.stderr


def test_check_fails_when_stale(work: Path) -> None:
    assert build("--tool", "claude", root=work).returncode == 0
    assert build("--check", "--tool", "claude", root=work).returncode == 0
    (work / "adapters/claude/platform-std/standards/go.md").write_text("stale\n", encoding="utf-8")
    result = build("--check", "--tool", "claude", root=work)
    assert result.returncode == 1
    assert "standards/go.md" in result.stderr


def test_check_fails_on_extra_and_missing_files(work: Path) -> None:
    build("--tool", "claude", root=work)
    out = work / "adapters/claude/platform-std"
    (out / "agents/qa.md").unlink()
    (out / "stray.txt").write_text("x\n", encoding="utf-8")
    result = build("--check", "--tool", "claude", root=work)
    assert result.returncode == 1
    assert "missing: agents/qa.md" in result.stderr
    assert "extra: stray.txt" in result.stderr


def test_build_prunes_unwritten_files(work: Path) -> None:
    build("--tool", "claude", root=work)
    out = work / "adapters/claude/platform-std"
    (out / "old").mkdir()
    (out / "old/file.md").write_text("x\n", encoding="utf-8")
    assert build("--tool", "claude", root=work).returncode == 0
    assert not (out / "old").exists()


def test_uncovered_core_file_fails_naming_it(work: Path) -> None:
    (work / "core/extra.md").write_text("x\n", encoding="utf-8")
    result = build("--tool", "claude", "--out", str(work / "o"), root=work)
    assert result.returncode == 1
    assert "core/extra.md" in result.stderr


def test_core_script_missing_from_mapping_fails_naming_it(work: Path) -> None:
    path = work / "adapters/claude/mapping.json"
    mapping = json.loads(path.read_text(encoding="utf-8"))
    mapping["copy"] = [entry for entry in mapping["copy"] if not entry[0].startswith("core/")]
    path.write_text(json.dumps(mapping), encoding="utf-8")
    result = build("--tool", "claude", "--out", str(work / "o"), root=work)
    assert result.returncode == 1
    assert "core/scripts/context.py" in result.stderr  # first uncovered core file, alphabetically


def test_unknown_model_fails_naming_role(work: Path) -> None:
    role = work / "core/roles/qa.md"
    role.write_text(role.read_text(encoding="utf-8").replace("model: sonnet", "model: haiku"), encoding="utf-8")
    result = build("--tool", "claude", "--out", str(work / "o"), root=work)
    assert result.returncode == 1
    assert "qa.md" in result.stderr and "haiku" in result.stderr


@pytest.mark.parametrize(
    ("section", "key"), [("", "bogus"), ("standards", "bogus"), ("roles", "bogus")], ids=["top", "standards", "roles"]
)
def test_unknown_mapping_key_fails(work: Path, section: str, key: str) -> None:
    path = work / "adapters/claude/mapping.json"
    mapping = json.loads(path.read_text(encoding="utf-8"))
    (mapping[section] if section else mapping)[key] = 1
    path.write_text(json.dumps(mapping), encoding="utf-8")
    result = build("--tool", "claude", "--out", str(work / "o"), root=work)
    assert result.returncode == 1
    assert "bogus" in result.stderr


def test_mapping_naming_missing_role_fails(work: Path) -> None:
    path = work / "adapters/claude/mapping.json"
    mapping = json.loads(path.read_text(encoding="utf-8"))
    mapping["roles"]["front_matter"]["ghost"] = {"color": "red"}
    path.write_text(json.dumps(mapping), encoding="utf-8")
    result = build("--tool", "claude", "--out", str(work / "o"), root=work)
    assert result.returncode == 1
    assert "ghost" in result.stderr


def test_unknown_placeholder_fails(work: Path) -> None:
    with (work / "core/standards/go.md").open("a", encoding="utf-8") as handle:
        handle.write("\nSee {{MYSTERY}} here.\n")
    result = build("--tool", "claude", "--out", str(work / "o"), root=work)
    assert result.returncode == 1
    assert "{{MYSTERY}}" in result.stderr


def test_leftover_standards_placeholder_fails(work: Path) -> None:
    with (work / "core/standards/go.md").open("a", encoding="utf-8") as handle:
        handle.write("\nSee {{STANDARDS}}/Bad Name.md here.\n")
    result = build("--tool", "claude", "--out", str(work / "o"), root=work)
    assert result.returncode == 1
    assert "{{STANDARDS}}" in result.stderr


def test_placeholder_forms_resolve_per_target(work: Path) -> None:
    build("--tool", "claude", "--out", str(work / "o"), root=work)
    standards = (work / "o/standards/core.md").read_text(encoding="utf-8")
    assert "{{PLUGIN_ROOT}}/standards/go.md" in standards
    reviewer = (work / "o/agents/reviewer.md").read_text(encoding="utf-8")
    assert "${CLAUDE_PLUGIN_ROOT}/standards/core.md" in reviewer
    assert "${CLAUDE_PLUGIN_ROOT}/standards/<file>.md" in reviewer


def test_out_needs_tool() -> None:
    assert build("--out", "/tmp/x").returncode == 2


def test_out_refuses_non_empty_directory(tmp_path: Path) -> None:
    out = tmp_path / "out"
    out.mkdir()
    (out / "keep.txt").write_text("mine\n", encoding="utf-8")
    result = build("--tool", "claude", "--out", str(out))
    assert result.returncode == 1
    assert "not empty" in result.stderr
    assert (out / "keep.txt").read_text(encoding="utf-8") == "mine\n"


def test_out_accepts_empty_directory(tmp_path: Path) -> None:
    out = tmp_path / "out"
    out.mkdir()
    assert build("--tool", "claude", "--out", str(out)).returncode == 0
    assert (out / ".claude-plugin/plugin.json").is_file()


def test_mapping_out_must_stay_inside_adapter_dir(work: Path) -> None:
    path = work / "adapters/claude/mapping.json"
    mapping = json.loads(path.read_text(encoding="utf-8"))
    mapping["out"] = "elsewhere"
    path.write_text(json.dumps(mapping), encoding="utf-8")
    result = build("--tool", "claude", root=work)
    assert result.returncode == 1
    assert "inside adapters/claude" in result.stderr
    assert not (work / "elsewhere").exists()


def test_claude_notes_are_appended_not_copied() -> None:
    plugin = ROOT / "adapters/claude/platform-std"
    assert not (plugin / "notes").exists()
    core = (plugin / "standards/core.md").read_text(encoding="utf-8")
    note = (ROOT / "adapters/claude/source/platform-std/notes/core-claude.md").read_text(encoding="utf-8")
    assert core.endswith(note.rstrip("\n") + "\n")
