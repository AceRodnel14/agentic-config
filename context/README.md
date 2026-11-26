# Project context

One file per consuming repo: `<repo-name>.md`, written by the
`platform-std:context-checkpoint` skill and shipped as an `ai/context-<repo-name>` MR.
Keep project instructions in the consuming repo's `AGENTS.md`. Platform-std's
SessionStart hooks load the note's `## Session summary` and a pointer to the full
note. Use roughly 150 words for purpose, entry points, verification commands, and
constraints that apply across the repo. For older notes the hooks use the Purpose,
How to build, test, run, and Conventions sections when present.

The source is the last-fetched `origin/main`, with the working tree as a fallback.
Read relevant sections of the full note for task-specific decisions and gotchas.

Review these before committing: they must never contain secrets, tokens,
passwords, usernames, IPs, real account IDs, or the user's own domains and
hostnames (public or private). Use placeholders by kind (`<user>`, `<domain>`).
