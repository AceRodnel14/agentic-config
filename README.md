# agentic-config

A Claude Code plugin marketplace holding my shared agents, skills and agent-team
launchers, plus a flattened "project context" store for my other repos.

```
.claude-plugin/marketplace.json   marketplace "agentic-config"
plugins/platform-std/             always-on standards plugin
  standards/                      core + Go, Python, frontend, containers, GitLab CI, OpenTofu
  agents/                         reviewer, rea, backend, frontend, infra
  skills/team/                    /platform-std:team <task>  (agent-team launcher)
  skills/context-checkpoint/      saves project context into context/
  skills/esp-board/               /platform-std:esp-board [start|stop]  (board init via usbipd)
  hooks/hooks.json + scripts/     session_start, guard, context_checkpoint
context/<repo-name>.md            flattened context, one file per consuming repo
templates/                        consuming-repo CLAUDE.md + settings, WSL user settings
.claude/skills/release/           this repo's ai/<version> + MR workflow
```

## What's enforced vs. what's guidance

| Rule | How |
| :- | :- |
| Standards and saved project context in every session | `SessionStart` hook prints `standards/core.md` + `context/<repo>.md` |
| No push to main/master, no MR merges, `ai/` branches, `AI-ed: ` commit and MR-title prefix | `PreToolUse` guard denies |
| Infra repos' `.substitute` (real sensitive values) never read or written by Claude | `PreToolUse` guard denies |
| Windows host (`/mnt/<drive>/`, `*.exe`, PowerShell) | guard asks + `ask` rules in WSL user settings |
| Off the trusted WSL: ask before every change | guard asks unless `AGENTIC_TRUSTED_HOST=1` |
| Domain conventions (Go, Python, ...) | guidance in `standards/*.md`, read by agents |

The hooks need `python3` on the machine. If it's missing (e.g. native Windows), they
fail open with a notice, and Claude Code's normal "ask for permission" default applies.

Optional plugins (`k8s-tools`, `frontend-tools`, ...) go in `plugins/<name>/`
and get their own entry in `marketplace.json`.

## Install at user scope

```bash
git clone git@gitlab.com:<OWNER>/<REPO>.git ~/code/agentic-config
claude plugin marketplace add ~/code/agentic-config
claude plugin install platform-std@agentic-config
```

Adding the local clone means edits apply on the next session or `/reload-plugins`,
with no version bump. To track the hosted copy instead, add it by URL:
`claude plugin marketplace add https://gitlab.com/<OWNER>/<REPO>.git`.

On first enable, Claude Code prompts for the plugin options:
- `context_repo_path`: path to your clone (e.g. `~/code/agentic-config`)
- `checkpoint_pct`: default `40`
- `context_window_tokens`: default `200000`; use `1000000` on a 1M-context model (hooks
  aren't told the window size; once a session exceeds the setting, `1000000` is used)

Check with `claude plugin list` and `claude plugin details platform-std`.

### Trusted WSL host only

Merge `templates/user-settings.wsl.json` into `~/.claude/settings.json` on this WSL.
It allows everything inside WSL, asks for Windows-host commands, and sets
`AGENTIC_TRUSTED_HOST=1`. Don't copy it to any other machine: elsewhere the guard
asks before every change.

## Use in a consuming repo

1. Copy `templates/settings.json` to `<repo>/.claude/settings.json` and replace
   `<OWNER>/<REPO>`. Teammates who trust the repo are prompted to add the
   marketplace and enable `platform-std`.
2. Copy `templates/CLAUDE.md` to the repo root and fill in the TODOs.

## How the agents get used

- **Automatic delegation (subagents)**: Claude picks an agent when your request
  matches its `description`. `reviewer` says "use proactively", so it tends to run
  after changes. You can also name it: "have the infra agent look at this".
- **Agent team (on demand)**: `/platform-std:team <task>` asks the lead to spawn
  backend/frontend/infra teammates as needed, plus the reviewer, with a shared
  task list and direct messaging. It's a slash command, so a team starts only
  when you ask (or ask in plain words: "spawn an agent team for ...").

Caveat: while `CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS=1` is set, any subagent Claude
*names* launches as a teammate, so small teams can form without the command. Set
it to `0` in a repo that should only ever use plain subagents.

Teams need an interactive session (not `claude -p`), cost noticeably more tokens,
and teammates don't get the agent's `skills` frontmatter. Default display is
in-process (arrow keys + Enter in the agent panel); `"teammateMode": "tmux"` in
`~/.claude/settings.json` gives split panes.

## Project context checkpointing

A `UserPromptSubmit` hook reads the session transcript's latest token usage.
The first time usage crosses `checkpoint_pct` in a session, you get a notice and
Claude asks whether to save a checkpoint. If you agree, the `context-checkpoint` skill merges a flattened summary into
`<context_repo_path>/context/<repo-name>.md`. The `SessionStart` hook loads that
file into every new session in the repo.

Nothing is committed automatically: review and commit `context/` yourself.
Run `/platform-std:context-checkpoint` any time to save manually.

## Develop

```bash
claude plugin validate .
claude --plugin-dir ./plugins/platform-std   # try the plugin without installing
uv run --with pytest pytest tests            # guard hook tests
uvx ruff check . && uvx ruff format --check .
```

GitLab CI (`.gitlab-ci.yml`) only includes templates from the shared `gitlab-actions`
repo: `lint_all` (same checks, on merge requests and `main`) and `sync_to_github`.

Ship changes with the repo-local `release` skill: it picks the next version from
`CHANGELOG.md` on `origin/main`, works on `ai/<version>`, bumps plugin versions
(installed copies stay pinned until `version` changes), and opens the GitLab MR.

Rule: no secrets, tokens or real account IDs anywhere in this repo.
