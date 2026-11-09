#!/usr/bin/env python3
"""UserPromptSubmit hook: once per session, when context usage >= threshold,
tell the user and have Claude ask whether to save a context checkpoint."""

import json
import os
import sys
from pathlib import Path

from workmode import is_work_mode

LARGE_WINDOW = 1_000_000


def context_tokens(transcript: Path) -> tuple[int, int]:
    """(latest, peak) context size from the transcript's assistant usage blocks."""
    try:
        lines = transcript.read_text(encoding="utf-8").splitlines()
    except OSError:
        return 0, 0
    sizes = []
    for line in lines:
        try:
            entry = json.loads(line)
        except ValueError:
            continue
        usage = (entry.get("message") or {}).get("usage") if entry.get("type") == "assistant" else None
        if usage:
            sizes.append(
                sum(
                    usage.get(k, 0) or 0
                    for k in ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens")
                )
            )
    return (sizes[-1], max(sizes)) if sizes else (0, 0)


def effective_window(configured: float, peak: int) -> float:
    # Hooks aren't told the model's window. A session that already held more tokens than
    # the configured window must be running the large one, so measure against that.
    return LARGE_WINDOW if peak > configured else configured


def main() -> int:
    event = json.load(sys.stdin)
    if event.get("agent_id"):  # only the main session / team lead checkpoints
        return 0
    if is_work_mode():  # nothing is saved from work sessions
        return 0
    threshold = float(os.environ.get("CLAUDE_PLUGIN_OPTION_CHECKPOINT_PCT") or 40)
    configured = float(os.environ.get("CLAUDE_PLUGIN_OPTION_CONTEXT_WINDOW_TOKENS") or 200000)
    used, peak = context_tokens(Path(event.get("transcript_path", "")))
    pct = 100 * used / effective_window(configured, peak)
    if pct < threshold:
        return 0

    marker_dir = Path(os.environ.get("CLAUDE_PLUGIN_DATA") or "/tmp") / "checkpoints"
    marker = marker_dir / f"{event.get('session_id', 'unknown')}.done"
    if marker.exists():
        return 0
    marker_dir.mkdir(parents=True, exist_ok=True)
    marker.touch()

    print(
        json.dumps(
            {
                "systemMessage": f"Context is at ~{pct:.0f}% (checkpoint threshold {threshold:.0f}%).",
                "hookSpecificOutput": {
                    "hookEventName": "UserPromptSubmit",
                    "additionalContext": (
                        f"Context usage is ~{pct:.0f}% (threshold {threshold:.0f}%). At the start of "
                        "your reply, tell the user this and ask whether to save a project-context "
                        "checkpoint now. Only if they agree, invoke the platform-std:context-checkpoint "
                        "skill. Then handle the user's prompt as usual."
                    ),
                },
            }
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
