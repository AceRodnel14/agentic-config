# agentic-config
_Last checkpoint: 2026-10-25_

## Purpose
Central Claude Code plugin marketplace (`agentic-config`) for the user's repos, plus
`context/`, flattened per-repo context loaded into new sessions.

## Stack and layout
- `.claude-plugin/marketplace.json`: one plugin, `platform-std` (`./plugins/platform-std`).
- `plugins/platform-std/`: `standards/*.md`, `agents/` (orchestrator, reviewer, rnd, qa,
  backend, frontend, infra, rea), `settings.json` (orchestrator = main agent), `skills/` (context-checkpoint, esp-board), `hooks/hooks.json`, `scripts/*.py`.
- `templates/`: consuming-repo `settings.json`, app starters (`app/`, `app-web/`), `user-settings.wsl.json`.
- `.claude/skills/release/`: versioning + MR workflow for this repo.

## How to build, test, run
- Validate: `npx -y @anthropic-ai/claude-code plugin validate .` (no `claude` binary in WSL PATH).
- Tests: `uv run --with pytest pytest tests`; lint: `uvx ruff check plugins tests` (rules pinned in `ruff.toml`).
- CI (`.gitlab-ci.yml`): gitlab-actions `lint_all` (MRs + main) and `sync_to_github`; no local jobs.
- Hook scripts are plain Python 3; test by piping hook JSON to them.

## Deploy target
GitLab (`gitlab.com`, SSH as the bot account). The user merges MRs from a personal account.

## Conventions
- Branch `ai/<version>` (all AI work uses `ai/`), CHANGELOG section per version, `AI-ed: ` commit and MR-title prefix,
  MR via `git push -o merge_request.create`. Never push to main or merge.
- MR description: Summary + Changed files, one-line inline HTML (push options can't hold newlines).
- Docker is fine for local builds/tests; services (DBs) only in isolated compose stacks.
- Plugin `version` = repo version; bump on every release.

## Decisions and rationale
- Plugin CLAUDE.md isn't loaded, so standards are injected by a SessionStart hook.
- No hook exposes context %, so the checkpoint hook reads usage from the transcript;
  at the threshold it notifies the user and Claude asks before saving.
- Permissions are per machine; trust is marked by `AGENTIC_TRUSTED_HOST=1` in this
  WSL's user settings only.
- Frontend default React + TS + Vite; ESP UIs plain HTML/JS. IaC: OpenTofu with
  GitLab-managed HTTP state. All builds amd64 + arm64.

## Current work
- 0.1.4 merged. 0.1.5 on `ai/0.1.5`: new plugin `agent-watch` (function-hooks mod, installed at user scope; marketplace is the local folder, so plugins are read from the checked-out branch).
- 0.1.3 contents: `ai/` branch + `AI-ed: ` MR-title rules (guard
  enforced, tests in `tests/`), `standards/gitlab-ci.md`, context for `gitlab-actions`
  and `kubernetes-manifests`, this repo's `.gitlab-ci.yml`.
- 0.1.6 on `ai/0.1.6`: `standards/apps.md` + `templates/app/` (Go backend) + `templates/app-web/` (embedded React UI); mod `change-scope` (Changes pane, deletion blast radius via `tool.check` ask);
  needs gitlab-actions `ai/app-pipeline` (`templates/app.yml`) merged first.
- Next: k8s templates (with arm64), optional plugins `k8s-tools`,
  `frontend-tools`.

## Gotchas
- `docker` in WSL is Docker Desktop's Windows binary; user approved its use (2026-10-25).
- ESP: PlatformIO 6.2 via uv, udev rules installed, user in `dialout` (2026-10-25). Boards reach WSL via usbipd-win (user installs on Windows). Board control: ask user → `esp-board` skill (usbipd attach) unlocks device commands per session via a marker in CLAUDE_PLUGIN_DATA.
- `/mnt/` access is denied (guard + settings deny rules); `docker` still works because it's invoked by name.
- MRs are created with push options; `glab` is installed but needs `glab auth login` before use.
- The bot GitLab account needed identity verification before it could trigger pipelines ("user not verified"); verified 2026-10-25. Repos with only build/sync templates show "pipeline would have been empty" on `ai/` MRs: expected.
- Trusted WSL only: free to download/install and use sudo (passwordless). Installed 2026-10-25: uv, ruff (uv tool), go 1.26, tofu 1.13, glab (not logged in yet), pip/venv. `~/.claude/settings.json` = templates/user-settings.wsl.json.
- Visible Chrome verified 2026-10-25: Playwright (Node `playwright-core`) + `/usr/bin/google-chrome` headed via WSLg works.
- Browser tasks: WSL Google Chrome (`/usr/bin/google-chrome`), always visible via WSLg; Claude in Chrome is documented as unsupported on WSL, so headed Playwright with profile `~/.cache/claude-chrome` is the fallback. Logins: pause, tell user, wait.
- Sessions here run a 1M context window; plugin option `context_window_tokens` set to 1000000 in `~/.claude/settings.json` (2026-10-25). Hooks get no window size; the status line input does (`context_window.context_window_size`).
