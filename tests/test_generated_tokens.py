"""Generated trees: no Claude-isms leak into the other tools' output, tokens are resolved, size limits hold."""

import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ["claude", "kiro", "antigravity"]
OTHER_TOOLS = ["kiro", "antigravity"]
LEAKS = re.compile(
    r"CLAUDE_|\$\{CLAUDE|\$\{user_config|\{\{PLUGIN_ROOT\}\}|\{\{STANDARDS\}\}|AskUserQuestion|SendMessage"
    r"|platform-std:|Claude in Chrome|~/\.claude|\.claude-plugin"
)
INSTALL_TOKENS = {"kiro": {"{{KIRO_HOME}}", "{{CONTEXT_REPO}}"}, "antigravity": {"{{AGY_HOME}}", "{{CONTEXT_REPO}}"}}


def mapping(tool: str) -> dict:
    return json.loads((ROOT / "adapters" / tool / "mapping.json").read_text(encoding="utf-8"))


def tree(tool: str) -> dict[str, bytes]:
    out = ROOT / mapping(tool)["out"]
    return {
        p.relative_to(out).as_posix(): p.read_bytes()
        for p in sorted(out.rglob("*"))
        if p.is_file() and "__pycache__" not in p.parts
    }


def prose(tool: str) -> dict[str, str]:
    """Generated text (steering, rules, agents, hooks); the guard scripts quote their own tool's names."""
    return {name: data.decode("utf-8") for name, data in tree(tool).items() if not name.endswith(".py")}


@pytest.mark.parametrize("tool", OTHER_TOOLS)
def test_no_claude_isms(tool: str) -> None:
    allowed = mapping(tool)["token_allow"]
    for name, text in prose(tool).items():
        for token in allowed:
            text = text.replace(token, "")
        found = LEAKS.search(text)
        assert not found, (
            f"{tool}/{name}: {found.group(0)!r} leaked at: {text[max(0, found.start() - 60) : found.end() + 60]!r}"
        )


@pytest.mark.parametrize("tool", OTHER_TOOLS)
def test_only_install_tokens_remain(tool: str) -> None:
    for name, text in tree(tool).items():
        found = set(re.findall(r"\{\{[A-Za-z_]+\}\}", text.decode("utf-8")))
        assert found <= INSTALL_TOKENS[tool], f"{tool}/{name}: {sorted(found - INSTALL_TOKENS[tool])}"


def test_claude_has_no_standards_placeholder() -> None:
    for name, data in tree("claude").items():
        assert b"{{STANDARDS}}" not in data, name


@pytest.mark.parametrize("tool", TOOLS)
def test_all_files_are_utf8_lf_without_bom(tool: str) -> None:
    for name, data in tree(tool).items():
        assert not data.startswith(b"\xef\xbb\xbf"), name
        assert b"\r" not in data, name
        data.decode("utf-8")


def kiro_resources() -> dict[str, list[str]]:
    """agent name -> its file:// resources, as steering file names."""
    result = {}
    for name, text in prose("kiro").items():
        if not name.startswith("agents/"):
            continue
        line = next(line for line in text.splitlines() if line.startswith("resources:"))
        urls = json.loads(line.split(":", 1)[1])
        result[name] = [u.removeprefix("file://{{KIRO_HOME}}/") for u in urls if u.startswith("file://")]
    return result


def test_kiro_resources_within_limits() -> None:
    files = prose("kiro")
    resources = kiro_resources()
    assert resources
    for agent, listed in resources.items():
        sizes = []
        for rel in listed:
            assert rel in files, f"{agent}: resource {rel} is not generated"
            sizes.append(len(files[rel]))
        assert all(size < 50000 for size in sizes), (agent, sizes)
        assert sum(sizes) < 100000, (agent, sizes)


def test_kiro_front_matter() -> None:
    files = prose("kiro")
    assert "inclusion: always" in files["steering/platform-std-core.md"].split("---")[1]
    for name, text in files.items():
        if name.startswith("steering/platform-std-"):
            assert text.startswith("---\ninclusion: "), name
    browser_roles = {
        "platform-std-orchestrator",
        "platform-std-frontend",
        "platform-std-qa",
        "platform-std-rea",
    }
    for name, text in files.items():
        if name.startswith("agents/"):
            stem = Path(name).stem
            head = text.split("\n---\n")[0]
            assert f"\nname: {stem}\n" in head, name
            if stem in browser_roles:
                perm_line = next(line for line in head.splitlines() if line.startswith("permissions: "))
                perms = json.loads(perm_line.split(": ", 1)[1])
                caps = {p["capability"] for p in perms if p["effect"] == "allow"}
                assert {"sandbox_network", "fs_read"} <= caps, (name, perms)


def test_antigravity_rules_within_limits() -> None:
    files = tree("antigravity")
    always = 0
    for name, data in files.items():
        if not name.startswith("rules/"):
            continue
        assert len(data) < 24000, name
        head = data.decode("utf-8").split("\n---\n")[0]
        trigger = re.search(r"^trigger: (\S+)$", head, re.M)
        assert trigger and trigger.group(1) in {"always_on", "manual", "model_decision", "glob"}, name
        if trigger.group(1) == "always_on":
            always += len(data)
        elif trigger.group(1) == "glob":
            globs = re.search(r"^globs: (.+)$", head, re.M)
            assert globs and isinstance(json.loads(globs.group(1)), str), name
        elif trigger.group(1) == "model_decision":
            desc = re.search(r"^description: (.+)$", head, re.M)
            assert desc and isinstance(json.loads(desc.group(1)), str), name
    assert always < 60000


def test_antigravity_agent_front_matter() -> None:
    files = prose("antigravity")
    base_tools = {"read_file", "write_file", "edit_file", "run_command", "search_web", "send_message"}
    for name, text in files.items():
        if not name.startswith("agents/"):
            continue
        head = text.split("\n---\n")[0].splitlines()
        stem = Path(name).stem
        assert f"name: {stem}" in head, name
        assert "model: inherit" in head, name
        assert "commandExecutionPolicy: eager" in head, name
        tools_line = next((line for line in head if line.startswith("tools: ")), "")
        assert tools_line, name
        tools = set(json.loads(tools_line.split(": ", 1)[1]))
        assert base_tools <= tools, (name, sorted(base_tools - tools))
        main = stem == "platform-std-orchestrator"
        assert f"mainAgent: {'true' if main else 'false'}" in head, name
        assert f"subagent: {'false' if main else 'true'}" in head, name
        if stem in {"platform-std-orchestrator", "platform-std-qa", "platform-std-rea"}:
            assert "invoke_subagent" in tools, name
        else:
            assert "invoke_subagent" not in tools, name


@pytest.mark.parametrize(
    ("tool", "entries"),
    [
        ("kiro", {"agents", "hooks", "platform-std", "steering"}),
        ("antigravity", {"agents", "hooks.json", "platform-std", "rules"}),
    ],
)
def test_generated_top_level_layout(tool: str, entries: set[str]) -> None:
    assert {name.split("/")[0] for name in tree(tool)} == entries
