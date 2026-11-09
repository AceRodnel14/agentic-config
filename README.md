# agentic-config

A Claude Code plugin marketplace holding my shared agents, skills and agent-team
launchers, plus a flattened "project context" store for my other repos.

```
.claude-plugin/marketplace.json   marketplace "agentic-config"
plugins/platform-std/             always-on standards plugin
  standards/                      core + Go, Python, frontend, containers, GitLab CI, OpenTofu
  agents/                         orchestrator (main session), reviewer, rnd, qa, rea, backend, frontend, infra
  settings.json                   makes orchestrator the main-session agent
  skills/context-checkpoint/      ships project context to context/ as an MR
  skills/esp-board/               /platform-std:esp-board [start|stop]  (board init via usbipd)
  hooks/hooks.json + scripts/     session_start, guard, context_checkpoint
plugins/agent-watch/              mod: animated subagent band + Agents pane (/agent-watch)
plugins/change-scope/             mod: Changes pane by folder (/changes) + ask-before-delete blast radius
plugins/burn-meter/               mod: plan usage (5h, 1w) in the band above the prompt; /burn-meter pane with bars
plugins/chime/                    mod: tones on the Windows host (WSL) when Claude asks or finishes (/chime)
context/<repo-name>.md            flattened context, one file per consuming repo
research/<topic>.md               rnd's research notes, one per topic (generic, cross-repo)
docs/<topic>.md                   runbooks for the user's homelab (placeholders only)
templates/                        consuming-repo settings, app starters, WSL user settings
templates/app/                    new Go app (backend): code, Dockerfile, compose, CI, self-hosting README
templates/app-web/                overlay for Go + React/Vite UI embedded in the binary (theme, ESLint)
templates/app-accounts(-web)/     optional overlays: users, sessions, master key, encryption, Postgres (+ UI)
templates/app-backup-all/         optional overlay on app-accounts: POST /api/backup-all
.claude/skills/release/           this repo's ai/<version> + MR workflow
```

## What's enforced vs. what's guidance

| Rule | How |
| :- | :- |
| Standards and saved project context in every session | `SessionStart` hook prints `standards/core.md` + `context/<repo>.md` |
| Warn when installed agentic-config plugins are behind `origin/main` | `SessionStart` hook shows a warning with the update commands |
| Every session is a team led by the orchestrator; idle teammates stay on standby | plugin `settings.json` (`agent`) + `agents/orchestrator.md` |
| No push to main/master, no MR merges, `ai/` branches, `AI-ed: ` commit and MR-title prefix | `PreToolUse` guard denies |
| No cluster changes from here: kubectl/helm only read, render and lint (apply, create, delete, install, upgrade, `--dry-run=server` denied) | `PreToolUse` guard denies |
| Infra repos' `.substitute` (real sensitive values) never read or written by Claude | `PreToolUse` guard denies |
| Windows host (`/mnt/<drive>/`, `*.exe`, PowerShell) | guard asks + `ask` rules in WSL user settings |
| Off the trusted WSL: ask before every change | guard asks unless `AGENTIC_TRUSTED_HOST=1` |
| Domain conventions (Go, Python, ...) | guidance in `standards/*.md`, read by agents |

The hooks need `python3` on the machine. If it's missing (e.g. native Windows), they
fail open with a notice, and Claude Code's normal "ask for permission" default applies.

Optional plugins (`k8s-tools`, `frontend-tools`, ...) go in `plugins/<name>/`
and get their own entry in `marketplace.json`.

### agent-watch (mod)

A function-hooks mod: while Claude works, a band above the prompt animates
(spinner + bouncing bar). With subagents running it names them, and the **Agents** pane
lists each one with its type, task, elapsed time, tool calls, last tool, model and, once
finished, tokens used; without subagents it shows elapsed time, tool calls and last tool.
The pane opens when a subagent starts; `/agent-watch` opens it any time. Setup is step 4 of the guide below;
test it with `claude plugin test plugins/agent-watch`.

### change-scope (mod)

A function-hooks mod with two parts:
- **Changes** pane: every file changed on the branch (vs the merge base with
  `origin/HEAD`, plus uncommitted and untracked files), grouped by folder, with status
  (A/M/D/?), `+/−` lines and ● for uncommitted. It opens the first time a tool changes
  files in a session; `/changes` opens it and prints the same list.
- **Blast radius**: any Bash command that deletes files (`rm`, `rmdir`, `unlink`,
  `git rm`, `git clean -f`, `find -delete`/`-exec rm`, `xargs rm`) always asks you
  first, even in auto mode. The prompt lists the files it deletes by folder and the
  files that may be affected: those that mention the path, name or import (JS/TS,
  Python, Go package path), plus the other files of a deleted Go file's package. A deny
  from your rules or the guard stays a deny.

Test it with `claude plugin test plugins/change-scope`.

### burn-meter (mod)

A function-hooks mod: plan usage as `5h 74% · 1w 53%` at the right end of the band above the
prompt, beside agent-watch's working line (yellow from 70%, red from 90%). The **Burn meter** pane
(one row per window: a bar, percent used and `resets in …`) opens on the session's first
turn, or with `/burn-meter`. It updates when a window moves; no projection. The desktop sidebar (Environment, Context,
Changes) is not open to mods. Setup is step 4c below;
test it with `claude plugin test plugins/burn-meter`.

### chime (mod)

A function-hooks mod for WSL: a short tone on the Windows host when Claude asks a question or
opens a permission dialog, and another when the main turn finishes with no subagent running.
`/chime on|off|test`. It runs only two fixed, low-volume `powershell.exe` tone commands (see
`plugins/chime/README.md`), nothing from input, and does nothing outside WSL. Setup is step 4d
below; test it with `claude plugin test plugins/chime`.

## Setup on a new machine

Everything installs at **user scope** (`~/.claude/`), so it applies to every repo and
every session on that machine, from the terminal or the desktop app.

### 1. Prerequisites

| Need | Why | Check |
| :- | :- | :- |
| Claude Code (CLI or desktop app) | runs the plugins; mods (`agent-watch`) need a build with function hooks (tested on 2.1.308+) | `claude --version` |
| `git` + an SSH key on GitLab | clone this repo, push MRs | `ssh -T git@gitlab.com` |
| `python3` | platform-std's hooks (standards, guard, checkpoint) | `python3 --version` |
| Node.js / `npx` (optional) | `npx -y @anthropic-ai/claude-code plugin validate .` where no `claude` binary is on `PATH` | `npx --version` |
| `uv` (optional) | run this repo's tests and ruff | `uv --version` |

### 2. Clone the repo

```bash
git clone git@gitlab.com:<OWNER>/agentic-config.git ~/agentic-config
```

Stay on `main`: the marketplace below reads plugins straight from the checked-out
branch, so a feature branch without a plugin's folder means that plugin won't load.

### 3. Add the marketplace and install platform-std

```bash
claude plugin marketplace add ~/agentic-config
claude plugin install platform-std@agentic-config
```

On first enable, Claude Code prompts for platform-std's options:
- `context_repo_path`: path to your clone (e.g. `~/agentic-config`)
- `checkpoint_pct`: default `40`
- `context_window_tokens`: default `200000`; set `1000000` if you run a 1M-context model
  (hooks aren't told the window size; once a session exceeds the setting, `1000000` is used)

### 4. Install the agent-watch mod

```bash
claude plugin install agent-watch@agentic-config
```

No options: the Agents pane opens when a subagent starts, or with `/agent-watch`.
New sessions load the mod; a session that is already open picks it up
after `/reload-plugins` or when resumed.

### 4b. Install the change-scope mod

```bash
claude plugin install change-scope@agentic-config
```

No options: the Changes pane opens on the first file change, or with `/changes`;
deletions ask with their blast radius.

### 4c. Install the burn-meter mod

```bash
claude plugin install burn-meter@agentic-config
```

No options: the usage shows in the band above the prompt; the pane opens on your first message, or with `/burn-meter`.

### 4d. Install the chime mod

```bash
claude plugin install chime@agentic-config
```

No options; `/chime off` mutes it.

### 5. Trusted WSL host only

Merge `templates/user-settings.wsl.json` into `~/.claude/settings.json` on that WSL.
It allows everything inside WSL, asks for Windows-host commands, and sets
`AGENTIC_TRUSTED_HOST=1`. Don't copy it to any other machine: elsewhere the guard
asks before every change.

### 6. Check it works

```bash
claude plugin list        # platform-std, agent-watch, change-scope, burn-meter, chime: ✔ enabled, Scope: user
```

Then start a session in any repo:
- The first reply knows the platform standards (`ai/` branches, `AI-ed: ` prefix):
  the SessionStart hook loaded them.
- The **Agents** pane opens by itself ("No subagents yet" until one runs; `/agent-watch`
  reopens it if closed); when a
  subagent runs, the animated band shows above the prompt.

### Updating

```bash
git -C ~/agentic-config pull
claude plugin marketplace update agentic-config
```

Installed plugins update when their `version` changes (every release bumps it); start a
new session or run `/reload-plugins`. To track the hosted copy instead of a local clone,
add the marketplace by URL: `claude plugin marketplace add https://gitlab.com/<OWNER>/agentic-config.git`.

## Use at work (work mode)

At work, install from the **GitHub mirror** (clone it and add the clone, or add it by URL):

```bash
git clone https://github.com/<OWNER>/agentic-config.git ~/agentic-config
claude plugin marketplace add ~/agentic-config
claude plugin install platform-std@agentic-config
```

Set `context_repo_path` to that clone as usual (it's only read). Skip step 5: without
`AGENTIC_TRUSTED_HOST=1`, every change asks for confirmation.

Work mode is on when the agentic-config marketplace comes from GitHub
(`known_marketplaces.json` source, or the local clone's `origin`). It fails closed: only
a source that resolves to a non-GitHub git origin counts as home; if it can't be read,
it's work mode. Each session then shows `platform-std: work mode ...`, and:
- agents only edit the working tree of the repo you name: the guard denies `git commit`,
  `push`, `pull`, `merge`, `rebase`, `cherry-pick`, `revert`, `am`, `send-email`,
  `request-pull`, `update-ref`, `send-pack`, `fast-import` and `worktree` (except
  `worktree list`), also inside `bash -c`, `eval`, `( )` or `find -exec`; PR/MR creation
  (`gh pr`, `glab mr`, `bb`, `curl`/`gh api` to a pull-requests API); `EnterWorktree`,
  agents with worktree or remote isolation, Artifact publishing, `ArtifactData`/`ArtifactComments`
  writes, and every MCP tool whose name isn't a read verb (`read`, `get`, `list`, `query`,
  `search`, `view`, `fetch`, `export`, ...). It's a safety net
  for the agents' own rules, not a sandbox: deliberately hidden commands (`$g push`)
  aren't parsed;
- the reviewer reviews the uncommitted diff and reports in chat; you commit and open the PR;
- nothing is written to the agentic-config checkout (no `context/`, no `research/`), and
  the context checkpoint never asks.

If work mode shows up at home, check `claude plugin marketplace list` and
`git -C ~/agentic-config remote get-url origin`.

## Use in a consuming repo

1. Copy `templates/settings.json` to `<repo>/.claude/settings.json` and replace
   `<OWNER>/<REPO>`. Teammates who trust the repo are prompted to add the
   marketplace and enable `platform-std`.
2. Don't add a `CLAUDE.md`: the repo's context lives in `context/<repo-name>.md` here,
   saved through the `context-checkpoint` skill (an existing one is migrated when the repo is next worked on).

## How the agents get used

- **Orchestrator as the main session**: platform-std's `settings.json` sets
  `"agent": "orchestrator"`, so every session in a repo with the plugin enabled runs
  as `platform-std:orchestrator`, the team lead. It consults the reviewer on every
  change, sends new topics to rnd, hands each task to its owner (rea, backend,
  frontend, infra, qa) as a named teammate, and does tasks nobody owns itself. The
  reviewer reviews everyone's work, the orchestrator's included, and finalises the MR.
- A user-level `"agent"` in `~/.claude/settings.json` or `claude --agent <name>`
  overrides the plugin default for a session.

Teammates form only while `CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS=1` is set (both
settings templates set it); without it the orchestrator's named agents run as plain
subagents.

Teams need an interactive session (not `claude -p`), cost noticeably more tokens,
and teammates don't get the agent's `skills` frontmatter. Default display is
in-process (arrow keys + Enter in the agent panel); `"teammateMode": "tmux"` in
`~/.claude/settings.json` gives split panes.

## Project context checkpointing

A `UserPromptSubmit` hook reads the session transcript's latest token usage.
The first time usage crosses `checkpoint_pct` in a session, you get a notice and
Claude asks whether to save a checkpoint. It also asks after it has learned how a repo works,
and when a change is done. If you agree, the orchestrator drafts a flattened summary. The
reviewer then opens an `ai/context-<repo-name>` MR with `context/<repo-name>.md` in this repo.
It works from a git worktree on `origin/main`, so your checkout is left alone. The `SessionStart`
hook loads that file from the last-fetched `origin/main` (no pull needed; falls back to the checkout) into every new session in the repo.

You merge the context MR; it needs no CHANGELOG entry or version bump.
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

---

_Developed with assistance from Claude (Claude Opus 5.5, Claude Sonnet 5.5)._
