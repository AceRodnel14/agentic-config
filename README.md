# agentic-config

My shared workflow, standards and project context for **Codex**, **Claude Code**,
**Kiro CLI v3** and **Google Antigravity** (experimental). `AGENTS.md` defines the
workflow. `build.py` combines it with `core/` for the Claude Code, Kiro and Antigravity
adapters. Use `install.sh` and `uninstall.sh` to manage the user setup for each tool.

```
AGENTS.md                         shared workflow for the main session and executors
CLAUDE.md                         one-line import for Claude Code compatibility
core/                             shared standards, roles and hook logic
  standards/                      core and task-specific standards, including browser and MR delivery
  roles/                          orchestrator (main session), reviewer, rnd, qa, rea, backend, frontend, infra
  scripts/                        guard_rules.py (check(Call) -> decision), context.py (saved context)
build.py                          core/ + adapters/<tool>/mapping.json -> generated trees (committed)
install.sh / uninstall.sh         user setup for claude|kiro|antigravity|codex
.claude-plugin/marketplace.json   marketplace "agentic-config" (sources under adapters/claude/)
adapters/claude/
  source/platform-std/            hand-written Claude-only parts: plugin.json, settings.json, hooks, skills,
                                  scripts (session_start, guard entry, context_checkpoint), notes/core-claude.md
  platform-std/                   GENERATED always-on standards plugin (never edit by hand)
    standards/ agents/            from core/ (+ Claude notes appended to core.md)
    settings.json                 makes orchestrator the main-session agent
    skills/context-checkpoint/    ships project context to context/ as an MR
    skills/esp-board/             /platform-std:esp-board [start|stop]  (board init via usbipd)
    hooks/hooks.json + scripts/   session_start, guard, context_checkpoint
  agent-watch/                    mod: animated subagent band + Agents pane (/agent-watch)
  change-scope/                   mod: Changes pane by folder (/changes) + ask-before-delete blast radius
  burn-meter/                     mod: plan usage (5h, 1w) in the band above the prompt; /burn-meter pane with bars
  chime/                          mod: tones on the Windows host (WSL) when Claude asks or finishes (/chime)
adapters/kiro/                    mapping.json, scripts/ (guard, session start), extra/ notes,
                                  generated/ (mirrors ~/.kiro)
adapters/antigravity/             mapping.json, scripts/, extra/ notes, generated/ (mirrors ~/.gemini/config)
context/<repo-name>.md            flattened context, one file per consuming repo (all tools)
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

In Claude Code (Kiro and Antigravity: see [Other tools](#other-tools-kiro-and-antigravity)):

| Rule | How |
| :- | :- |
| Core standards and a project context summary at session start | `SessionStart` hook publishes the core, summary, and full-note pointer |
| Warn when installed agentic-config plugins are behind `origin/main` | `SessionStart` hook shows a warning with the update commands (directory marketplace: when the checkout is behind `origin/main`) |
| Main session handles routine work and can delegate on request | plugin `settings.json` (`agent`) + workflow from `AGENTS.md` |
| No push to main/master, no MR merges, `ai/` branches, `AI-ed: ` commit and MR-title prefix | `PreToolUse` guard denies |
| No cluster changes from here: kubectl/helm only read, render and lint (apply, create, delete, install, upgrade, `--dry-run=server` denied) | `PreToolUse` guard denies |
| Infra repos' `.substitute` (real sensitive values) never read or written by Claude | `PreToolUse` guard denies |
| Windows host (`/mnt/<drive>/`, `*.exe`, PowerShell) | guard asks + `ask` rules in WSL user settings |
| Off the trusted WSL: ask before every change | guard asks unless `AGENTIC_TRUSTED_HOST=1` |
| Domain conventions (Go, Python, ...) | guidance in `standards/*.md`, read by agents |

The hooks need `python3` on the machine. If it's missing (e.g. native Windows), they
fail open with a notice, and Claude Code's normal "ask for permission" default applies.
If one of the guard's own rules crashes, the guard blocks that tool call (since 1.0.0).

Optional Claude plugins (`k8s-tools`, `frontend-tools`, ...) go in `adapters/claude/<name>/`
and get their own entry in `marketplace.json`.

### agent-watch (mod)

A function-hooks mod: while Claude works, a band above the prompt animates
(spinner + bouncing bar). With subagents running it names them, and the **Agents** pane
lists each one with its type, task, elapsed time, tool calls, last tool, model and, once
finished, tokens used; without subagents it shows elapsed time, tool calls and last tool.
The pane opens when a subagent starts; `/agent-watch` opens it any time. Setup is step 4 of the guide below;
test it with `claude plugin test adapters/claude/agent-watch`.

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

Test it with `claude plugin test adapters/claude/change-scope`.

### burn-meter (mod)

A function-hooks mod: plan usage as `5h 74% · 1w 53%` at the right end of the band above the
prompt, beside agent-watch's working line (yellow from 70%, red from 90%). The **Burn meter** pane
(one row per window: a bar, percent used and `resets in …`) opens on the session's first
turn, or with `/burn-meter`. It updates when a window moves; no projection. The desktop sidebar (Environment, Context,
Changes) is not open to mods. Setup is step 4c below;
test it with `claude plugin test adapters/claude/burn-meter`.

### chime (mod)

A function-hooks mod for WSL: a short tone on the Windows host when Claude asks a question or
opens a permission dialog, and another when the main turn finishes with no subagent running.
`/chime on|off|test`. It runs only two fixed, low-volume `powershell.exe` tone commands (see
`adapters/claude/chime/README.md`), nothing from input, and does nothing outside WSL. Setup is step 4d
below; test it with `claude plugin test adapters/claude/chime`.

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

With the marketplace added from a local clone (a directory marketplace, as above), Claude
Code reads the plugins straight from the folder, so pulling is the update:

```bash
git -C ~/agentic-config switch main
git -C ~/agentic-config pull --ff-only
```

Then start a new session or run `/reload-plugins`. `claude plugin update` isn't needed
(it reports "nothing to update"), and a pull mid-session takes effect at the next reload.
`installed_plugins.json` keeps old cache paths for these plugins; they're unused
(`claude plugin list` shows the real "Read from" folder).

To track the hosted copy instead of a local clone, add the marketplace by URL:
`claude plugin marketplace add https://gitlab.com/<OWNER>/agentic-config.git`. Those
installs update when a plugin's `version` changes (every release bumps it):

```bash
claude plugin marketplace update agentic-config
claude plugin update platform-std@agentic-config
```

(and `claude plugin update <mod>@agentic-config` for each installed mod), then restart.
`./install.sh claude` runs the marketplace add or update and the plugin updates for you.

## Codex setup across projects

```bash
~/agentic-config/install.sh codex
```

The installer copies the shared workflow into a managed section of your user-wide
`AGENTS.md` under `${CODEX_HOME:-$HOME/.codex}`. It uses a non-empty
`AGENTS.override.md` when that is your active user instructions file. Existing
personal text stays in place. If you previously linked the file directly to this
checkout's `AGENTS.md`, the installer converts that link to a managed copy.

After pulling updates, run the same command again and start a new Codex session.
For repos that use platform-std, the installed guidance points to the standards in
this checkout. Keep each project's own commands and conventions in its `AGENTS.md`.
[Codex instruction discovery](https://learn.chatgpt.com/docs/agent-configuration/agents-md#how-codex-discovers-guidance).

## Uninstall

Run the command for the tool you want to remove. Each command can be rerun.

- `~/agentic-config/uninstall.sh claude` removes user-scope plugins from the `agentic-config` marketplace
  and its user-scope registration. Plugin data is kept. If another scope is using
  its plugins, that scope and its marketplace access are preserved.
  [Claude plugin management](https://code.claude.com/docs/en/plugins/install#manage-plugins-from-your-shell).
- `~/agentic-config/uninstall.sh kiro` removes the installed platform-std files and clears the user default
  agent if it selects `platform-std-orchestrator`. [Kiro settings](https://kiro.dev/docs/cli/reference/settings/).
- `~/agentic-config/uninstall.sh antigravity` removes the installed platform-std files and its two named
  entries in `hooks.json`. Other hook entries stay in place. Choose another
  agent in `/agents` if you selected the removed orchestrator.
- `~/agentic-config/uninstall.sh codex` removes its managed guidance from either global instructions file
  and preserves personal text and the rest of the Codex profile.

Use the same profile environment variables you used for installation. Start a new
session in the affected tool after uninstalling.

## Use in a consuming repo

- Copy `AGENTS.md` to the project root or merge its workflow into the project's existing
  `AGENTS.md`. Add the project's own verification commands and applicable standards
  paths. Keep saved project facts in `context/<repo-name>.md` here.
- Codex, Kiro and Antigravity can load the root file directly. For Kiro custom agents,
  add applicable steering files to the agent's `resources` when they are needed.
  [Codex instructions](https://learn.chatgpt.com/docs/agent-configuration/agents-md),
  [Kiro steering](https://kiro.dev/docs/steering/),
  [Antigravity rules](https://antigravity.google/docs/rules/).
- For Claude Code, add the line `@AGENTS.md` to a root `CLAUDE.md` for sessions that
  need the import. To use the Claude plugin, copy `templates/settings.json` to
  `<repo>/.claude/settings.json` or merge its entries and replace `<OWNER>/<REPO>`.
  [Claude Code project instructions](https://code.claude.com/docs/en/memory#share-one-file-with-other-coding-tools).

## How the agents get used

The main session implements and verifies routine changes. For a handoff, request one
executor and name its scope. The main session supplies the relevant context, reviews
the result and integrates it. For example, “Delegate the parser fix to one executor.
Limit edits to the parser and its tests.”

- **Codex** reads the shared workflow from this checkout or its user-wide
  installation. It can use the built-in `worker` for a requested handoff.
  Codex applies its own sandbox and approval settings.
  [Codex subagents](https://learn.chatgpt.com/docs/agent-configuration/subagents).
- **Claude Code** uses the plugin orchestrator. It defaults to Sonnet for the
  lighter-model trial. Select Opus for deeper work with `/model` when available.
  Use plain specialist subagents for a single handoff. To use Agent Teams in a
  session, enable `CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS=1` and ask for teammates.
  [Claude model configuration](https://code.claude.com/docs/en/model-config).
- **Kiro and Antigravity** use their installed orchestrator and specialist agents.
  Kiro's orchestrator defaults to the existing Sonnet mapping. Antigravity follows
  the selected session model. Codex uses the session's model selection.

The installed orchestrators follow the repository's `AGENTS.md`. For a requested
handoff in a repo without shared workflow guidance, they read the installed
workflow reference generated from this repository's `AGENTS.md`. Browser and MR
delivery procedures load through the dedicated standards when the task needs them.

## Project context checkpointing

A `UserPromptSubmit` hook reads the session transcript's latest token usage.
The first time usage crosses `checkpoint_pct` in a session, you get a notice and
Claude asks whether to save a checkpoint. If you agree, the main session drafts a
flattened summary and opens an `ai/context-<repo-name>` MR with `context/<repo-name>.md`
in this repo, using a worktree based on `origin/main`. The hook skips transcript
processing after the notice has fired. At startup, Claude Code, Kiro, and
Antigravity load the note's summary and a pointer to the full note at the last-fetched
`origin/main`, with the checkout as a fallback. For Codex, reference the applicable
note from the project's `AGENTS.md` if the project uses saved context.
See the [context format](context/README.md).

You merge the context MR; it needs no CHANGELOG entry or version bump.
Run `/platform-std:context-checkpoint` any time to save manually. (Claude Code only.)

## Other tools: Kiro and Antigravity

The same standards, roles, guard rules and saved project context, generated from `core/`.
`install.sh` copies the generated files (never symlinks), fills in the paths, prunes
`platform-std-*` files it no longer generates, and leaves every other file alone. It
never edits the tool's settings, permissions or MCP files. Rerun it after every pull.

| | Claude Code | Kiro CLI v3 | Antigravity (experimental) |
| :- | :- | :- | :- |
| Installed to | plugin marketplace | `~/.kiro` (`KIRO_HOME`) | `~/.gemini/config` (`AGY_HOME`) |
| Standards | `core.md` at session start | steering (`core` always, others on demand) | rules (`core` always on, others `glob`/`model_decision`) |
| Saved project context summary | `SessionStart` hook | `SessionStart` hook stdout | `SessionStart` hook `injectSteps` |
| Delegation | orchestrator + specialist subagents | orchestrator + specialist subagents | orchestrator (`mainAgent`) + specialist subagents |
| Guard (git/MR rules, `/mnt`, `.substitute`) | `PreToolUse` deny/ask | `PreToolUse` exit 2 (asks become denies) + agent `permissions` deny | `PreToolUse` deny/ask JSON |
| Context checkpoint, esp-board, mods | yes | no | no |

### Kiro CLI v3

```bash
./install.sh kiro
kiro-cli settings --global chat.defaultAgent platform-std-orchestrator
```

Kiro hooks can't ask, so anything the standards say to ask first (Windows executables,
installs off the trusted host) is blocked; the agent asks in chat and you run it. Not yet
checked on a real install: the built-in tool names the hook receives, that exit 2 blocks,
that `SessionStart` output reaches the context, and the model IDs (`kiro-cli chat --list-models`;
the agents use `claude-opus-5.5` and `claude-sonnet-5.5`).

### Antigravity (experimental)

```bash
./install.sh antigravity
```

Then select `platform-std-orchestrator` in `/agents`. Each generated agent declares
explicit `tools` (`read_file`, `write_file`, `edit_file`, `run_command`, etc.; plus
`invoke_subagent` on `orchestrator`) and `commandExecutionPolicy: eager`
(so git/MR commands, Docker, `uv` and WSL Chrome via Playwright/CDP run without sandbox
prompts while `PreToolUse` blocks forbidden actions). If you already have a
`~/.gemini/config/hooks.json`, install stops and prints the entries to merge by hand.
Project guidance comes from the project-root `AGENTS.md`.

Limits, mostly unconfirmed across all surfaces:
- What Antigravity does when a hook crashes or times out isn't documented; the guard
  blocks on its own errors, but a crash before it runs may let the call through.
- `hooks.json` matches Antigravity IDE (`read_file`, `write_file`, `edit_file`) and
  App/CLI (`view_file`, `write_to_file`, `replace_file_content`, `multi_replace_file_content`,
  `list_dir`, `find_by_name`, `grep_search`) file tools, browser/MCP tools
  (`open_browser_url`, `browser_.*`, `call_mcp_tool`, `mcp_.*`), and `run_command`; whether
  Antigravity App/CLI accept the IDE tool names in `agents/*.md` `tools:` is unconfirmed.
- The App and IDE deny lists live in the UI and can't be generated. The real barrier for
  `main` is the protected branch on the server.
- Optional second layer for the CLI, added by hand to `~/.gemini/antigravity-cli/settings.json`:
  `"permissions": {"deny": ["git push * main", "git push * master", "glab mr merge*"]}`
  (check the key names against the CLI docs first).
- All 8 agents use `model: inherit` (`agy` accepts only `inherit`, `pro`, `flash`, or
  `flash_lite` in `agents/*.md`, not exact model IDs), so subagents follow the active
  session model and switch cleanly between Claude 5.5 and Gemini 4 Neon via the model
  picker or `/model` with no config changes.
- Domain rules use `trigger: glob` (`go`, `python`, `terraform` with comma-separated
  `globs`) or `trigger: model_decision` (`apps`, `containers`, `embedded`, `frontend`,
  `gitlab-ci`); subagents still read their matching rule file by path. ESP32 board
  flash/monitor commands are denied by the guard and handed to the user.
- Recommended trusted-WSL local setup (configured in the Antigravity UI or
  `~/.gemini/config/config.json`; `install.sh` never edits user settings): **Turbo**
  preset (`eager` auto-execution, Terminal Sandbox disabled), non-workspace file access
  allowed (for cross-repo tasks and `agentic-config` context worktrees), and Docker
  access for the WSL user (`docker` group) so `./manual_cicd_lint.sh` and local
  `docker` / `docker compose` checks run directly. If using a stricter permission preset,
  reusable allow rules are `command(git fetch)`, `command(git checkout)`, `command(git add)`,
  `command(git commit)`, `command(git worktree)`, `command(./manual_cicd_lint.sh)`, and
  `command(/usr/bin/google-chrome)`.

## Develop

After changing `AGENTS.md` or files under `core/` or `adapters/`, regenerate and commit the generated trees
with it (`tests/test_build.py` fails when they're stale):

```bash
python3 build.py
python3 build.py --check
claude plugin validate .
claude --plugin-dir ./adapters/claude/platform-std   # try the plugin without installing
uv run --with pytest pytest tests
uvx ruff check . && uvx ruff format --check .
shellcheck install.sh uninstall.sh
```

Edit `core/` and `adapters/<tool>/source|scripts|extra|mapping.json`, never the generated
`adapters/claude/platform-std/`, `adapters/kiro/generated/` or `adapters/antigravity/generated/`.

GitLab CI (`.gitlab-ci.yml`) only includes templates from the shared `gitlab-actions`
repo: `lint_all` (same checks, on merge requests and `main`) and `sync_to_github`.

Ship changes with the repo-local `release` skill: it picks the next version from
`CHANGELOG.md` on `origin/main`, works on `ai/<version>`, bumps plugin versions
(installed copies stay pinned until `version` changes), and opens the GitLab MR.

Rule: no secrets, tokens or real account IDs anywhere in this repo.

---

_Developed with assistance from AI (Claude Opus 5.5 and Claude Sonnet 5.5 in Claude Code, Gemini 4 in Antigravity, GPT-6 in Codex)._
