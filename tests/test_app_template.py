"""The Go app templates compile and pass their own tests, backend-only and with the web overlay.
Skipped where Go isn't installed (CI's Python image); the web UI itself is checked by CI's npm job."""

import shutil
import subprocess
from pathlib import Path

import pytest

TEMPLATES = Path(__file__).resolve().parents[1] / "templates"

pytestmark = pytest.mark.skipif(shutil.which("go") is None, reason="go not installed")


def scaffold(dest: Path, web: bool) -> Path:
    shutil.copytree(TEMPLATES / "app", dest, ignore=shutil.ignore_patterns("node_modules", "dist"))
    if web:
        shutil.copytree(TEMPLATES / "app-web", dest, dirs_exist_ok=True, ignore=shutil.ignore_patterns("node_modules"))
        (dest / "web/dist").mkdir(parents=True)
        (dest / "web/dist/.keep").touch()
    (dest / "go.mod.tmpl").rename(dest / "go.mod")
    return dest


@pytest.mark.parametrize("web", [False, True], ids=["backend", "backend+web"])
def test_go_template(tmp_path: Path, web: bool) -> None:
    app = scaffold(tmp_path / "app", web)
    for cmd in (["go", "vet", "./..."], ["go", "test", "./..."]):
        result = subprocess.run(cmd, cwd=app, capture_output=True, text=True, timeout=300)
        assert result.returncode == 0, result.stdout + result.stderr
