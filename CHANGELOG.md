# Changelog

## 1.3.0 - 2026-12-31

- Added paired light and dark hex colour palettes to the web application starter templates so every app has its own distinct brand palette across light, dark, and automatic modes with verified contrast.
- Added a domain-wide `Default` appearance mode alongside per-app `Light`, `Dark`, and `Auto` overrides so homelab deployments can set a shared default mode at the reverse proxy while letting individual apps stay pinned locally.
- Replaced the hue slider in the web starter's Appearance menu and user account settings with curated hex colour swatches and a custom `#RRGGBB` colour picker.
- Added a web UI standard requiring apps to display the app name and release version at the bottom of the upper-right user or menu dropdown.
- Updated the GitLab CI standard and `manual_cicd_lint.sh` template to support multi-container `Dockerfile.<suffix>` discovery (`<repo>-<suffix>` images) alongside root `Dockerfile`.
- Updated the application and frontend standards across Claude Code, Kiro, Antigravity, and Codex for paired hex palettes, domain-default theme resolution, and strict Content-Security-Policy styling rules.

## 1.2.2 - 2026-12-27

- Updated Antigravity guidance to note that the trusted WSL user has direct Docker access for running local CI lints (`manual_cicd_lint.sh`) and container checks without handing them off.
- Documented the recommended trusted-WSL Antigravity local settings and reusable command allow-list entries in the setup guide.

## 1.2.1 - 2026-12-15

- Updated the delivery rules across all tools so CI/CD-only changes are recorded under the current version.
- Updated shared CI guidance to reflect bundled merge request reports, container scans, and scan metrics publishing in `gitlab-actions`.

## 1.2.0 - 2026-12-13
- Merge requests make code-check reports available to reviewers.
- Added universal SemVer versioning rules across Claude Code, Kiro, Antigravity, and Codex whenever pushing to GitLab and creating or updating a merge request: patch bump by default, minor bump for new features, and major bump only when explicitly requested by the user (context-only MRs excluded).
- Added a requirement to maintain a per-MR, non-technical `CHANGELOG.md` entry in every repository and keep existing version metadata files in sync.
- Updated Antigravity's delivery rule trigger and Codex's installer instructions so all tools load the versioning and changelog rules consistently.

## 1.1.0 - 2026-11-26
- Added OpenAI Codex installation and update support (`install.sh codex`) alongside a shared `AGENTS.md` agent workflow.
- Added `uninstall.sh` to cleanly remove `agentic-config` installations for Claude Code, Kiro, Antigravity, and Codex without disturbing personal settings.
- Standardized adapter configurations across all tools and organized browser and GitLab delivery guidelines into dedicated reference documents (MR !78).

## 1.0.4 - 2026-11-26
- `core/standards/core.md` ("Browser work (trusted WSL)"): advise driving Chrome via `uv run --with playwright python` (`launch_persistent_context(...)` or `connect_over_cdp(...)`) or the tool's daemon/background command support instead of shell chaining like `setsid nohup /usr/bin/google-chrome ... & sleep 3 && curl ...`.
- `adapters/antigravity/extra/rules/platform-std-antigravity.md`: clarify that `commandExecutionPolicy: eager` does not suppress `BypassSandbox: true` prompts when Antigravity's Terminal Sandbox is active (set IDE **Turbo** or disable Terminal Sandbox / add `unsandboxed(...)` rules on the trusted WSL), and recommend `uv run --with playwright python` or `run_command` with `IsDaemon: true` over `setsid nohup ... & sleep ... && curl ...`.
- `core/roles/reviewer.md` ("4. Context MR"): require context MR worktrees to be created under `/tmp` or the session scratchpad (never in `$HOME`), removed right after pushing (`git -C <R> worktree remove --force <W>`), and committed/pushed directly by the reviewer on `ai/` with `AI-ed: ` instead of handing `git commit`/`git push` commands to the user.
- `tests/test_antigravity_hooks.py`: add a regression test confirming `antigravity_guard.py` allows `uv run --with playwright python -c '...'` connecting over CDP (`http://127.0.0.1:9222`).

## 1.0.3 - 2026-11-25
- `core.md` "Git and merge requests", "Host boundary", and "Browser work (trusted WSL)": enforce delete boundaries (deletions allowed only inside the active project directory or temporary folders `/tmp`, `$TMPDIR`, session scratchpad; anything outside or globbing a temp root is denied with instructions to hand the delete command to the user); state the baseline capabilities every tool adapter must grant to the orchestrator and all subagents (project directory and temp folder read/write, shell command execution including Docker on the trusted WSL, and WSL Chrome access); allow browser observation and tracking (DOM, console logs, page errors, network requests/responses, HAR, screenshots and traces via Playwright/CDP) while requiring captured auth headers, cookies, tokens, passwords and user domains/IPs to be stripped or redacted before saving.
- `core/scripts/guard_rules.py` and tool guard entries (`antigravity_guard.py`, `kiro_guard.py`, `guard.py`): enforce the delete-boundary rule across Claude Code, Kiro, and Antigravity (`rm`, `rmdir`, `unlink`, `shred`, `find -delete`/`-exec`, `git rm`/`clean`, `xargs`, `cd`/subshells, `bash -c`, wrappers), passing `HOME`, `TMPDIR`, and Antigravity session scratchpad roots into `Call`.
- `adapters/antigravity/mapping.json`: set all 8 generated agents to `model: inherit` (Antigravity `agents/*.md` accepts only `inherit`, `pro`, `flash`, or `flash_lite`; `inherit` follows the active session model across Claude 5.5 and Gemini 4 Neon switches); upgrade domain rules from `trigger: manual` to `trigger: glob` with comma-separated `globs` (`go`, `python`, `terraform`) and `trigger: model_decision` with `description` (`apps`, `containers`, `embedded`, `frontend`, `gitlab-ci`); declare explicit `tools` (`read_file`, `write_file`, `edit_file`, `run_command`, `search_web`, `send_message`, `manage_task`, `schedule`, plus `invoke_subagent` on `orchestrator`/`qa`/`rea` and team/UI tools on `orchestrator`) and `commandExecutionPolicy: eager` on all 8 agents (for git/MR commands, Docker, `uv` and WSL Chrome via Playwright/CDP without sandbox prompts while `PreToolUse` enforces rules, since Antigravity's sandbox unmounts `/opt` and hides WSLg sockets; omitting `tools:` left Antigravity IDE custom agents restricted to 6 read-only/misc tools); add `read_file`, `write_file`, `edit_file`, `open_browser_url`, `browser_.*`, `call_mcp_tool` and `mcp_.*` `PreToolUse` matchers to `hooks.json`.
- `adapters/antigravity/extra/rules/platform-std-antigravity.md`: document `model: inherit`, `commandExecutionPolicy: eager` across all 8 agents, browser work (Playwright + `/usr/bin/google-chrome`), domain rule triggers, and ESP32 guard-denied board commands.
- `adapters/antigravity/scripts/antigravity_guard.py`: classify `write_file` and `edit_file` as write tools, extract `paths` only from known path keys (`Path`, `TargetFile`, `AbsolutePath`, `Cwd`, etc.) instead of all `args.values()` so file contents or edit strings mentioning `/mnt/` or `.substitute` do not trigger false denials, and decode `file://` URLs (including nested `call_mcp_tool` `Arguments`) so browser and MCP tools cannot access `/mnt/` or `.substitute`.
- `adapters/kiro/mapping.json` & `adapters/kiro/extra/steering/platform-std-kiro.md`: grant agent-scope `sandbox_network` (`localhost`, `127.0.0.1`) and `fs_read` (`/opt/google/chrome/**`) allows on `orchestrator`, `frontend`, `qa` and `rea` for WSL Chrome + Playwright/CDP.
- `research/antigravity-config.md`, `research/browser-permissions.md` (new, adopted), `research/README.md`, `README.md` and tests updated for the live Antigravity IDE findings, `agy` 1.5.16 model/glob/sandbox validation, and browser permissions.

## 1.0.2 - 2026-11-23
- `research/antigravity-config.md`: addendum on tool names in hooks (PreToolUse `matcher` is a regex, `"*"` matches all; MCP tools as `mcp_<server>_<tool>` or lazy `call_mcp_tool` with `ServerName`/`ToolName`; `invoke_subagent` `Workspace` `branch` is a git worktree), two Risks bullets, and its `research/README.md` index line.
- `core.md`: new "Replies" section (answer first, no preamble/recap/closer or chatter between routine tool calls, payload and negations verbatim, full sentences for security, irreversible actions and questions, persisted text in normal prose, "not found" claims name their check, teammate reports use their role's format). "Keep it simple" gains the smallest-change order with a never-cut list and a closing "skipped / not checked / risk" line. Ideas from ponytail and caveman; neither is installed.
- Roles: fixed one-line report formats for backend, frontend, infra, qa (one format instead of two) and reviewer (`path:line: severity: problem. fix.` plus totals); rnd ends its report with what it skipped.
- New research note `research/token-reduction-replies.md` (adopted), with its `research/README.md` index line.

## 1.0.1 - 2026-11-22
- `tests/test_install.py` skips when `bash` is missing: CI's `python3.12-alpine` image has none, so the main pipeline failed after 1.0.0 (and `sync_to_github` was skipped). `install.sh` stays bash; shellcheck still lints it in CI.

## 1.0.0 - 2026-11-22
- **Breaking: multi-tool layout.** Standards, roles and guard rules are written once in tool-agnostic `core/` (`standards/`, `roles/`, `scripts/guard_rules.py`, `scripts/context.py`); `build.py` (stdlib, `--check`, `--tool`, `--out`) generates each tool's config from `adapters/<tool>/mapping.json` into committed trees (`tests/test_build.py` fails when they're stale or anything is unmapped). The five Claude plugins moved from `plugins/<p>` to `adapters/claude/<p>`; platform-std is now generated from `core/` plus `adapters/claude/source/platform-std/`. Names (marketplace, plugins, agents, skills, userConfig keys) are unchanged. All five plugins are at 1.0.0.
- New Kiro CLI v3 adapter (`adapters/kiro/`, installed to `~/.kiro`): `platform-std-<role>` agents (orchestrator limited to the seven teammates as subagents, agent-scope deny `permissions`), steering (`core` always, the rest manual, plus Kiro notes), a `PreToolUse` guard that blocks with exit 2 (asks become denies, fails closed) and a `SessionStart` hook printing the saved `context/<repo>.md`.
- New Google Antigravity adapter, experimental (`adapters/antigravity/`, installed to `~/.gemini/config`): always-on `core` rule plus manual domain rules, `platform-std-<role>` agents (`mainAgent` orchestrator), a `hooks.json` `PreToolUse` guard returning deny/ask JSON (fails closed) and a `SessionStart` hook injecting the saved context. Never writes `GEMINI.md`, `AGENTS.md` or CLI settings.
- New `install.sh claude|kiro|antigravity`: refuses a stale build; copies (never symlinks), fills `{{KIRO_HOME}}`/`{{AGY_HOME}}`/`{{CONTEXT_REPO}}`, writes only changed files, prunes stale `platform-std-*` files and leaves other files alone; never edits tool settings, permissions or MCP files; stops instead of overwriting a foreign Antigravity `hooks.json`. `claude` runs the marketplace add/update and plugin install/updates.
- Neutral standards text: `core.md` and `orchestrator.md` no longer name Claude-only tools (question prompt, subagents, local agent memory, browser integration); Claude specifics (AskUserQuestion, Agent tool/SendMessage, auto-memory path, change-scope deletes, chime tones, Claude in Chrome) are in `adapters/claude/source/platform-std/notes/core-claude.md`, appended to the plugin's `core.md`. Kiro and Antigravity get their own notes.
- README credit line (`core.md` Project boundaries): `_Developed with assistance from AI (<model> in <tool>)._`, adding entries and never removing them; this README and the `templates/app` and `templates/app-accounts` READMEs updated.
- `core.md`: repos get no tool instruction files at all (`CLAUDE.md`, `GEMINI.md`, `AGENTS.md`, `.kiro/steering/`), not just `CLAUDE.md`.
- Guard: if one of its own rules crashes, it now blocks the tool call in Claude Code too (was: let it through with an error). Fixed a crash (and fail-open) when `git push -C` was the last word of a command.
- Stale-plugin warning: for a directory marketplace (plugins read live from the clone, `plugin update` does nothing) it now warns only when the checkout is behind `origin/main` and says to pull and reload; git-sourced marketplaces keep the per-plugin check.
- `.gitignore`: `!.claude-plugin/` so the moved and generated manifests are tracked.
- Release skill: run `python3 build.py` and commit the generated trees; post-merge steps split by install (directory marketplace: pull + reload; git marketplace: marketplace and plugin updates; Kiro/Antigravity: rerun `install.sh`).
- New research note `research/antigravity-config.md` (adopted) and a 2026-11-22 addendum to `research/kiro-cli-v3-config.md`, with their `research/README.md` index lines.

## 0.3.19 - 2026-11-18
- Research notes: after rnd reports a new or updated note, the orchestrator asks the user whether to discard it, add it to the task's MR or ship it in a separate MR (`orchestrator.md`); rnd leaves the note uncommitted until then (`rnd.md`) and the reviewer commits it only where the user chose (`reviewer.md`).
- New research note `research/kiro-cli-v3-config.md` (adopted): Kiro CLI v3 config generated from a Claude Code plugin, with its `research/README.md` index line.

## 0.3.18 - 2026-11-17
- platform-std: removed work mode (`scripts/workmode.py`, the guard's work rules, the session-start `WORK MODE` notice, the context-checkpoint skip, the orchestrator/reviewer/rnd/context-checkpoint work-mode clauses, README "Use at work"). The PreToolUse matcher is back to `Bash|Edit|Write|NotebookEdit|Read|Grep|Glob`. Home behaviour is unchanged.
- Tests no longer pin home mode: `tests/marketplace.py` and `tests/test_workmode.py` removed.

## 0.3.17 - 2026-11-14
- `embedded.md`: new section "Classic ESP32 (ESP32-D0WD) with BLE and Wi-Fi": no controller accept list for bonded hosts (no RPA resolution in the classic controller), MITM passkey pairing plus an app-level bond lock instead (verified with Windows), bonds limited with `MYNEWT_VAL_BLE_STORE_MAX_BONDS`, and a custom no-OTA `partitions.csv` with a 2 MB app slot when Wi-Fi and NimBLE are linked on 4 MB boards.
- New research note `research/esp32-cyd-passman-hid.md` (adopted, verified on a CYD2USB board); the index line of `ble-hid-reconnect-accept-list.md` now says the accept list is S3/C3 only.

## 0.3.16 - 2026-11-09
- platform-std work mode: on when the agentic-config marketplace comes from GitHub (`known_marketplaces.json` source or the local clone's `origin`, `CLAUDE_CONFIG_DIR` aware; new `scripts/workmode.py`). Fails closed: only a non-GitHub git origin counts as home. Home behaviour is unchanged.
- Work mode guard: denies git history commands (commit, push, pull, merge, rebase, cherry-pick, revert, am, worktree except `list`, send-email, ...), also inside `bash -c`/`eval`; PR/MR creation (`gh pr`, `glab mr`, `bb`, pull-request APIs); `EnterWorktree` and agents with worktree/remote isolation; Artifact publishing, ArtifactData/ArtifactComments writes and non-read MCP tools; any write to the agentic-config checkout (reads stay allowed). The PreToolUse matcher adds `Agent|EnterWorktree|Artifact|ArtifactData|ArtifactComments|mcp__.*`.
- Work mode session start: a `WORK MODE` notice and a visible message instead of saved context; the context-checkpoint hook stays silent. orchestrator, reviewer, rnd and the context-checkpoint skill get short work-mode clauses (review the uncommitted diff and report in chat, no notes, no saves).
- README "Use at work (work mode)"; tests pin home mode through `tests/marketplace.py`, new `tests/test_workmode.py`.

## 0.3.15 - 2026-11-08
- `apps.md` "Database": new "MongoDB" subsection, only when the user asks for it or the app already uses it: driver `go.mongodb.org/mongo-driver/v2` (server 4.4+), one `MONGO_URI` (never logged; db name from the URI path, `test` for mongoose data without one), background connect with `/readyz` and API 503 until Mongo answers, in-place reading of existing data and indexes, failed new-index builds logged and served around, never dropping an index without the user's yes, 409 on duplicate keys, atomic toggles, `TEST_MONGO_URI`-gated tests, compose with the app alone by default (bundled `mongo:8.0-noble` optional, password guard), and the AVX / ARMv8.2-A / kernel caveat.
- New research note `research/mongodb-apps.md` (adopted).
- `templates/app` server: wrong methods on API routes (e.g. `POST /api/info`) and unknown `/api/` paths no longer fall through to the SPA with 200: a method-less `/api/info` returns 405 with `Allow: GET` and `/api/` returns 404, before the catch-all (add a `methodNotAllowed` line per new API path); `TestAPIRoutesWithSPA`. Shipped in MR !47.
- `templates/app-accounts` server: a `route()` helper records each route's methods and registers a JSON 405 with `Allow` (`GET, HEAD` for GET routes) per path after the extensions, instead of the `/api/` 404; `TestAPIMethodAndNotFound`. Method-qualified routes added through `extensions` still need their own 405. Shipped in MR !47.
- New research note `research/go-icmp-ping-distroless.md` (adopted): pure-Go ICMP ping in distroless nonroot via `golang.org/x/net/icmp` udp4 ping sockets and an explicit `net.ipv4.ping_group_range` sysctl, no NET_RAW. Shipped in MR !47.

## 0.3.14 - 2026-11-02
- `templates/app/manual_cicd_lint.sh`: runs the lint/test jobs gitlab-actions `templates/app.yml` includes (ruff, pytest, golangci-lint, go test, npm, hadolint, shellcheck, yamllint, OpenTofu, gitleaks) plus `docker build --check` and `docker compose config`, each in a throwaway container with CI's exact image and script, on the files a CI checkout would see (uncommitted work included), with the repo's `.gitlab-ci.yml` knobs. Nothing mounted or cached; `--list`, `--only`, `--skip`; exit 1 when a job fails. The header names the mirrored gitlab-actions commit. Template `.dockerignore` excludes it; the README Development section lists it.
- `gitlab-ci.md` "Local CI lint": every app repo has the script, runs it before every push to an MR, and fixes failures instead of skipping them; a gitlab-actions lint/app template change comes with a template update here, and repo copies are refreshed when each repo is next worked on. `core.md`, `qa.md`: both QA levels start with the script, a failing job is a finding. `core.md`, `reviewer.md`: the reviewer runs it before every push. `apps.md` lists it in `templates/app/`.
- `tests/test_manual_cicd_lint.py`: the template script exists, is executable bash, names the mirrored commit and is in `.dockerignore`.

## 0.3.13 - 2026-11-02
- `context-checkpoint` skill: one context save is one MR, also for several repos (branch `ai/context-<YYYY-MM-DD>`, `-2`... when that one is merged; one commit, title `AI-ed: context <repo1>, <repo2>, ...`). A save that touches a file an open `ai/context-*` MR already changes is added to that MR. Literal `ai/` branch names in git commands, and a check that the push landed before the worktree is removed. `core.md` "Task scope": the context exception covers the repos the user named for the save.
- QA levels: a functional check ("basic test") by default: the app starts from its `docker-compose.yml` with `.env.example` defaults, and only what the changed files touch is checked against the requirements. A regression test (same as an extensive test: full test plan, whole suite, smoke) runs only on the user's yes; the orchestrator asks before qa on upgrades and after each push that creates or updates an MR. `qa.md`, `orchestrator.md`, `reviewer.md`, `core.md`.

## 0.3.12 - 2026-11-01
- `templates/app-accounts/.env.example`: the `POSTGRES_PASSWORD` comment says Compose refuses to start without it (was "Postgres won't start"), matching the 0.3.11 compose guard.

## 0.3.11 - 2026-11-01
- `apps.md`: `POSTGRES_PASSWORD` is the one exception to `${VAR:-}`: compose uses `${POSTGRES_PASSWORD:?set POSTGRES_PASSWORD}` so it stops with a clear message instead of starting a database that refuses a blank password (reverses the 0.3.10 `${POSTGRES_PASSWORD:-}` choice); CI's compose check supplies a dummy value through gitlab-actions `.docker_validate_compose_file`. The fresh-clone rule notes `.env` with `POSTGRES_PASSWORD` for apps with Postgres.
- `templates/app-accounts`: compose uses the `POSTGRES_PASSWORD` guard (matching its `dockerdesc.md`); README Quick start and `.env.example` say Compose refuses to start without it.

## 0.3.10 - 2026-11-01
- Images are `eacer/<repo-name>` on Docker Hub with `latest` (latest stable) as the default tag; `vX.Y` / `vX.Y.Z` pin a release, `main` / `main-<...>` follow the default branch. `templates/app` and `templates/app-accounts`: compose `IMAGE` defaults, `.env.example`, README variables tables and "Upgrading" text, `dockerdesc.md` quick start and tags line; template CI comments. The `<dockerhub-user>` placeholder is gone.
- `apps.md`: new rule for the `eacer/<repo-name>` name and tags; compose's default image is `eacer/<repo-name>:latest` with `build: .`, an optional `.env` and `${VAR:-}` defaults; README and `dockerdesc.md` list `latest` as the default. `gitlab-ci.md`: compose and docs use `latest`; release git tags are only `vX.Y` / `vX.Y.Z`; the default branch pushing `latest`, `main`, `main-<ts>` is a planned gitlab-actions change.
- License: MIT everywhere. `core.md` "Project boundaries": every repo has an MIT `LICENSE` (`Copyright (c) <year> Ace Rodnel Espanola`); `templates/app/LICENSE` added, `<year>` added to the placeholders in `apps.md`.
- `.env.example` leaves secrets empty and marked required (app-accounts: `POSTGRES_PASSWORD=`, was `changeme`); the READMEs' Quick start (a highlighted note) and `dockerdesc.md` say to create `.env` from `.env.example` and fill it in before the first start; new `apps.md` rule for both.
- Root `.gitignore`: `!.env.example` and `!.golangci.yml`, so `templates/app-accounts/.env.example` and `templates/app/.golangci.yml` are now tracked (both were ignored by `.*`).
- Root `LICENSE` (MIT) for agentic-config.
- `containers.md`: images are pinned at least to their minor version including the OS variant (`node:24.22-alpine3.24`, `golang:1.26-alpine3.24`, `postgres:18.6-alpine3.24`); distroless keeps its rolling tag; apk packages rely on the pinned Alpine branch (`~=X.Y` only where a lint needs it). Templates (`app`, `app-web` Dockerfiles, `app-accounts` compose, README, `dockerdesc.md`) and `apps.md` follow it. Research note `research/docker-minor-pinning.md`.
- New research note `research/docker-minor-pinning.md` (proposed): pin Docker dependencies to their minor version (`X.Y-alpine3.24` tags, `alpine:3.24`, fuzzy `apk` constraints, distroless tag vs digest).
- `templates/app` and `templates/app-accounts` compose: `.env` is optional (`required: false`) and app-accounts uses `${POSTGRES_PASSWORD:-}` instead of `${POSTGRES_PASSWORD:?}`, so `docker compose config` passes in CI without a `.env` (the pattern certifire and jira-workloginator use).

## 0.3.9 - 2026-10-31
- agent-watch: the desktop Agents pane's pixel crab is bigger still: 6x8 CSS px per cell (96x80, was 48x30), taller than wide so it spans the row.
- agent-watch: each Agents pane row has five lines: name/task and elapsed, the progress bar, tools and last tool, model and ctx (plus bg), then the cost estimate on its own line.

## 0.3.8 - 2026-10-31
- agent-watch: the desktop Agents pane's pixel crab is bigger (3 CSS px per cell, 48x30, was 32x20).
- agent-watch: each Agents pane row has three lines: name/task and elapsed, the progress bar on its own line, then tools, last tool, model, ctx and cost, so the bar no longer hides the details.

## 0.3.7 - 2026-10-31
- `core.md` "Project boundaries": the saved context on agentic-config's `origin/main` is the official source. Auto-memory is read too, but the context file wins when they disagree. Memory that the code on `origin/main` shows is stale is fixed without asking and reported in one line.
- `core.md` "Task scope": new exception. From any repo's session, after the user agreed to a context save, the reviewer may change only `context/<repo-name>.md` in agentic-config, through the skill's worktree, without switching the user's checkout. The orchestrator may fix that project's auto-memory.
- `orchestrator.md` "Project context": at session start, compare memory with the context file. On a mismatch, check the project's code on `origin/main` (`git show`/`git log`, fetching first if stale). If the context file is stale, ask to save the context; if memory is stale, fix it and tell the user.
- `reviewer.md` §4 + `context-checkpoint` skill: the worktree is the only method (no temp clones) and is allowed from any repo. Later pushes to the open `ai/context-<repo>` branch update its MR and re-send the title and description.
- New optional template overlays lifted from certifire: `templates/app-accounts/` (users, sessions in Postgres, master key + per-user encryption, admin reset, `reset-password` CLI, compose with `postgres:18-alpine`), `templates/app-accounts-web/` (its UI, per-user theme) and `templates/app-backup-all/` (`POST /api/backup-all`, needs accounts). Copy order: app, app-web, app-accounts, app-accounts-web, app-backup-all; only the accounts overlays replace base files.
- `templates/app-web/`: certifire's theme (CSS tokens, light by default with dark/auto selectable, one default brand colour per app, contrast fitting), an "Appearance" item in the upper-right menu (the user dropdown with accounts) that opens the colour/mode picker, shared UI components (ui, Logo placeholder, InfoTip), ESLint, TypeScript pinned `~6.0`. `templates/app/`: `.golangci.yml`.
- `apps.md`: overlays and copy order; users and backup-all are decided per app by the reviewer, asking the user when unsaid (`reviewer.md` §1 too). Postgres + pgx is the default database (the SQLite mention is gone); distroless stays, alpine only for a CLI tool. `frontend.md`: TypeScript `~6.0` pin until typescript-eslint supports TS 7.
- `tests/test_app_template.py`: builds and tests every overlay combination and checks that overlays don't overlap.
- `rnd.md`: rnd runs on Sonnet (was Opus); the reviewer (Opus) still turns its recommendations into the brief. backend, frontend, infra and qa were already Sonnet; reviewer, rea and the orchestrator stay Opus.
- README AI note names Claude Sonnet 5.5 too (teammates on Sonnet worked on this release).
- agent-watch 0.3.7, Agents pane only (the band and burn-meter's `5h · 1w` are unchanged): every row gets a crab in a fixed costume and colour per teammate (orchestrator captain, reviewer detective, rnd astronaut, rea explorer, backend engineer, frontend painter, infra builder, qa inspector; other subagents a plain crab in a spare colour), pixel art on the desktop and a coloured text crab in the terminal, with working, done, failed and stopped poses. Rows show short names (`qa`, not `platform-std:qa`). The second line shows the live model, context % and an estimated API cost (`≈ $0.09 est.`, from a dated price table in `hooks/pricing.ts`). Our own sprites; nothing copied from Savvy Progress or crab-cam.
- `templates/app-accounts`: sessions last 14 days from login (was certifire's 12 hours), README updated.
- `research/claude-code-progress-mods.md`: rnd's comparison of Savvy Progress, crab-cam and agent-watch (adopted: upgrade agent-watch).

## 0.3.6 - 2026-10-29
- `core.md`: new "Task scope" rule, after a session scoped to one app folder brought up other deployments in the same repo. The user's words set the scope (repo, folders, app), and only the user widens it. Agents read and search only inside it, starting in the scoped folder. Outside it they open only a named file the task depends on. Other apps aren't explored or reported; one that really matters goes to the orchestrator in one line. These are prompt rules only, with no hook enforcement.
- `orchestrator.md`: write down the scope before every request, pure questions included. Pass it in every spawn prompt and message, follow it in your own searches, and remove out-of-scope findings from teammate reports.
- `core.md` "Browser work": applies to everyone, and on the trusted WSL agents open the WSL Chrome without asking. When the user asks to open Chrome in WSL, it opens visibly so they can watch, never headless. Otherwise headless is fine, except for logins (visible window). `qa.md` matches. A written rule only; guard.py doesn't check it.
- change-scope: session delete trust. After the person approves one delete ask inside the working directory, later deletes there run without a prompt, in this session and this working directory, for the main conversation, teammates and subagents alike. Trust lapses once the person's last message is over 30 minutes old; the next delete asks, and approving it re-grants. It covers only commands that do nothing but delete (`rm`/`rmdir`/`unlink`/`git rm`/`cd`, no other commands, redirection or substitution) with resolved paths strictly inside the working directory. It never covers the working directory itself, globs, variables, `xargs rm`, an unknown `cd`, temp paths this session did not create, an ask raised by a settings rule or another hook, a delete without its Bash `description` (the why, so each delete can be traced), or guard errors. Denies are unchanged. Each trusted delete tells the model (tool context) to say so in its reply; a teammate or subagent is told to list it (what and why) in its report to the orchestrator.
- `core.md` delete rule: before any delete, say which files and why; delete only files the current task created or works on (a behaviour rule, not enforced); under change-scope's session trust, say afterwards it ran under the 30-minute trust, and a teammate lists it in its report for the orchestrator to relay to the user.
- `core.md` Agents: commands for the user to run in sequence go in one `bash` block, one per line, no `&&`. Separate blocks also for a command that waits for input (login, prompt, editor) or whose output must be read first.
- `core.md`: agentic-config keeps no `CLAUDE.md` either; its context is `context/agentic-config.md` (the root file moves there in the context MR).
- README ends with the AI-assisted note.

## 0.3.5 - 2026-10-28
- `core.md`: new "Keep it simple (homelab)" rule. Build the smallest setup that meets the standards. Anything beyond them (extra containers or services, features, endpoints, probes, healthchecks, tools) is optional and gets asked first, with the reason and the simpler alternative. Teammates bring extras to the orchestrator, which asks the user. The orchestrator checks plans against the rule, and the reviewer flags unrequested extras.
- `apps.md` + `templates/app`: the Traefik compose override and `TRUSTED_PROXIES` / `X-Forwarded-*` handling are removed. The app serves plain HTTP. HTTPS, if wanted, is a proxy set up outside the app repo. `BASE_URL` drives absolute URLs and `Secure` cookies. `/api/info` (and the web UI) now return only `{base_url}`. Apps already built from the template keep their files and nothing breaks.
- `containers.md` + `templates/app/docker-compose.yml`: compose runs the app plus only what it needs. Its healthcheck block is commented out (the image's `HEALTHCHECK` still runs, and CI waits on it). One simple image healthcheck, no more. `/healthz` + `/readyz` and the Kubernetes liveness-only probe are unchanged.
- New `docs/internal-tls.md`: a runbook for renewing the internal domain's self-signed wildcard cert. It covers the `.cnf`, regeneration and checks, replacing the `homelab-tls` secret in each namespace, hosts outside Kubernetes, re-trusting the cert on clients, and the stored copy. Placeholders only (`<domain>`).

## 0.3.4 - 2026-10-27
- `context-checkpoint` skill: context is shipped as an `ai/context-<repo>` MR to agentic-config. The orchestrator drafts it after the user agrees (at the threshold, after understanding a repo, after a change). The reviewer ships it from a git worktree on `origin/main` and leaves the user's checkout alone. Context MRs need no CHANGELOG entry or version bump.
- Repos no longer get a `CLAUDE.md`: project context lives in `context/<repo>.md`. An existing `CLAUDE.md` is migrated (after asking) the next time the repo is worked on. `templates/CLAUDE.md` is removed.
- `core.md`: AI note at the end of every AI-assisted repo's README (`_Developed with assistance from Claude (<model>)._`, models added to one line). Context files are written as if public: sensitive values only by kind, never copied from the substitutions file.
- No passwords, usernames, IPs or the user's own domains/hostnames (public or private) in context files, research notes or agent reports: placeholders by kind (`<user>`, `<domain>`, `<password>`). Vendor names are fine. In `core.md`, the context-checkpoint skill (plus a grep before each context commit), orchestrator, reviewer, rnd, rea, qa and the context/research READMEs.
- chime 0.3.4: the question tone was killed at 5 s while a cold `powershell.exe` needs ~5 s (measured 4.9 s cold, 1.5 s warm), and one timeout silenced the session. Now each run gets 20 s, tones stop only after 3 failed runs in a row, and `/chime on` or `/chime test` tries again.
- `apps.md` + `templates/app/dockerdesc.md`: container repos keep a paste-ready Docker Hub description that starts with the link to `https://github.com/AceRodnel14/<repo-name>`. It is excluded from the image.
- SessionStart hook: loads the context file from the last-fetched `origin/main` (no pull needed), falling back to the checkout. Tests added.
- Orchestrator and reviewer agents, release skill and README updated to match.

## 0.3.3 - 2026-10-27
- CHANGELOG: removed the duplicate release-skill line from 0.3.1 (it belongs to 0.3.2).

## 0.3.2 - 2026-10-27
- Release skill: every release ends with the post-merge commands the user runs to pick up the update (switch to main, pull, `claude plugin marketplace update`, `claude plugin update` per changed plugin, restart).

## 0.3.1 - 2026-10-27
- `containers.md`: Kubernetes HTTP workloads get a liveness probe only (light `/healthz` or `/` on a named `http` port, no DB checks, relaxed timings); readiness and startup probes stay commented out inline; non-HTTP uses tcpSocket/exec; Jobs/CronJobs get none.
- kube-linter runs with `--include no-liveness-probe` (probes are off by default; the old text wrongly said they were checked).
- Deployment-only changes (manifests, Helm values, image bumps): no QA plan; the reviewer reviews the diff and the user deploys and runs the quick check infra hands over.
- QA: the compose smoke run confirms the liveness path and port for infra; Kubernetes behaviour specs (HPA, restarts under load) get a simulation script and guide the user runs.
- Orchestrator, reviewer, infra and `core.md` flow updated to match.

## 0.3.0 - 2026-10-27
- New agent `platform-std:orchestrator`, the main session in every repo with platform-std enabled (new plugin `settings.json`: `"agent": "orchestrator"`): team lead that knows each teammate's area, consults the reviewer before every change, sends tasks to their owners as named teammates, and does tasks no teammate owns itself. Pure questions need no team.
- New agent `platform-std:rnd` (team name **rnd**): researches topics not tackled yet (no standard or precedent): primary sources, two or three options, throwaway spikes in a temp folder, a recommendation and proposed standards text; never changes project code.
- Reviewer: consulted by the orchestrator before every change; flags uncovered topics for rnd and turns its recommendation into the brief (research moved to rnd); reviews every teammate's work and the orchestrator's own.
- `core.md`: always a team, led by the orchestrator; flow starts orchestrator → reviewer (rnd first for new topics).
- Removed the `/platform-std:team` skill: the orchestrator now runs every session as a team.
- Reviewer shares the current standards with every teammate on the task: the standards files and rules that apply, the repo's pinned versions and anything deprecated, and the validation commands to run before hand-off.
- Infra: always works from the reviewer's brief (asks for one if missing) and validates everything before hand-off; Kubernetes is validated offline with no cluster access.
- `containers.md`: new "Validate offline" chain for Kubernetes: kubeconform with CI's `lint_infra` flags (`-strict` for new files), kube-linter on changed apps, yamllint, `helm lint` + `helm template | kubeconform`, `kubectl kustomize | kubeconform`. Checked on kubernetes-manifests: 260/261 resources valid, 1 skipped.
- Guard denies kubectl/helm commands that change a cluster: only reads, rendering and linting run (`get`, `describe`, `explain`, `kustomize`, `diff`, `config view`, `auth can-i`, `helm template/lint/show/repo/...`); `apply`, `create`, `delete`, `install`, `upgrade`, `--dry-run=server` and the rest are denied, also behind `sudo`/`xargs`/`bash -c`. Heredoc text and arguments (`grep kubectl`) don't trigger it.
- Guard: `.substitute` named only as a search exclusion (`grep --exclude=.substitute`, `rg -g '!.substitute'`, git pathspec `':!.substitute'`) is allowed, as gitlab-ci.md already told agents to do; reading it stays denied.
- `gitlab-ci.md`: repos are private GitLab projects, GitHub is a backup copy only. New "Sensitive values in a change" (Secrets under GitLab-only paths; name the kind of value that needs a mapping, never the value) and "Mirror preview" (rebuild the scrubbed GitHub copy in scratch with the script's output discarded, report file names and counts only, delete it after).
- Infra: follows both for infra repos such as kubernetes-manifests and reports the mirror preview before hand-off.
- rnd takes a note per topic in agentic-config `research/<topic-slug>.md` (question, recommendation, alternatives, evidence, risks; status proposed/adopted/rejected set from the reviewer's decision), reads existing notes first and builds on them; the orchestrator and reviewer check the notes before calling a topic new. Generic knowledge only, no secrets or project-specific findings; rnd doesn't commit them, the user ships them. New `research/README.md`.
- `context/kubernetes-manifests.md`: where credentials live (mostly inline, scrubbed for the mirror), Secrets outside `secrets/`, mirror preview and validation results.

## 0.2.2 - 2026-10-26
- chime: quieter tones: 5% amplitude (was 20%), picked by ear after trying 10% and 5%.

## 0.2.1 - 2026-10-26
- chime: tones play at low volume: each is a sine WAV built in memory at 20% amplitude and played with `System.Media.SoundPlayer` (`[console]::Beep` has no volume); same notes and lengths. `core.md` names them as the two fixed low-volume tones.
- burn-meter: plan usage shows as `5h 74% · 1w 53%` at the right end of the band above the prompt (dim, yellow from 70%, red from 90%); the pane opens once per session when the first main turn starts (not at session start), and `/burn-meter` opens it any time. The desktop sidebar is not open to mods.
- agent-watch: the band keeps what another plugin drew beneath it (burn-meter's usage) at the right end of its line, so both show in either plugin order.

## 0.2.0 - 2026-10-26
- change-scope: the ask-before-delete prompt starts with why: `Why (agent's description): <Bash description>.` (one clean line, capped at 120 chars), or `Why: not given.`; the could-not-list fallback carries it too.
- agent-watch: each subagent row, the subagent band and the main-session band show what the last tool call is about (Bash description or only the command's first word, file name, search pattern, host, Agent description, skill).
- SessionStart stale check skips mods (plugins whose `hooks/hooks.json` has `"modules"`, e.g. agent-watch, change-scope): Claude Code reads them from their folder and never refreshes their install record, so they were falsely flagged.
- `core.md`: every Bash command that deletes files has a `description` saying why (shown in the change-scope delete prompt).
- New mod `burn-meter`: a **Burn meter** side pane, opened at session start, with one row per plan usage window (`five_hour` as 5-hour, `seven_day` as Week, others as-is): bar (yellow from 70%, red from 90%), percent used and `resets in …`; `No usage reading yet` without a reading. Updates on `session.measure`, no polling or projection. The mod API has no pane order option, so it can't be pinned below the other side panes.
- `core.md`: progress rule: always keep a short summary of what is happening now; when a step finishes, say whether the whole task is done or what happens next (main session, teammates, subagents).
- `core.md`: commands the user should run in sequence are given in one code block (one copy gets them all), not one block per command.
- New agent `platform-std:qa` (team name **qa**): works with the reviewer from an external point of view, writes the test plan from the reviewer's spec at brief time (in parallel with the implementers), runs it plus smoke tests after review, picks the stack's test tools, runs smoke tests in a temporary docker-compose environment (isolated project, torn down and deleted after), delegates fixes to the owner, and extracts data from web apps. Reviewer, backend, frontend, team skill and `core.md` updated.
- `core.md`: in temp dirs (`/tmp`, `$TMPDIR`, scratchpad) delete only what this session created, never glob a temp dir (`rm -rf /tmp/*`); inside the working directory change-scope asks; outside it, denied.
- change-scope: delete rules by target (strictest wins): allow = paths this session created under `/tmp` / `$TMPDIR` (tracked from `Write`, `mkdir`, `git clone`, `mktemp`; only what did not exist before the call and exists after it); ask (with the Why line and blast radius) = other temp paths ("Not created by this session") and anything inside the working directory (the directory itself, globs, `xargs rm`, paths after a `cd` it can't follow); deny = a temp dir itself, a glob straight in one (`/tmp/*`, `/tmp/*.log`, `/tmp/*/x`) and everything outside the working directory (`/`, `$HOME`, parents of the working directory, `~user`, targets starting with a variable). Symlinks are resolved with `realpath`.
- New mod `chime`: a rising two-note beep when Claude asks a question or a permission prompt appears, a three-note beep when the whole task is finished (no teammates running); plays only those two fixed `powershell.exe` beeps on the Windows host; `/chime on|off|test`.

## 0.1.6 - 2026-10-26
- New `standards/apps.md` (loaded from core): every new app is containerized with `docker-compose.yml` in the repo, serves plain HTTP on `PORT` behind a reverse proxy (Traefik handles HTTPS; trusted `X-Forwarded-*`, `BASE_URL`), has `/healthz` + `/readyz` and an image `HEALTHCHECK`, a README self-hosting guide, and basic tests from the first commit.
- New `templates/app/`: Go multi-arch `Dockerfile` (distroless, non-root, healthcheck subcommand), `docker-compose.yml`, `docker-compose.traefik.yml` override, `.env.example`, `.dockerignore`, `.gitlab-ci.yml`, README with the self-hosting guide.
- Go app starter code: `templates/app/` is a working Go backend (`cmd/app` with graceful shutdown and a `healthcheck` subcommand, `internal/server` with `/healthz`, `/readyz`, `/api/info`, trusted-proxy `ClientIP`/`IsHTTPS`, table tests; `go.mod.tmpl` so this repo's CI doesn't build it); new `templates/app-web/` overlay adds a React + TypeScript (Vite) UI embedded with `go:embed`, its Dockerfile (node build stage), `GO_PREPARE` in CI, a typed API client with vitest tests. `tests/test_app_template.py` vets and tests both variants.
- New mod `change-scope`: a **Changes** pane listing the branch's changed files grouped by folder (status, +/− lines, ● uncommitted; `/changes` opens it and prints the list), and a blast-radius check that makes every Bash deletion (`rm`, `git rm`, `git clean -f`, `find -delete`, ...) ask first, listing the files deleted by folder and the files that mention them or share their Go package.
- `gitlab-ci.md`: app repos include only gitlab-actions `templates/app.yml`: lint + tests on branch pushes and MRs; default branch and release tags run the Dockerfile/compose checks, a test build with a smoke run, the Docker Hub push and the GitHub sync (gitlab-actions `ai/app-pipeline`). Infra agent, `templates/CLAUDE.md`, README and context updated.
- Teams by default: `core.md` makes an agent team (platform-std:team, now model-invocable) the standing default for any change to code, infra or CI in every repo; teammates are spawned only when their area is needed and stay idle on standby for later work instead of being re-spawned.
- Stale-plugin warning: the SessionStart hook compares each installed agentic-config plugin with `origin/main` (latest commit touching it, so same-version changes count; version as fallback) and shows a warning with the `claude plugin marketplace update` / `plugin update` commands. Hook output is now JSON (`additionalContext` + `systemMessage`). `tests/test_session_start.py` covers it.

## 0.1.5 - 2026-10-26
- New plugin `agent-watch` (function-hooks mod): animated band above the prompt while Claude works (subagents named; otherwise the main session's elapsed time, tool count and last tool), and an Agents pane (opens when a subagent starts; `/agent-watch` opens it any time) with type, task, elapsed time, live bar, tool count, last tool, model, and tokens once finished; nested subagents indented; shows ◌ Standby when none are running; done/failed/stopped colours. Inspired by Savvy Progress.
- `gitlab-ci.md`: release tags are `latest`, `vX.Y`, `vX.Y.Z` only; GitHub mirrors are a one-way backup and tags sync as tags on the matching GitHub commit (gitlab-actions MR !4). `gitlab-actions` context updated.
- README: step-by-step setup on a new machine (prerequisites, clone, marketplace, platform-std, agent-watch, trusted-WSL settings, checks, updating).

## 0.1.4 - 2026-10-25
- Context checkpoint: hooks aren't told the model's window size, so once a session's context exceeds `context_window_tokens` the hook measures against 1M instead (a 200k setting no longer reports ~68% when the real figure is ~14%). New `tests/test_context_checkpoint.py`.
- Context notes: the bot GitLab account needed identity verification before it could trigger pipelines; "pipeline would have been empty" on `ai/` MRs in repos with only build/sync templates is expected.

## 0.1.3 - 2026-10-25
- AI-assisted work in every repo: branches start with `ai/`, MR titles start with `AI-ed: `, MR descriptions say the change is AI-assisted; the guard denies pushing non-`ai/` branches and MRs (push options or `glab mr create`) without an `AI-ed: ` title.
- Release skill and repo workflow use `ai/<version>` instead of `wip/<version>`.
- New `standards/gitlab-ci.md`: shared `gitlab-actions` templates, run rules, GitHub mirrors, the `.substitute` scrubbing pattern for infra repos and the `.xyz.abc` internal domain; infra agent and reviewer use it.
- `.substitute` is the user's alone: Claude never reads, saves or sets its values (guard denies the file), only tells the user what needs a mapping; `gitlab-ci.md` has a guide for writing one based on how `.substitute.sh` parses it.
- Kubernetes standard points to the manifests repo's templates (default autoscaling + HTTPS) and its known exceptions.
- Project context for `gitlab-actions` and `kubernetes-manifests`.
- This repo gets `.gitlab-ci.yml` that only includes gitlab-actions templates (`lint_all`: plugin validate, ruff check + format, pytest, yamllint, gitleaks on MRs and main; `sync_to_github`), plus `tests/test_guard.py` and `ruff.toml`; Python scripts reformatted with `ruff format`. Needs gitlab-actions MR !2 merged first.
- `gitlab-ci.md`: all CI logic lives in gitlab-actions; lint templates (`lint_all`, `lint_infra`), their knobs and gitleaks allowlisting; core standards: recommend the lint templates in repos without them (never add unasked); Docker Hub is the default image target, GitLab registry/GHCR templates kept for future use.

## 0.1.2 - 2026-10-25
- New `rea` agent for reverse-engineering existing (usually web) apps; consults the reviewer on feasibility and language choice.
- Reviewer answers rea's feasibility questions; team launcher can include rea.
- Project-boundary rules: project notes only in that repo's context file, ask before saving, no carry-over between projects.
- Context checkpoint now asks first: at the threshold you get a notice and Claude asks before saving.
- Browser work on the trusted WSL uses the WSL-installed Google Chrome, always visible (headed via WSLg); Playwright fallback with a persistent profile.
- Login prompts pause the task: Claude tells the user, waits for them to log in, then continues.
- Trusted WSL only: Claude may download/install tools and use sudo without asking; everywhere else it asks.
- ESP32/Arduino: `standards/embedded.md` (PlatformIO conventions, usbipd steps to connect boards to WSL); `esp-board` skill initialises board control (asks first, runs usbipd list/bind/attach, checks the port); guard denies flash/erase/monitor/esptool/usbipd until then, then allows them for the session; SessionStart in PlatformIO repos tells Claude to ask before hardware work; backend agent covers firmware.
- `/mnt/` is off-limits: guard denies Bash/Read/Edit/Grep/Glob access there; `Read(//mnt/**)` and `Edit(//mnt/**)` deny rules in the WSL settings template.

## 0.1.1 - 2026-10-25
- Shared standards in `platform-std/standards/` (core, Go, Python, frontend, containers, OpenTofu), loaded by a `SessionStart` hook along with the repo's saved context.
- Agents now implement (full tool access): reviewer also briefs on best practices (incl. aitmpl.com), reviews, and finalises MRs.
- `PreToolUse` guard hook: denies pushes to main/master, MR merges and commits without the `AI-ed: ` prefix; asks before touching the Windows host or, off the trusted WSL host, before any change.
- Team launcher updated: reviewer brief → contract → implementation → review → MR.
- Templates: `user-settings.wsl.json` for the trusted WSL; `CLAUDE.md` no longer needs a context import.
- Repo-local `release` skill and `CLAUDE.md` for the wip/<version> + MR workflow.
- MR descriptions must include a summary and the changed-files list.
- Docker allowed for local build/testing; supporting services only in isolated compose stacks or throwaway containers.

## 0.1.0 - 2026-10-25
- Marketplace `agentic-config` with plugin `platform-std`.
- Agents (draft, read-only): `reviewer`, `backend`, `frontend`, `infra`.
- Skills: `/platform-std:team` (agent-team launcher), `context-checkpoint`.
- `UserPromptSubmit` hook that requests a context checkpoint at the configured threshold (default 40%).
- Templates for consuming repos: `CLAUDE.md`, `.claude/settings.json`.
