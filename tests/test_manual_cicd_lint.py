"""The app template ships manual_cicd_lint.sh: executable, bash, and naming the gitlab-actions
commit it mirrors (gitlab-ci.md "Local CI lint")."""

import os
import re
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "templates" / "app" / "manual_cicd_lint.sh"


def test_script_exists_and_is_executable():
    assert SCRIPT.is_file()
    assert os.access(SCRIPT, os.X_OK)


def test_script_is_bash_and_names_mirrored_commit():
    text = SCRIPT.read_text()
    assert text.startswith("#!/usr/bin/env bash\n")
    assert re.search(r"gitlab-actions .*@ [0-9a-f]{7,}", text)


def test_dockerignore_excludes_script():
    lines = (SCRIPT.parent / ".dockerignore").read_text().splitlines()
    assert "manual_cicd_lint.sh" in lines
