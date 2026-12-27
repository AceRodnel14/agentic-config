---
trigger: always_on
---

# Platform standards

Use the repository's applicable instructions and the task-specific files below.
An explicit project context rule can override a shared convention. The active
tool's permissions and approvals apply to every agent.

## Git, workspace and host

- Use `ai/` branches and `AI-ed: ` prefixes for commits and MR titles. The user
  merges. Never commit or push to `main` or `master`, or merge an MR. When prompted
  to push to GitLab and create or update an MR, follow {{AGY_HOME}}/rules/platform-std-delivery.md.
  For CI/CD-only changes, keep the current version and add a non-technical entry
  under that version in `CHANGELOG.md`. Other versioned changes use a patch by
  default, a minor bump for new features, or a major bump at the user's explicit
  request. Context-only MRs skip versioning and changelog updates. Read the
  delivery standard before authorized delivery or changes to README credits.
- Keep secrets and private data out of commits, context, notes, and reports.
  Use placeholders for credentials, usernames, IPs, account IDs, and the user's
  domains and hostnames. Leave `.substitute` to the user.
- Delete only in-scope files you worked on in the project or created in a temp
  directory. Project roots, temp roots, and temp-root globs are off-limits.
  State which files you intend to delete and why. Include the reason in the tool
  description when supported, then report deletions.
  If deletion is outside the allowed paths, give the user the command.
- Keep work in the WSL filesystem. `/mnt/` is off-limits and Windows
  executables need user approval. On the trusted host (`AGENTIC_TRUSTED_HOST=1`),
  installation and `sudo` are allowed. Report installs. Outside the trusted
  host, ask before changes or installs.
- Use the WSL Chrome for browser work. Use a visible window when the user asks
  to watch, and pause for the user at login, MFA or CAPTCHA. Redact private
  data in captures. Read {{AGY_HOME}}/rules/platform-std-browser.md for browser work.
- Local Docker builds and tests are allowed. Use the project's Compose stack
  or temporary containers for dependencies, isolated from shared services.
  See {{AGY_HOME}}/rules/platform-std-containers.md.

## Scope and verification

- Stay inside the requested scope. Open a specific external dependency only
  when necessary and say why. Ask before expanding scope or adding optional
  services, dependencies, capabilities, configuration or probes.
- Reuse the repo's existing code, then the standard library or platform, then
  installed dependencies. Keep boundary validation, data-loss handling,
  security, accessibility and requested behavior.
- Run focused tests or lint. Build targets support `linux/amd64` and `linux/arm64`.
  Check base images and dependencies for both architectures and flag amd64-only
  dependencies. Keep tests and dev tooling out of artifacts. Follow the CI
  adoption guidance in {{AGY_HOME}}/rules/platform-std-gitlab-ci.md.
- Keep progress and handoff reports brief. Include check results and material
  unknowns. Give sequential user commands in one block and separate checkpoints
  that require input. Preserve exact commands, errors and numbers. Use plain
  prose for safety messages and saved material. Back absence claims with a check.

## Project context

- Store shared workflow in `AGENTS.md` and saved project facts in the corresponding
  `context/<repo-name>.md` in agentic-config. Read relevant sections of the full
  note when needed. The last-fetched `origin/main` copy takes precedence over
  local memory and the checkout when available.
- Ask before saving or migrating notes. For an approved save, edit only the
  named repos' notes through the checkpoint worktree. Keep the user's checkout
  in place. If the project's default branch confirms stale local agent memory,
  correct it and tell the user. Keep project facts within their own project.

## References

Read the applicable file before work in that area.

- New apps and self-hosting docs: {{AGY_HOME}}/rules/platform-std-apps.md
- Go services: {{AGY_HOME}}/rules/platform-std-go.md
- Python scripts: {{AGY_HOME}}/rules/platform-std-python.md
- Frontend: {{AGY_HOME}}/rules/platform-std-frontend.md
- Containers, Compose, Kubernetes: {{AGY_HOME}}/rules/platform-std-containers.md
- GitLab CI, mirrors, and sensitive infra: {{AGY_HOME}}/rules/platform-std-gitlab-ci.md
- OpenTofu/Terraform: {{AGY_HOME}}/rules/platform-std-terraform.md
- ESP32 and Arduino: {{AGY_HOME}}/rules/platform-std-embedded.md

## Antigravity specifics (experimental)
- The main agent is `platform-std-orchestrator` (select it in `/agents`). Teammates are the custom agents
  `platform-std-<name>`, started as subagents. Every agent sets `model: inherit` (Antigravity `agents/*.md`
  accepts only `inherit`, `pro`, `flash`, or `flash_lite`, not exact model IDs), so subagents follow the
  active session model (switch between Claude 5.5 and Gemini 4 Neon via the model picker or `/model` with
  no config changes). Every agent explicitly declares `tools` (`read_file`, `write_file`, `edit_file`,
  `run_command`, `search_web`, `send_message`, `manage_task`, `schedule`; plus `invoke_subagent` on
  `orchestrator` with its other coordination tools) and `commandExecutionPolicy: eager` on
  all 8 agents (auto-executes normal commands while `PreToolUse` enforces rules; if Antigravity's
  Terminal Sandbox is enabled by the IDE/CLI preset, `BypassSandbox: true` still triggers
  Antigravity's sandbox-bypass prompt with a 60 s timeout, so set the IDE to **Turbo** or disable
  Terminal Sandbox / add `unsandboxed(...)` rules on the trusted WSL).
  A subagent starts from its own agent file, so include the repo, scope, applicable standards
  and file paths. Follow-up work for a teammate goes to the same subagent conversation when the
  tool allows it, otherwise to a new subagent call that carries the previous report.
- Trusted WSL environment and Docker access: the user running Antigravity on the trusted WSL
  has direct Docker access (member of the `docker` group), Terminal Sandbox disabled
  (**Turbo** / `eager` auto-execution), and non-workspace file access allowed. Run
  `./manual_cicd_lint.sh`, local `docker` / `docker compose` builds and tests, git operations
  (`fetch`, `checkout`, `add`, `commit`, `worktree`), and cross-repo reads directly instead of
  asking the user to run them, while `PreToolUse` continues to enforce all guard rules.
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
  guard (give the user the delete command to run manually); ask before in-project deletes
  and hand ESP32 board commands (`pio run -t
  upload|uploadfs|erase|monitor`, `esptool`, `usbipd` — hard-denied by the Antigravity guard) to the user
  in one fenced `bash` block (local builds and native tests like `pio run`, `pio test -e native` and
  `pio check` run directly).
- Local agent memory: none. The saved project context summary is added at session start.
