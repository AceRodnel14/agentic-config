# agentic-config
_Last checkpoint: 2026-11-09_

## Purpose
Central Claude Code plugin marketplace (`agentic-config`) for the user's repos, plus
`context/`, flattened per-repo context loaded into new sessions, and `research/`, rnd notes.

## Stack and layout
- `.claude-plugin/marketplace.json` lists five plugins under `plugins/`:
  - `platform-std` (always on): `standards/*.md` (`core.md`, `apps.md`, `frontend.md`, ...),
    `agents/` (orchestrator, reviewer, rnd, qa, backend, frontend, infra, rea), `settings.json`
    (orchestrator = main agent), `skills/` (context-checkpoint, esp-board),
    `hooks/hooks.json` + `scripts/*.py` (session_start, guard, context_checkpoint, workmode).
  - Mods (TSX hooks modules, `hooks/register.tsx` + `types/index.d.ts` + `tests/*.test.tsx`):
    `change-scope` (Changes pane, Bash delete guard, session delete trust), `agent-watch`
    (subagent band + Agents pane; `hooks/crabs.ts`, `hooks/pricing.ts`), `burn-meter` (plan
    usage band/pane), `chime` (Windows-host tones).
- `templates/`: consuming-repo `settings.json`, `user-settings.wsl.json`, and app starters
  copied in this order: `app/` (Go), `app-web/` (React UI: theme, Menu > Appearance, ESLint),
  then optional `app-accounts/` (users, sessions, master key, Postgres compose, own README),
  `app-accounts-web/` (its UI), `app-backup-all/` (needs accounts). Overlays ship no go.mod;
  apps.md lists the pinned `go get` lines.
- `docs/internal-tls.md`: runbook for the internal self-signed wildcard cert.
- `.claude/skills/release/`: versioning + MR workflow for this repo.

## How to build, test, run
- Validate: `claude plugin validate .` (the `claude` binary is on PATH in WSL).
- Python tests: `uv run --with pytest pytest tests` (system python has no pytest);
  lint: `uvx ruff check plugins tests`. Hook tests pin home mode with a fake
  `CLAUDE_CONFIG_DIR` (`tests/marketplace.py` `HOME_CONFIG`/`make_config`); without it they'd
  read the real `~/.claude`. Template store tests need `TEST_DATABASE_URL`
  (throwaway `postgres:18-alpine`), else they skip.
- Mod tests: `claude plugin test plugins/<mod>` (agent-watch 7, change-scope 30).
- Mod UI previews: system Node has no TypeScript support; run a scratch script that imports a
  mod's `.ts` with `npx -y tsx@4.19.2 <script>.ts` (e.g. to render crab sizes to HTML).
- Mod API types: written by the plugin-authoring skill; grep its `claude-code.d.ts`. Type-check
  with a current TypeScript (`npx -y -p typescript@5.9.3 tsc`); the system `tsc` is too old.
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
- Context MRs: one save = one MR, `ai/context-<repo>` (several repos: `ai/context-<YYYY-MM-DD>`),
  from a git worktree in the scratchpad (never the user's checkout, no temp clones), allowed
  from any repo's session after the user agrees; a save touching a file an open
  `ai/context-*` MR already changes joins that MR; no CHANGELOG, no version bump.
- Plugin `version` = repo version on release.
- Team flow: orchestrator plans; reviewer briefs, reviews everything and finalises MRs;
  orchestrator does ownerless work (this repo's plugins, mods, skills, docs).
- Agent models: backend, frontend, infra, qa, rnd on Sonnet; orchestrator, reviewer, rea on Opus.
- Commands for the user: one `bash` block, one command per line, no `&&`.
- QA levels (0.3.13): default functional check ("basic test"): the app starts from its
  `docker-compose.yml` with `.env.example` defaults, and only what the changed files touch is
  checked against the requirements. Regression test = extensive test (full plan, whole suite,
  smoke) only on the user's yes; the orchestrator asks after each MR push and before qa on
  upgrades. Deployment-only changes get no QA.

## Decisions and rationale
- Plugin CLAUDE.md isn't loaded, so standards are injected by a SessionStart hook.
- The saved context on `origin/main` is the official source; local auto-memory is read too,
  but the context file wins. At session start the orchestrator compares them and checks the
  project's `origin/main` code to see which is stale (stale context: offer a save; stale
  memory: fix it and tell the user).
- No hook exposes context %, so the checkpoint hook reads usage from the transcript.
- Trust is marked by `AGENTIC_TRUSTED_HOST=1` in this WSL's user settings only.
- change-scope delete trust (0.3.6): approving one in-cwd delete ask lets later in-cwd
  deletes run without a prompt until the user's last message is over 30 min old. Delete-only
  commands with resolved paths and a Bash `description`; never overrides another ask.
- The desktop permission dialog can't be customised; hook asks only offer "Allow once".
- change-scope trust: approval is detected as `tool.call` firing for an asked `tool_use_id`;
  hook asks are the person's (no classifier settles them), so auto mode can't grant trust.
- "Delete only files the task works on" is a written rule only (user chose not to enforce).
- Work mode (0.3.16): the user's work machine installs from the GitHub mirror; work repos are
  on Bitbucket. `scripts/workmode.py` reads `known_marketplaces.json` (`agentic-config` source,
  else the clone's `origin`) and fails closed: only a non-GitHub git origin counts as home.
  In work mode agents only edit the working tree: the guard denies git history commands (also
  inside `bash -c`/`eval`/`( )`/`find -exec`), PR/MR creation (gh/glab/bb CLI, PR APIs),
  worktrees and worktree/remote agents, writes to the agentic-config checkout, Artifact
  publish and data/comment writes, and every `mcp__*` tool whose name isn't a read verb.
  No context checkpoints or research notes; the reviewer reviews the uncommitted diff and
  reports in chat (no commit message or PR text); the user commits and opens the PR.
  It's a safety net, not a sandbox (obfuscated `$g push` isn't parsed); `grep "git push"`
  is a known false deny at work.
- ESP UIs are plain HTML/JS. IaC: OpenTofu with GitLab-managed HTTP state. All builds amd64 + arm64.
- No root `CLAUDE.md` in any repo, this one included: context lives in `context/<repo>.md`.
- App stack (apps.md): Go + React/TS/Vite, Postgres + pgx the default DB, distroless runtime
  (alpine only for a CLI tool), TypeScript pinned `~6.0` until typescript-eslint supports 7.
  The template code was lifted from certifire (passman is legacy, updated later). The reviewer
  decides per new app whether it needs users and backup-all, asking the user when unsaid.
- Template brute-force protection is certifire's, kept on purpose: 5 failures per username +
  client address in 5 min lock that pair; login, change password and the admin master-key check
  share it; no overall per-IP limit.
- Theme: light by default, one brand hue per app (`DEFAULT_HUE`); Appearance opens from the
  top-right menu (per browser) or the user dropdown (per user with accounts).
- agent-watch Agents pane: our own crab sprites, a fixed costume + colour per teammate,
  short names, live model, context % (subagent model's own window) and an estimated API cost
  from a dated price table (`hooks/pricing.ts`). Savvy Progress / crab-cam were researched and
  not adopted (research/claude-code-progress-mods.md). The band and burn-meter stay untouched.
- agent-watch layout (0.3.9, user-approved from an HTML preview): crab 6x8 CSS px per cell
  (96x80, `SCALE_X`/`SCALE_Y` in `hooks/crabs.ts`, `preserveAspectRatio="none"`); five lines
  per agent row: name + elapsed, progress bar, tools + last tool, model + ctx (+ bg), cost
  estimate. The header's orchestrator crab stays the same big size (user's choice); `room`
  reserves ~6 rows for the header and 5 per agent.

## Current work
- Up to 0.3.15 merged (0.3.14: `manual_cicd_lint.sh` local CI lint; 0.3.15: MongoDB in
  apps.md, API 404/405 in the app templates).
- 0.3.16 work mode in MR !50 (`ai/0.3.16`), with this context save in the same MR; a
  regression test (GitHub vs GitLab installs, home behaviour unchanged) was requested before merge.
- Possible later hardening: run the git-history regex on `-c`/`eval` text after unquoting
  (`eval 'gi''t push'` still passes).
- Check the 96x80 crab live in the desktop app (non-uniform SVG stretch is confirmed only
  from the types) and the text crab in the terminal.
- Open: confirm in a real desktop session that the user's messages arrive with origin
  `composer`/`sdk` (else change-scope trust would never renew).
- Keep `hooks/pricing.ts` prices current (dated 2026-10-06).

## Gotchas
- `docker` in WSL is Docker Desktop's Windows binary; user approved its use.
- ESP: PlatformIO via uv; boards reach WSL via usbipd-win; `esp-board` skill unlocks
  device commands per session.
- `/mnt/` access is denied (guard + settings deny rules).
- The home guard's commit-prefix check matches "git ... commit" anywhere in a Bash command
  (heredoc and sed text too): make such file edits with Edit/Write, not shell scripts.
- `glab` works for reading MRs; MRs are created and updated with push options.
- Trusted WSL only: free to download/install and use sudo.
- Browser tasks: WSL Google Chrome, visible via WSLg when the user asks; headed
  Playwright as fallback. Logins: pause, tell the user, wait.
- Mod tests: the test `$` has no `$.state`; seed state with `on('state.get', ...)`, and
  `$.clock.now()` needs `mock.clock(on, ...)` (an unmocked clock makes the guard's `.catch` ask).
  A `$` stand-in answers `{ value: ... }`.
  `turn.step` streams: its hook is an `async function*` with `yield* next(e)`.
- `find()` in mod tests returns a falsy non-undefined when nothing matches: use toBeFalsy.
- Sessions run a 1M context window (`context_window_tokens` plugin option).
