"""Fake Claude config dirs for work-mode detection: known_marketplaces.json + a clone with an origin."""

import atexit
import json
import shutil
import subprocess
import tempfile
from pathlib import Path

HOME_ORIGIN = "https://gitlab.example.invalid/owner/agentic-config.git"


def make_config(config: Path, origin: str | None = HOME_ORIGIN, source: dict | None = None) -> Path:
    """Write config/plugins/known_marketplaces.json; a directory source points at a git clone with `origin`."""
    clone = config / "clone"
    clone.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "init", "-q", str(clone)], check=True)
    if origin:
        subprocess.run(["git", "-C", str(clone), "remote", "add", "origin", origin], check=True)
    entry = {"source": source or {"source": "directory", "path": str(clone)}, "installLocation": str(clone)}
    (config / "plugins").mkdir(parents=True, exist_ok=True)
    (config / "plugins/known_marketplaces.json").write_text(json.dumps({"agentic-config": entry}))
    return config


# Home mode for tests that aren't about work mode (without it they'd read the real ~/.claude).
HOME_CONFIG = str(make_config(Path(tempfile.mkdtemp(prefix="home-config-"))))
atexit.register(shutil.rmtree, HOME_CONFIG, True)
