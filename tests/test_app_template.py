"""The Go app templates compile and pass their own tests in every overlay combination, and the
overlays never silently overwrite each other's files. Skipped where Go isn't installed (CI's Python
image); the web UI itself is checked by CI's npm job. The combos need the network the first time
(Go module downloads) and run the store tests only when TEST_DATABASE_URL points at a Postgres."""

import os
import shutil
import subprocess
from pathlib import Path

import pytest

TEMPLATES = Path(__file__).resolve().parents[1] / "templates"
IGNORE = shutil.ignore_patterns("node_modules", "dist")

# Copy order: later overlays may replace earlier files, but only the ones listed here.
LAYERS = ["app", "app-web", "app-accounts", "app-accounts-web", "app-backup-all"]
ALLOWED_REPLACEMENTS = {
    "app-web": {"Dockerfile", ".gitlab-ci.yml"},
    "app-accounts": {
        "internal/server/server.go",
        "internal/server/config.go",
        "internal/server/server_test.go",
        "cmd/app/main.go",
        "docker-compose.yml",
        ".env.example",
        "README.md",
        "dockerdesc.md",
    },
    "app-accounts-web": {"web/src/App.tsx", "web/src/api.ts", "web/src/api.test.ts"},
    "app-backup-all": set(),
}

# Pinned dependencies each overlay adds (overlays ship no go.mod/go.sum).
DEPS = {
    "app-accounts": [
        "github.com/jackc/pgx/v5@v5.11.0",
        "golang.org/x/crypto@v0.58.0",
        "golang.org/x/term@v0.47.0",
    ],
    "app-backup-all": ["github.com/yeka/zip@v0.0.0-20231116150916-03d6312748a9"],
}

COMBOS = {
    "app": ["app"],
    "app+web": ["app", "app-web"],
    "app+accounts": ["app", "app-accounts"],
    "app+web+accounts+accounts-web": ["app", "app-web", "app-accounts", "app-accounts-web"],
    "app+accounts+backup-all": ["app", "app-accounts", "app-backup-all"],
}

pytestmark = pytest.mark.skipif(shutil.which("go") is None, reason="go not installed")


def overlay_files(name: str) -> set[str]:
    root = TEMPLATES / name
    return {
        str(p.relative_to(root))
        for p in root.rglob("*")
        if p.is_file() and not {"node_modules", "dist"} & set(p.relative_to(root).parts)
    }


def scaffold(dest: Path, layers: list[str]) -> Path:
    for name in layers:
        shutil.copytree(TEMPLATES / name, dest, dirs_exist_ok=True, ignore=IGNORE)
    if "app-web" in layers:
        (dest / "web/dist").mkdir(parents=True, exist_ok=True)
        (dest / "web/dist/.keep").touch()
    (dest / "go.mod.tmpl").rename(dest / "go.mod")
    return dest


def run(cmd: list[str], cwd: Path, **env: str) -> None:
    result = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=600, env={**os.environ, **env})
    assert result.returncode == 0, f"{' '.join(cmd)}\n{result.stdout}{result.stderr}"


@pytest.mark.parametrize("combo", COMBOS, ids=list(COMBOS))
def test_go_template(tmp_path: Path, combo: str) -> None:
    layers = COMBOS[combo]
    missing = [n for n in layers if not (TEMPLATES / n).is_dir()]
    if missing:
        pytest.skip(f"overlay not there yet: {missing}")
    app = scaffold(tmp_path / "app", layers)
    deps = [d for n in layers for d in DEPS.get(n, [])]
    if deps:
        run(["go", "get", *deps], app)
        run(["go", "mod", "tidy"], app)
    run(["go", "vet", "./..."], app)
    run(["go", "test", "./..."], app)
    run(["go", "build", "./..."], app, GOARCH="arm64", CGO_ENABLED="0")


def test_overlays_only_replace_allowed_files() -> None:
    seen: set[str] = set()
    for name in LAYERS:
        if not (TEMPLATES / name).is_dir():
            continue
        files = overlay_files(name)
        unexpected = (files & seen) - ALLOWED_REPLACEMENTS.get(name, set())
        assert not unexpected, f"{name} replaces files it may not: {sorted(unexpected)}"
        seen |= files


def test_every_allowed_replacement_exists() -> None:
    """A stale allowance would hide a real collision later."""
    seen: set[str] = set()
    for name in LAYERS:
        if not (TEMPLATES / name).is_dir():
            continue
        files = overlay_files(name)
        stale = ALLOWED_REPLACEMENTS.get(name, set()) - (files & seen)
        assert not stale, f"{name} no longer replaces: {sorted(stale)}"
        seen |= files
