"""Smoke tests for the context-checkpoint hook: fake transcript in, notice (or not) out."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

HOOK = Path(__file__).resolve().parents[1] / "adapters/claude/platform-std/scripts/context_checkpoint.py"


def run_hook(tmp_path: Path, sizes: list[int] | None, window: int) -> str:
    transcript = tmp_path / "t.jsonl"
    if sizes is not None:
        transcript.write_text(
            "\n".join(
                json.dumps(
                    {"type": "assistant", "message": {"usage": {"input_tokens": 2, "cache_read_input_tokens": s}}}
                )
                for s in sizes
            )
        )
    event = {"session_id": "session", "transcript_path": str(transcript)}
    env = {
        "PATH": "/usr/bin:/bin",
        "CLAUDE_PLUGIN_DATA": str(tmp_path / "data"),
        "CLAUDE_PLUGIN_OPTION_CHECKPOINT_PCT": "40",
        "CLAUDE_PLUGIN_OPTION_CONTEXT_WINDOW_TOKENS": str(window),
    }
    out = subprocess.run(
        [sys.executable, str(HOOK)], input=json.dumps(event), capture_output=True, text=True, env=env, check=True
    ).stdout
    return json.loads(out)["systemMessage"] if out else ""


@pytest.mark.parametrize(
    ("sizes", "window", "expected"),
    [
        ([50_000, 90_000], 200_000, "~45%"),  # small window, over threshold
        ([50_000, 60_000], 200_000, ""),  # small window, under threshold
        ([150_000, 250_000, 136_000], 200_000, ""),  # peak > 200k: really 1M, 136k is ~14%
        ([300_000, 450_000], 200_000, "~45%"),  # 1M inferred, over threshold
        ([136_000], 1_000_000, ""),  # configured 1M
    ],
)
def test_checkpoint_notice(tmp_path: Path, sizes: list[int], window: int, expected: str) -> None:
    message = run_hook(tmp_path, sizes, window)
    assert (expected in message) if expected else message == ""


def test_notice_only_once_per_session(tmp_path: Path) -> None:
    assert run_hook(tmp_path, [90_000], 200_000)
    (tmp_path / "t.jsonl").write_bytes(b"\xff")
    assert run_hook(tmp_path, None, 200_000) == ""
