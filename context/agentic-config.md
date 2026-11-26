# agentic-config
_Last checkpoint: 2026-11-25_

## Purpose
The user's shared workflow, standards and project context for Codex, Claude Code
(plugin marketplace `agentic-config`), Kiro CLI v3 and Google Antigravity
(experimental). Also holds `context/` (flattened per-repo context loaded into new sessions)
and `research/` (rnd notes).

## Stack and layout
- Root `AGENTS.md` defines the shared workflow. `CLAUDE.md` imports it. The builder
  publishes a workflow reference for installed orchestrators to use on a handoff
  when the consuming repo lacks its own workflow.
- Since 1.0.0 (MR !65): one tool-agnostic source in `core/`, generated per tool by `build.py`.
  - `core/standards/*.md` (`core.md`, `apps.md`, `frontend.md`, ...), `core/roles/*.md`
    (orchestrator, reviewer, rnd, qa, backend, frontend, infra, rea; front matter name,
    description, model opus|sonnet), `core/scripts/guard_rules.py` (`check(Call) -> (decision,
    reason)`, never raises, errors deny) and `core/scripts/context.py` (saved context lookup).
  - Core text uses `{{STANDARDS}}/<name>.md` and neutral wording ("the tool's question prompt",
    "local agent memory"); tool specifics live in per-tool notes appended to `core.md`.
  - `build.py` (stdlib; `--check`, `--tool`, `--out`) + `adapters/<tool>/mapping.json` ->
    committed trees; fails on anything unmapped, leftover tokens, BOM/CR.
- `adapters/claude/`: `source/platform-std/` (hand-written plugin.json, settings.json, hooks,
  skills context-checkpoint and esp-board, scripts session_start / guard entry /
  context_checkpoint, `notes/core-claude.md`) -> GENERATED `platform-std/`. Mods (TSX hooks
  modules, hand-written, not built): `change-scope` (Changes pane, delete guard, session delete
  trust), `agent-watch` (subagent band + Agents pane; `hooks/crabs.ts`, `hooks/pricing.ts`),
  `burn-meter` (plan usage band/pane), `chime` (Windows-host tones).
- `adapters/kiro/`: mapping, `scripts/` (kiro_guard: exit 2 blocks, asks become denies, fails
  closed; kiro_session_start prints saved context), `extra/steering/platform-std-kiro.md`
  (appended to core) -> `generated/` (mirrors `~/.kiro`: agents, steering, hooks, platform-std/).
- `adapters/antigravity/`: same shape -> `generated/` (mirrors `~/.gemini/config`: rules with
  `core` `always_on` and domain rules on `glob`/`model_decision`, 8 agents with `mainAgent`
  orchestrator, `model: inherit`, explicit `tools`, `commandExecutionPolicy: eager` on all 8
  agents, root `hooks.json` matching IDE + App/CLI file/shell + browser/MCP tools,
  platform-std/). Guard prints deny/ask/allow JSON, fails closed, extracts paths from known path
  keys and `file://` URLs (incl. `call_mcp_tool` `Arguments`); session start returns
  `injectSteps`.
- `install.sh claude|kiro|antigravity`: refuses a stale build; copies (no symlinks), fills
  `{{KIRO_HOME}}`/`{{AGY_HOME}}`/`{{CONTEXT_REPO}}`, writes only changes, prunes stale
  `platform-std-*`, never edits tool settings/permissions/MCP; stops on a foreign Antigravity
  `hooks.json`. `claude` mode runs marketplace add/update and plugin install/updates.
- `install.sh codex` updates a managed section in the active instructions file under
  `CODEX_HOME` (default `~/.codex`). `uninstall.sh <tool>` removes the user installation
  for any of the four tools. The Codex section and Antigravity's named hooks can be
  removed while retaining unrelated instructions or hooks.
- `templates/`: consuming-repo `settings.json`, `user-settings.wsl.json`, and app starters
  copied in this order: `app/` (Go), `app-web/` (React UI), then optional `app-accounts/`,
  `app-accounts-web/`, `app-backup-all/`. Overlays ship no go.mod; apps.md lists the `go get` lines.
- `docs/internal-tls.md`: runbook for the internal self-signed wildcard cert.
- `.claude/skills/release/`: versioning + MR workflow for this repo.

## How to build, test, run
- After changing `AGENTS.md` or files under `core/` or `adapters/`: `python3 build.py`, commit the generated
  trees with it; `python3 build.py --check` (also run by `tests/test_build.py`).
- Tests: `uv run --with pytest pytest tests` (375 at 1.0.3; run twice), stdlib only.
  Lint: `uvx ruff check .`, `uvx ruff format --check .`, `shellcheck install.sh uninstall.sh`.
- `claude plugin validate .`; mods: `claude plugin test adapters/claude/<mod>`
  (agent-watch 7, change-scope 30, burn-meter 7, chime 7).
- Install into a temp home for checks: `HOME=<tmp> KIRO_HOME=<tmp>/.kiro bash install.sh kiro`
  (same with `AGY_HOME` for antigravity); probe guards by piping hook JSON into the installed
  scripts.
- Mod UI previews: run a scratch `.ts` with `npx -y tsx@4.19.2`; type-check with
  `npx -y -p typescript@5.9.3 tsc` (the system `tsc` is too old).
- Template store tests need `TEST_DATABASE_URL` (throwaway `postgres:18-alpine`), else skip.
- CI (`.gitlab-ci.yml`): gitlab-actions `lint_all` and `sync_to_github_remove_sensitive`.

## Deploy target
GitLab (`gitlab.com`), mirrored to GitHub. The user merges MRs. The user's Claude Code
marketplace is a directory source (local clone): plugins are read live from the folder, so
after a merge it's `git -C <clone> switch main`, `git -C <clone> pull --ff-only`, then restart
or `/reload-plugins` (`plugin update` does nothing for directory sources). Git-sourced
marketplaces: `marketplace update` + `plugin update` per plugin. Kiro/Antigravity: rerun
`install.sh <tool>` (Kiro: `kiro-cli settings --global chat.defaultAgent platform-std-orchestrator`).

## Conventions
- Edit `core/` and `adapters/<tool>/{source,scripts,extra,mapping.json}`; never hand-edit
  generated trees. One owner per file in team work.
- Keep every file small; don't add agents, skills or plugins that weren't agreed.
- No secrets, tokens, private hostnames or real account IDs anywhere (mirrored to GitHub).
- Ship via the `release` skill: branch `ai/<version>`, CHANGELOG section per version,
  `AI-ed: ` commits and MR title, MR via push options. Never push to main or merge.
  An unmerged `ai/<version>` branch takes further changes into its open MR.
- Plugin `version` = repo version on release (platform-std's in `adapters/claude/source/`).
- Context MRs: one save = one MR (`ai/context-<repo>`), from a worktree in the scratchpad,
  no CHANGELOG, no version bump.
- Main session implements and verifies routine work. A requested handoff goes to one
  bounded executor by default. The main session reviews and integrates its result.
- Agent models: orchestrator, backend, frontend, infra, qa, rnd on Sonnet; reviewer and rea on Opus
  (Kiro `claude-opus-5.5`/`claude-sonnet-5.5`, unverified; Antigravity all 8 on `inherit` so
  subagents follow the active session model across Claude 5.5 and manual Gemini 4 Neon switches —
  `agy 1.5.16` accepts only `inherit`/`pro`/`flash`/`flash_lite` in `agents/*.md`).
- README credit line: `_Developed with assistance from AI (<model> in <tool>)._`, entries added.
- Delegated QA checks changed behavior. Full regression testing is available on request.

## Decisions and rationale
- Monorepo over separate per-tool repos: one MR updates every tool, one version (1.0.0).
- Standards are injected at session start (Claude SessionStart hook; Kiro steering + hook
  stdout; Antigravity always-on rule + `injectSteps`). Hooks load the project context
  summary and a pointer to the full note. The saved context on `origin/main` takes
  precedence over local agent memory.
- Repository instructions can live in `AGENTS.md`. Saved project facts live in
  `context/<repo>.md`.
- Guard blocks when one of its own rules crashes, in every tool (user decision, 1.0.0).
- Stale-plugin warning: directory marketplaces warn only when the clone is behind `origin/main`.
- Context checkpoint, esp-board and the mods stay Claude-only. Kiro/Antigravity installs never
  write user settings; the Antigravity CLI `permissions.deny` is an optional manual step.
- Kiro: deny rules in agent-scope `permissions`, no user `permissions.yaml`; subagents report to
  the lead only. Antigravity: plain files, not an `agy` plugin; one guard hook only.
- Trust is marked by `AGENTIC_TRUSTED_HOST=1` in this WSL's user settings only; Kiro and
  Antigravity leave the trusted-host rule to their own approval settings.
- change-scope delete trust: approving one in-cwd delete lets later in-cwd deletes run without a
  prompt until the user's last message is over 30 min old; never overrides another ask.
- "Delete only files the task works on" is a written rule only (user chose not to enforce).
- ESP UIs are plain HTML/JS. IaC: OpenTofu with GitLab-managed HTTP state. Builds amd64 + arm64.
- App stack (apps.md): Go + React/TS/Vite, Postgres + pgx, distroless runtime, TypeScript
  `~6.0`; template code lifted from certifire; brute-force lock per username + client address.
- agent-watch: own crab sprites, 96x80 crab (6x8 px cells), five lines per agent row; dated
  price table in `hooks/pricing.ts`.

## Current work
- 1.0.0 multi-tool restructure merged (MR !65), 1.0.1 CI alpine bash skip merged (MR !66),
  1.0.2 compact reply rules + token-reduction note merged.
- 1.0.3 (MR !74): `core.md` + `core/scripts/guard_rules.py` enforce delete boundaries across all
  three tools (deletions allowed only inside the active project directory or temp folders
  `/tmp`, `$TMPDIR`, session scratchpad; never project/temp root or temp-root globs; outside
  deletes denied so the agent hands the command to the user) and state baseline orchestrator +
  subagent capabilities (workspace/temp read/write, shell incl. Docker on trusted WSL, WSL
  Chrome); `adapters/antigravity/` sets `model: inherit` on all 8 agents, upgrades domain rules to
  `trigger: glob` (`go`, `python`, `terraform` with comma-separated `globs` strings) and
  `trigger: model_decision` (`apps`, `containers`, `embedded`, `frontend`, `gitlab-ci`), adds
  explicit `tools` (`read_file`, `write_file`, `edit_file`, `run_command`, `search_web`,
  `send_message`, `manage_task`, `schedule`, plus `invoke_subagent` on orchestrator/qa/rea and
  team/UI tools on orchestrator) and `commandExecutionPolicy: eager` on all 8 agents (for
  git/MR, Docker, `uv` and WSL Chrome via Playwright/CDP since sandbox unmounts `/opt` and hides
  WSLg sockets) after live Antigravity IDE checks confirmed omitted `tools:` falls back to 6
  read-only/misc tools, documents browser tracking + secret redaction (`core.md`) and ESP32
  guard rules, updates `hooks.json` + `antigravity_guard.py` for IDE tool names, path-key-only
  extraction and browser/MCP `file://` URL guards, and adds Kiro `sandbox_network`/`fs_read`
  Chrome allows (`agy 1.5.16` strict validation passes 8 agents + 9 rules).
- User checks on real installs: Kiro (hook fires with real `tool_name`, exit 2 blocks,
  SessionStart stdout reaches context, model IDs via `--list-models`); Antigravity IDE live
  checks confirmed always-on rules, SessionStart `injectSteps`, `run_command` PreToolUse deny,
  explicit `tools:` reload on subagents, and sandbox `.git/` read-only + network isolation — still
  open: hook crash/timeout behaviour, App/CLI acceptance of IDE `tools:` names, deny under
  eager/auto/Turbo, `allow` not loosening review, SessionStart for subagents, global
  `glob`/`model_decision` auto-firing inside `invoke_subagent`, `Orchestrator` mode `inherit`.
- The user checks `.substitute` mappings keyed on `plugins/...` paths (now `adapters/claude/...`).
- Older open items: check the 96x80 crab live in the desktop app; confirm the user's messages
  arrive with origin `composer`/`sdk` (change-scope trust renewal); keep `hooks/pricing.ts` current.

## Gotchas
- Antigravity IDE: omitting `tools:` in `~/.gemini/config/agents/*.md` restricts custom agents to
  6 baseline read-only/misc tools (`read_file`, `search_web`, `generate_image`, `send_message`,
  `schedule`, `manage_task`), and IDE uses `read_file`/`write_file`/`edit_file` (not
  `view_file`/`write_to_file`/`replace_file_content`). After `./install.sh antigravity`, allow a
  moment for the IDE's file watcher to reload updated agent files.
- Antigravity sandbox (`commandExecutionPolicy: sandbox`): mounts `.git/` and
  `~/.local/share/uv/tools` read-only and blocks outbound SSH/network. Run `uv --offline` with
  `UV_TOOL_DIR=/tmp/uv-tools` in sandbox; `git add`/`commit`/`push` require `BypassSandbox: true`
  (Antigravity itself prompts on `BypassSandbox: true`, even though `antigravity_guard.py` returns
  `allow` for `ai/` commits and pushes).
- `docker` in WSL is Docker Desktop's Windows binary; user approved its use.
- ESP: PlatformIO via uv; boards reach WSL via usbipd-win; `esp-board` unlocks device commands.
- `/mnt/` access is denied (guard + settings deny rules); research and QA stay docs/temp-dir only.
- The guard's commit-prefix and merge checks match text anywhere in a Bash command (heredocs,
  sed, notes): write files with Edit/Write.
- `.gitignore` starts with `.*`: `!.claude-plugin/` keeps the manifests tracked; new dot-dirs
  need their own negation.
- Claude hooks run python3 without `-B`, so `__pycache__` appears under the generated scripts
  (gitignored; build and install.sh skip it).
- `installed_plugins.json` keeps stale cache paths for directory-source plugins; `claude plugin
  list` shows the real "Read from" folder.
- `glab` works for reading MRs; MRs are created and updated with push options.
- Trusted WSL only: free to download/install and use sudo.
- Browser tasks: WSL Google Chrome, visible via WSLg when asked; headed Playwright fallback.
- Mod tests: seed state with `on('state.get', ...)`; `$.clock.now()` needs `mock.clock(on, ...)`;
  `turn.step` hooks are `async function*` with `yield* next(e)`; `find()` misses are falsy, use toBeFalsy.
- Sessions run a 1M context window (`context_window_tokens` plugin option).
