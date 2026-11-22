#!/usr/bin/env python3
"""SessionStart hook: the core standards and this repo's saved context go to Claude's
context; stale installed agentic-config plugins are shown to the user as a warning."""

import json
import os
import subprocess
import sys
from pathlib import Path

from context import git, repo_root, saved_context


def esp_reminder(root: Path, plugin_root: str) -> str:
    # PlatformIO project: board control starts only after the user agrees.
    if not (root / "platformio.ini").is_file():
        return ""
    return (
        "\n# PlatformIO project\nBoard control is off for this session. Before the first "
        "action that needs the physical board (flash, erase, monitor), ask the user whether "
        "to start controlling the board; if yes, run the platform-std:esp-board skill. "
        f"Details: {plugin_root}/standards/embedded.md\n"
    )


def claude_config() -> Path:
    return Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude")


def directory_marketplace() -> bool:
    """True when the agentic-config marketplace is added from a local folder: Claude Code then reads the
    plugins live from it and never refreshes their install records."""
    try:
        known = json.loads((claude_config() / "plugins" / "known_marketplaces.json").read_text(encoding="utf-8"))
        return known["agentic-config"]["source"]["source"] == "directory"
    except (OSError, ValueError, KeyError, TypeError):
        return False


def checkout_behind(context_repo: Path) -> bool:
    try:
        behind = git(context_repo, "rev-list", "--count", "HEAD..origin/main")
    except (OSError, subprocess.SubprocessError):
        return False
    return behind.returncode == 0 and behind.stdout.strip().isdigit() and int(behind.stdout) > 0


def stale_plugins(context_repo: Path) -> list[str]:
    # A plugin is stale when origin/main has a commit touching it that the installed copy lacks
    # (catches same-version changes too); without a recorded commit, compare versions.
    config = claude_config()
    try:
        installed = json.loads((config / "plugins" / "installed_plugins.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    stale = []
    for key, installs in sorted(installed.get("plugins", {}).items()):
        name, _, market = key.partition("@")
        if market != "agentic-config" or not installs:
            continue
        have = installs[0]
        try:
            # Mods are read straight from their folder; Claude Code never refreshes their install record.
            hooks = git(context_repo, "show", f"origin/main:adapters/claude/{name}/hooks/hooks.json").stdout
            parsed = json.loads(hooks) if hooks else None
        except (OSError, subprocess.SubprocessError, ValueError):
            parsed = None
        if isinstance(parsed, dict) and "modules" in parsed:
            continue
        try:
            latest = git(
                context_repo, "log", "-1", "--format=%H", "origin/main", "--", f"adapters/claude/{name}"
            ).stdout.strip()
            if latest and have.get("gitCommitSha"):
                if git(context_repo, "merge-base", "--is-ancestor", latest, have["gitCommitSha"]).returncode != 0:
                    stale.append(f"{name} {have.get('version', '?')}")
                continue
            manifest = git(
                context_repo, "show", f"origin/main:adapters/claude/{name}/.claude-plugin/plugin.json"
            ).stdout
            released = json.loads(manifest).get("version") if manifest else None
        except (OSError, subprocess.SubprocessError, ValueError):
            continue
        if released and released != have.get("version"):
            stale.append(f"{name} {have.get('version', '?')} (main: {released})")
    return stale


def stale_warning(context_repo: Path) -> str:
    if directory_marketplace():
        if not checkout_behind(context_repo):
            return ""
        return (
            f"The agentic-config checkout {context_repo} is behind origin/main: run "
            f"`git -C {context_repo} pull --ff-only`, then restart the session or run /reload-plugins."
        )
    stale = stale_plugins(context_repo)
    if not stale:
        return ""
    return (
        f"agentic-config plugins are behind main: {', '.join(stale)}. With {context_repo} on main, run "
        "`claude plugin marketplace update agentic-config`, then `claude plugin update <name>@agentic-config` "
        "for each, and restart the session."
    )


def main() -> int:
    event = json.load(sys.stdin)
    root = os.environ.get("CLAUDE_PLUGIN_ROOT", "")
    core = Path(root, "standards", "core.md").read_text(encoding="utf-8")
    parts = [core.replace("{{PLUGIN_ROOT}}", root)]
    project = repo_root(event.get("cwd") or os.getcwd())
    parts.append(esp_reminder(project, root))

    warning = ""
    context_repo = os.environ.get("CLAUDE_PLUGIN_OPTION_CONTEXT_REPO_PATH")
    if context_repo:
        repo = Path(os.path.expanduser(context_repo))
        warning = stale_warning(repo)
        context = saved_context(repo, project.name)
        if context:
            parts.append(f"\n# Saved project context ({context[0]})\n")
            parts.append(context[1])
        else:
            parts.append(
                f"\nNo saved project context yet; a context checkpoint will add context/{project.name}.md "
                "to agentic-config through an MR."
            )
    if warning:
        parts.append(f"\n# Stale plugins\n{warning} Mention this to the user once.")

    out = {"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": "\n".join(parts)}}
    if warning:
        out["systemMessage"] = f"⚠ {warning}"
    print(json.dumps(out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
