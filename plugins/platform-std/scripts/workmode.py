"""Work mode: on when the agentic-config marketplace was installed from GitHub (the public
mirror used at work). Fails closed: only a source that resolves to a non-GitHub git origin
counts as home; anything unreadable or unknown is work mode."""

import json
import os
import re
import subprocess
from pathlib import Path

MARKETPLACE = "agentic-config"
GITHUB = re.compile(r"(^|[@/])github\.com([:/]|$)", re.I)


def _source() -> tuple[dict, str]:
    config = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude")
    known = json.loads((config / "plugins" / "known_marketplaces.json").read_text(encoding="utf-8"))
    entry = known[MARKETPLACE]
    return entry.get("source") or {}, entry.get("installLocation") or ""


def is_work_mode() -> bool:
    try:
        source, install_location = _source()
        if source.get("source") == "github":
            return True
        if GITHUB.search(str(source.get("url") or source.get("repo") or "")):
            return True
        folder = source.get("path") if source.get("source") == "directory" else install_location
        if not folder:
            return True
        origin = subprocess.run(
            ["git", "-C", os.path.expanduser(folder), "remote", "get-url", "origin"],
            capture_output=True,
            text=True,
            timeout=5,
        )
        url = origin.stdout.strip()
        return origin.returncode != 0 or not url or bool(GITHUB.search(url))
    except Exception:
        return True
