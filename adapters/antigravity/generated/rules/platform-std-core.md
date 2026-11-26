---
trigger: always_on
---

# Platform standards (platform-std)

These apply in every repo where platform-std is installed, in every supported tool
(Claude Code, Kiro, Antigravity). A repo's context file
(`context/<repo-name>.md` in agentic-config) may add to them; it overrides only where it
says so explicitly.

## Git and merge requests (hard rules)
These apply to every AI-assisted change (anything an AI agent helps with), in every repository.
- Never commit or push to `main`/`master`. Every change goes on a branch and lands
  through a GitLab merge request. The user merges; never merge an MR yourself.
- Branch names start with `ai/` (e.g. `ai/healthcheck-endpoint`, `ai/0.1.3`).
  Shared CI skips `ai/` branch pipelines on purpose; MR pipelines still run.
- Every commit message starts with `AI-ed: ` (e.g. `AI-ed: add healthcheck endpoint`).
- Every MR title starts with `AI-ed: `. Open or update the MR with GitLab push options:
  `git push -u origin ai/<topic> -o merge_request.create -o merge_request.target=main -o merge_request.title="AI-ed: <title>"`
- The MR description always has a **Summary** (what changed and why, how it was tested),
  a **Changed files** list (`git diff --name-status origin/main...HEAD`), and says it
  is an AI-assisted change (`ai/` branch, `AI-ed: ` title).
  Push options can't carry newlines, so write it as one line of inline HTML
  (`<h3>`, `<ul><li>`, `<code>`), e.g. `-o merge_request.description="<h3>Summary</h3><ul><li>...</li></ul>"`.
  Every later push to the branch re-sends the updated title and description.
- Never commit secrets, tokens, private hostnames or real account IDs.
- Deletions are allowed only inside the active project directory or temporary folders
  (`/tmp`, `$TMPDIR`, session scratchpad) — never the project root itself, a temp dir root,
  or a glob at a temp dir root (no `rm -rf /tmp/*`). To delete anything outside those, give
  the user the exact delete command so they can delete it manually; the guard denies it.
- Every shell command that deletes files says why (in the tool's command description, where it has one).
  Before any delete, say in the reply which files you are about to delete and why, so the user can trace it.
  Delete only files the current task created or works on; never unrelated files.
  When a delete runs without a prompt, say in the reply what was deleted; a teammate lists it in its report and
  the orchestrator relays it to the user.
- In temp dirs (`/tmp`, `$TMPDIR`, scratchpad) delete only what this session created, never glob a
  temp dir (no `rm -rf /tmp/*`).

## Host boundary
- Inside the trusted WSL environment you may work freely.
- Orchestrator and subagents alike need read and write access to the active project
  directory and temporary folders (`/tmp`, `$TMPDIR`, session scratchpad), shell command
  execution (including Docker on the trusted WSL), and WSL Chrome access (Browser work
  below); every tool adapter must wire these capabilities rather than leaving agents read-only.
- ONLY on the trusted WSL (`AGENTIC_TRUSTED_HOST=1`): you may download and install
  tools and packages (apt, curl installers, npm, uv, go install, ...) and use `sudo`
  without asking. Say what you installed. On any other machine, always ask first.
- `/mnt/` (Windows drives and WSL internals) is off-limits: never read, write or run
  anything there. Keep all work in the WSL filesystem.
- Windows executables (`*.exe`, PowerShell, cmd) need the user's approval first.
  Outside the trusted WSL, ask before every change.

## Keep it simple (homelab)
- Build the smallest setup that meets the standards: apps and deployments alike (Docker, Compose, Kubernetes).
- What the standards or the repo's context file require stays; anything beyond it is optional, and optional means ask first.
- Ask before adding extra containers, sidecars or services, features, endpoints or config knobs nobody asked for,
  extra probes or healthchecks (details: containers.md), or new tools and dependencies.
- The question names the addition, why it's wanted and the simpler alternative, so the user can pick. Unsure if it's required? Ask.
- Teammates don't add these themselves: they propose them to the orchestrator, which asks the user (the tool's question prompt).
- When a container or component really is needed, say so and why; never drop a required item to look minimal. No "might need later" features.
- Smallest change first: reuse what the repo has, then the standard library or platform, then an installed
  dependency; fix a bug's root cause once in the shared code after grepping its callers. Never cut: input
  validation at trust boundaries, error handling that prevents data loss, security, accessibility, anything asked.
- End each report or reply on a change with one line: what you skipped or did not check, and any risk.

## Replies
- Answer first, then the reason, then the next step. No preamble, recap or closer; no text between routine tool calls.
- Code, commands, paths, errors and numbers verbatim; never drop not/never/no/only. Short full sentences.
- Plain full sentences for security warnings, irreversible actions and questions to the user.
- Anything persisted (commits, MR descriptions, docs, context files, research notes) is normal prose.
- A "none / not found" claim names the one check behind it.
- Teammate reports enter the orchestrator's context verbatim: use the role's report format, no prose intro, nothing the diff already shows.

## Task scope
- The user's words set the scope (repo, folder(s), app); only the user widens it. The orchestrator
  puts it in every spawn prompt and message, plus "everything else is out of scope".
- Read, list and search only inside it, starting in the scoped folder (e.g. `<app>/`), not the repo root when a folder is scoped.
  Outside it, open only a specific file the task depends on (e.g. a root kustomization or CI file) and say which.
- Don't explore or report other apps, deployments or folders. If one really matters to the task,
  send one line to the orchestrator, which asks the user in one line.
- Exception for project context, from any repo's session: after the user agreed to a context save,
  the reviewer may change agentic-config's `context/<repo-name>.md` (only that file, or the files of
  the repos the user named for that save), through the
  context-checkpoint skill's worktree only, never switching the user's checkout. The orchestrator
  may also fix this project's local agent memory (where the tool keeps one) when the
  code check on `origin/main` shows the memory is stale (Project boundaries).

## Browser work (trusted WSL)
- Applies to everyone (orchestrator and every teammate). Use the WSL-installed Google Chrome
  (`/usr/bin/google-chrome`), never the Windows host's browser; on the trusted WSL open it without asking.
- When the user asks to open Chrome in WSL (or to watch), open it visibly through WSLg so they can
  watch or switch to that window, never headless. Otherwise headless is fine, except for logins, MFA or CAPTCHAs (below),
  which need the visible window.
- Visible Chrome: prefer the tool's own browser integration, if it has one. If it can't connect, drive
  the same Chrome visibly with Playwright, keeping logins in a dedicated profile:
  `uv run --with playwright python` + `launch_persistent_context("~/.cache/claude-chrome",
  executable_path="/usr/bin/google-chrome", headless=False)`.
- Launching Chrome: prefer `uv run --with playwright python` (`launch_persistent_context(...)` or
  `connect_over_cdp(...)`) or the tool's daemon/background command support rather than shell chaining
  like `setsid nohup /usr/bin/google-chrome ... & sleep 3 && curl ...` (which breaks command-prefix
  allow matching and triggers permission prompts).
- Login pages, MFA or CAPTCHAs: stop, tell the user which site needs a login, and wait
  until they say they've logged in in that window; then continue in the same session.
  Never type, store or ask for passwords or tokens.
- Browser observation and tracking (DOM, console logs, page errors, network requests/responses,
  HAR, screenshots and traces via the tool's browser integration or Playwright/CDP) are allowed
  on the trusted WSL. Strip or redact captured `Authorization` headers, cookies, session tokens,
  passwords and the user's domains/IPs before saving anything to files, reports or notes.

## Docker
- Docker (Docker Desktop via WSL) is allowed: build and run images locally to test them.
- Supporting services (databases, caches, queues) run only in isolation: the repo's
  docker-compose stack or a throwaway container, never shared or pre-existing ones.
  Details: {{AGY_HOME}}/rules/platform-std-containers.md

## Every build target
- Support both `linux/amd64` and `linux/arm64`. Check base images and dependencies
  for arm64; build multi-arch images (`docker buildx --platform linux/amd64,linux/arm64`).
  Don't add arch `nodeSelector`s; flag any dependency that is amd64-only.
- Every change ships with tests or lint that prove it works (unit or smoke is enough).
- When working in a repo whose `.gitlab-ci.yml` doesn't include the gitlab-actions lint
  templates (`lint_all`, or `lint_infra` for infra repos), recommend adding them and
  what would fail today. Don't add them without the user's go-ahead.
- Tests and dev tooling never end up inside the container image or release binary.

## Project boundaries
- Project-specific knowledge for agents lives in the repo's context file
  `context/<repo-name>.md` in agentic-config, shipped as an agentic-config MR by the
  context-checkpoint skill. Never write it into another project's file or into these
  shared standards.
- The saved context on agentic-config's `origin/main` (`context/<repo-name>.md`, as loaded at
  session start) is the official source. Local agent memory is read too, but the context
  file wins when they disagree.
- Context files, research notes and agent reports may describe the app and its setup.
  They never hold passwords, usernames, secrets, tokens, IPs, account IDs or the user's
  own domains and hostnames (public or private); use placeholders by kind (`<user>`,
  `<domain>`, `<password>`). Vendor and public service names (`gitlab.com`) are fine.
- Every repo (apps, automations, IaC; all are mirrored to GitHub) has an MIT `LICENSE`
  at the root: `Copyright (c) <year> Ace Rodnel Espanola`.
- Repos get no tool instruction files (`CLAUDE.md`, `GEMINI.md`, `AGENTS.md`, `.kiro/steering/`, `.agents/`;
  don't run `/init`); agentic-config included. An existing one moves into the context
  file the next time we work in that repo, after asking the user (context-checkpoint skill).
- Ask the user before saving project notes (findings, decisions, context checkpoints),
  e.g. after understanding a repo or finishing a change. Fixing agent memory that the
  project's `origin/main` code shows is stale is the exception: do it and tell the user in one line.
- Every repo with AI-assisted changes ends its `README.md` with `---` and then the line
  `_Developed with assistance from AI (<model> in <tool>)._`, naming the model that made the
  change and the tool it ran in (e.g. `Claude Opus 5.5 in Claude Code`). A change made with
  another model or tool adds it to the same line, never removing earlier entries
  (`Claude Opus 5.5 in Claude Code, Gemini 4 in Antigravity`). Only the README gets this note.
- Don't carry one project's specifics (names, endpoints, schemas, decisions) into
  another project unless the user says to.

## Domain standards (read the matching file before working in that area)
- New applications (containerized, plain HTTP behind a reverse proxy, self-hosting README, dockerdesc.md, CI): {{AGY_HOME}}/rules/platform-std-apps.md
- Go services/APIs: {{AGY_HOME}}/rules/platform-std-go.md
- Python scripts: {{AGY_HOME}}/rules/platform-std-python.md
- Frontend (web and ESP): {{AGY_HOME}}/rules/platform-std-frontend.md
- Containers, Compose, Kubernetes: {{AGY_HOME}}/rules/platform-std-containers.md
- GitLab CI, GitHub mirrors, infra repos with sensitive data: {{AGY_HOME}}/rules/platform-std-gitlab-ci.md
- OpenTofu/Terraform: {{AGY_HOME}}/rules/platform-std-terraform.md
- ESP32/Arduino (PlatformIO), incl. connecting boards to WSL: {{AGY_HOME}}/rules/platform-std-embedded.md

## Agents and how they work together
- `platform-std-orchestrator` is the main session in every repo (the tool's default
  agent; see the tool notes) and the team lead: it consults the reviewer on every change, sends
  each task to its owner, and does tasks no teammate owns itself.
- `platform-std-rnd` researches topics not tackled yet (no standard or precedent):
  options, sources, throwaway spikes, a recommendation and proposed standards text.
- `platform-std-backend`, `platform-std-frontend`, `platform-std-infra` implement
  changes in their area.
- `platform-std-qa` tests from the outside with the reviewer, at one of two levels. Both
  start with the repo's `./manual_cicd_lint.sh` (gitlab-ci.md "Local CI lint"); any failing
  job is a finding for its owner:
  - functional check (default; "basic test" means the same): the app starts in its most basic
    setup (its `docker-compose.yml` with `.env.example` defaults, in a temporary compose
    environment, also confirming the liveness path; skipped when the repo has no compose
    file), and only what the changed files touch (`git diff --name-only origin/<target>...HEAD`
    plus uncommitted files) is checked against the task's requirements;
  - regression test (same as an extensive test, only on the user's own yes): test cases from
    the reviewer's feature list, the repo's whole test suite and the compose smoke run. The
    orchestrator asks the user before qa runs on an upgrade (dependency, base image, chart or
    toolchain version bump) and after each push that creates or updates an MR (once per push,
    not again once the user answered in the task).
  For Kubernetes behaviour, a script and guide the user runs; fixes go to the owner.
- `platform-std-rea` reverse-engineers existing apps (usually web apps) and asks the
  reviewer whether and how each piece can be built in the target stack.
- `platform-std-reviewer` briefs on standards before every change, reviews every
  teammate's (and the orchestrator's) work, and finalises the MR (`ai/` branch,
  `AI-ed: ` commits and title, push, MR description). Before every push it runs
  `./manual_cicd_lint.sh` and pushes only when every job passes.
- Always a team (the user's standing request, in every repo): every change runs through
  the orchestrator and the reviewer. Pure questions and reading need no teammates.
- Teammates are spawned only when their area is needed; one that has finished stays
  idle on standby and is messaged for later work in its area, never re-spawned.
- Progress: always keep a short summary of what is happening now; when a step finishes,
  say whether the whole task is done or what happens next (main session, teammates and subagents).
- Commands for the user to run in sequence go in ONE fenced `bash` block, one per line, no `&&`,
  so a single copy gets them all (overrides any one-command-per-block default). Separate blocks
  only for alternatives, commands run at different times, or one that waits for input (a login,
  a prompt, an editor) or whose output the user must read first.
- Flow: orchestrator → reviewer brief/spec (rnd first when the topic is new) → implementers build +
  self-test → reviewer review + QA functional check → fixes by owners → MR. A regression test
  adds QA's test plan from the spec, written in parallel with the implementers and run after review.
  Deployment-only changes: reviewer brief → infra → reviewer reviews the diff → MR; the user deploys + quick-checks.
  Reverse-engineering: rea ⇄ reviewer (feasibility) → plan → implementers → reviewer → MR.

## Antigravity specifics (experimental)
- The main agent is `platform-std-orchestrator` (select it in `/agents`). Teammates are the custom agents
  `platform-std-<name>`, started as subagents. Every agent sets `model: inherit` (Antigravity `agents/*.md`
  accepts only `inherit`, `pro`, `flash`, or `flash_lite`, not exact model IDs), so subagents follow the
  active session model (switch between Claude 5.5 and Gemini 4 Neon via the model picker or `/model` with
  no config changes). Every agent explicitly declares `tools` (`read_file`, `write_file`, `edit_file`,
  `run_command`, `search_web`, `send_message`, `manage_task`, `schedule`; plus `invoke_subagent` on
  `orchestrator`, `qa`, `rea` and team/UI tools on `orchestrator`) and `commandExecutionPolicy: eager` on
  all 8 agents (auto-executes normal commands while `PreToolUse` enforces rules; if Antigravity's
  Terminal Sandbox is enabled by the IDE/CLI preset, `BypassSandbox: true` still triggers
  Antigravity's sandbox-bypass prompt with a 60 s timeout, so set the IDE to **Turbo** or disable
  Terminal Sandbox / add `unsandboxed(...)` rules on the trusted WSL).
  A subagent starts from its own agent file, so every prompt includes the repo, the scope, the reviewer's
  brief and the file paths. Follow-up work for a teammate goes to the same subagent conversation when the
  tool allows it, otherwise to a new subagent call that carries the previous report.
- Browser work (WSL Chrome + Playwright/CDP): Antigravity's terminal sandbox unmounts `/opt` (breaking
  `/usr/bin/google-chrome`), hides WSLg sockets and blocks `unshare`, and IDE `/browser` is
  local-workspace-only. On the trusted WSL (IDE **Turbo** / Terminal Sandbox off or `unsandboxed(...)`
  rules), `uv run --with playwright python` (`launch_persistent_context(...)` or
  `connect_over_cdp(...)`) and `run_command` with `IsDaemon: true` launch and drive
  `/usr/bin/google-chrome` (headless or visible via WSLg with `~/.cache/claude-chrome`) and track
  DOM, console and network events directly without `setsid nohup ... & sleep ... && curl ...`
  (which breaks command-prefix allow matching and triggers prompts), while `PreToolUse` guards `/mnt/`,
  `.substitute` (including `file://` URLs on browser/MCP tools), git and cluster rules.
- The tool's question prompt: `ask_question` for `platform-std-orchestrator` (or plain chat for yes/no
  questions); subagents report questions to the orchestrator or ask in chat and wait for the answer.
- Domain standards use `trigger: glob` (`go`, `python`, `terraform` with comma-separated `globs`) or
  `trigger: model_decision` (`apps`, `containers`, `embedded`, `frontend`, `gitlab-ci`); subagents still
  read the matching `{{AGY_HOME}}/rules/platform-std-*.md` file by path before working in that area
  because auto-loading inside `invoke_subagent` is not guaranteed.
- The platform-std guard hook denies rule breaks and asks before Windows executables. The trusted-host
  rule (ask before changes off the trusted WSL) is left to Antigravity's own review settings.
  Hook failures are not documented, so the hook blocks on its own errors. Never work around a deny:
  tell the user what was blocked and why.
- There is no delete prompt, context checkpoint hook or esp-board skill. Deletions outside the
  project directory or temporary folders (`/tmp`, `$TMPDIR`, session scratchpad) are denied by the
  guard (give the user the delete command to run manually); ask before in-project deletes, offer a
  context save when a change is done, and hand ESP32 board commands (`pio run -t
  upload|uploadfs|erase|monitor`, `esptool`, `usbipd` — hard-denied by the Antigravity guard) to the user
  in one fenced `bash` block (local builds and native tests like `pio run`, `pio test -e native` and
  `pio check` run directly).
- Local agent memory: none. The saved project context (`context/<repo>.md`) is added at session start.
- `CLAUDE.md` is named in these standards only as a file repos must not have.
