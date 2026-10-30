# agentic-config
_Last checkpoint: 2026-10-29_

## Purpose
Central Claude Code plugin marketplace (`agentic-config`) for the user's repos, plus
`context/`, flattened per-repo context loaded into new sessions, and `research/`, rnd notes.

## Stack and layout
- `.claude-plugin/marketplace.json` lists five plugins under `plugins/`:
  - `platform-std` (always on): `standards/*.md` (`core.md` + domain files), `agents/`
    (orchestrator, reviewer, rnd, qa, backend, frontend, infra, rea), `settings.json`
    (orchestrator = main agent), `skills/` (context-checkpoint, esp-board),
    `hooks/hooks.json` + `scripts/*.py` (session_start, guard, context_checkpoint).
  - Mods (TSX hooks modules, `hooks/register.tsx` + `types/index.d.ts` + `tests/*.test.tsx`):
    `change-scope` (Changes pane, Bash delete guard, session delete trust), `agent-watch`
    (subagent band + pane), `burn-meter` (plan usage band/pane), `chime` (Windows-host tones).
- `templates/`: consuming-repo `settings.json`, app starters (`app/` Go, `app-web/` React),
  `user-settings.wsl.json`.
- `docs/internal-tls.md`: runbook for the internal self-signed wildcard cert.
- `.claude/skills/release/`: versioning + MR workflow for this repo.

## How to build, test, run
- Validate: `claude plugin validate .` (the `claude` binary is now on PATH in WSL).
- Python tests: `uv run --with pytest pytest tests`; lint: `uvx ruff check plugins tests`.
- Mod tests: `claude plugin test plugins/<mod>` (e.g. change-scope, 30 tests).
- Mod API types: written by the plugin-authoring skill; grep its `claude-code.d.ts` for events.
- CI (`.gitlab-ci.yml`): gitlab-actions `lint_all` and `sync_to_github_remove_sensitive`.

## Deploy target
GitLab (`gitlab.com`, pushed as the bot account), mirrored to GitHub. The user merges MRs;
after a merge: pull main, `claude plugin marketplace update agentic-config`, then
`claude plugin update <plugin>@agentic-config`, restart sessions.

## Conventions
- Keep every file small and focused; don't add agents, skills or plugins that weren't agreed.
- No secrets, tokens, private hostnames or real account IDs anywhere (the repo is mirrored to GitHub).
- Validate with `claude plugin validate .` before committing.
- Ship via the `release` skill: branch `ai/<version>`, CHANGELOG section per version,
  `AI-ed: ` commits and MR title, MR via push options. Never push to main or merge.
- An unmerged `ai/<version>` branch takes further changes into its open MR (same version).
- Context MRs: `ai/context-<repo>` from a worktree; no CHANGELOG, no version bump.
- Plugin `version` = repo version on release.
- Team flow: orchestrator plans; reviewer briefs, reviews everything and finalises MRs;
  orchestrator does ownerless work (this repo's plugins, skills, docs).
- Commands for the user: one `bash` block, one command per line, no `&&`.

## Decisions and rationale
- Plugin CLAUDE.md isn't loaded, so standards are injected by a SessionStart hook.
- No hook exposes context %, so the checkpoint hook reads usage from the transcript.
- Trust is marked by `AGENTIC_TRUSTED_HOST=1` in this WSL's user settings only.
- change-scope delete trust (0.3.6): approving one in-cwd delete ask lets later in-cwd
  deletes run without a prompt (main loop and teammates) until the user's last message is
  over 30 min old. Limited to delete-only commands with resolved paths and a Bash
  `description`; never overrides another rule/hook/plugin ask; denies unchanged. Approval
  is detected as `tool.call` firing for an asked `tool_use_id`. The trusted call's note
  reaches the model via `tool.call` result `context`. Hook asks are the person's (no
  classifier settles them), so auto mode can't grant trust.
- The desktop permission dialog can't be customised; hook asks only offer "Allow once".
- "Delete only files the task works on" is a written rule only (user chose not to enforce).
- No root `CLAUDE.md` here either (migrated into this file 2026-10-29): this file is the only
  project context, so it depends on platform-std's SessionStart hook working.
- Frontend default React + TS + Vite; ESP UIs plain HTML/JS. IaC: OpenTofu with
  GitLab-managed HTTP state. All builds amd64 + arm64.

## Current work
- 0.3.6 open as MR 20 (task-scope rule, browser work, change-scope session delete trust,
  command-block rule). Waiting for the user to merge.
- Open: confirm in a real desktop session that the user's messages arrive with origin
  `composer`/`sdk` (else trust would never renew); user will test after merging.
- Untracked `research/*.md` notes (discord-teams-webhooks, self-signed-tls-chrome,
  traefik-docker-compose-edge) are not in any MR yet.

## Gotchas
- `docker` in WSL is Docker Desktop's Windows binary; user approved its use.
- ESP: PlatformIO via uv; boards reach WSL via usbipd-win; `esp-board` skill unlocks
  device commands per session.
- `/mnt/` access is denied (guard + settings deny rules).
- `glab` is installed but not logged in; MRs use push options.
- Trusted WSL only: free to download/install and use sudo.
- Browser tasks: WSL Google Chrome, visible via WSLg when the user asks; headed
  Playwright as fallback. Logins: pause, tell the user, wait.
- Mod tests: the test `$` has no `$.state`; seed state with `on('state.get', ...)`, and
  `$.clock.now()` needs `mock.clock(on, ...)`. An unmocked clock makes the guard's
  `.catch` ask.
- Sessions run a 1M context window (`context_window_tokens` plugin option).
