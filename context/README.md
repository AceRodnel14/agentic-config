# Project context

One file per consuming repo: `<repo-name>.md`, written by the
`platform-std:context-checkpoint` skill and shipped as an `ai/context-<repo-name>` MR.
It replaces a `CLAUDE.md` in the consuming repo: platform-std's SessionStart hook loads it
automatically, from the last-fetched `origin/main` (no pull needed), falling back to the working tree.

Review these before committing: they must never contain secrets, tokens,
passwords, usernames, IPs, real account IDs, or the user's own domains and
hostnames (public or private). Use placeholders by kind (`<user>`, `<domain>`).
