---
description: Save a flattened snapshot of the current project's context (purpose, architecture, conventions, decisions, current work) into the central agentic-config repo so new sessions can start from it. Use only after the user agrees to save a checkpoint (they're asked when context reaches the threshold), or when they ask to save/flatten project context.
---

Write or update the project context file at:

`${user_config.context_repo_path}/context/<repo-name>.md`

`<repo-name>` is the basename of the current git repo root (`git rev-parse --show-toplevel`).

If the file exists, read it first and merge: keep still-true facts, correct stale ones,
drop finished work. Keep it under ~150 lines. Use exactly these sections:

```
# <repo-name>
_Last checkpoint: <YYYY-MM-DD>_

## Purpose
## Stack and layout        (languages, frameworks, key dirs, entry points)
## How to build, test, run  (exact commands)
## Deploy target            (bare metal / Docker / k8s / LXC, environments)
## Conventions              (only those not already in the repo's CLAUDE.md)
## Decisions and rationale
## Current work             (goal, status, next steps, open questions)
## Gotchas
```

Rules:
- Write only the current repo's file; never read or edit other projects' context files
  unless the user asks.
- Facts only, no transcripts. Prefer `path:line` pointers over pasted code.
- Never write secrets, tokens, hostnames of private systems, or real account IDs.
- Don't commit or push the agentic-config repo; tell the user the file path you wrote.
- After writing, say in one line that context was saved, then continue the user's request.
