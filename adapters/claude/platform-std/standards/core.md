# Platform standards

Use the repository's applicable instructions and the task-specific files below.
An explicit project context rule can override a shared convention. The active
tool's permissions and approvals apply to every agent.

## Git, workspace and host

- Use `ai/` branches and `AI-ed: ` prefixes for commits and MR titles. The user
  merges. Never commit or push to `main` or `master`, or merge an MR. When prompted
  to push to GitLab and create or update an MR, follow {{PLUGIN_ROOT}}/standards/delivery.md.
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
  data in captures. Read {{PLUGIN_ROOT}}/standards/browser.md for browser work.
- Local Docker builds and tests are allowed. Use the project's Compose stack
  or temporary containers for dependencies, isolated from shared services.
  See {{PLUGIN_ROOT}}/standards/containers.md.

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
  adoption guidance in {{PLUGIN_ROOT}}/standards/gitlab-ci.md.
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

- New apps and self-hosting docs: {{PLUGIN_ROOT}}/standards/apps.md
- Go services: {{PLUGIN_ROOT}}/standards/go.md
- Python scripts: {{PLUGIN_ROOT}}/standards/python.md
- Frontend: {{PLUGIN_ROOT}}/standards/frontend.md
- Containers, Compose, Kubernetes: {{PLUGIN_ROOT}}/standards/containers.md
- GitLab CI, mirrors, and sensitive infra: {{PLUGIN_ROOT}}/standards/gitlab-ci.md
- OpenTofu/Terraform: {{PLUGIN_ROOT}}/standards/terraform.md
- ESP32 and Arduino: {{PLUGIN_ROOT}}/standards/embedded.md

## Claude Code specifics
- The tool's question prompt is AskUserQuestion. Use the Agent tool for a plain
  subagent handoff with agent type `platform-std:<name>`.
- The main agent is set by platform-std's `settings.json` (`{"agent": "orchestrator"}`).
- Local agent memory is Claude Code's auto-memory (`~/.claude/projects/<cwd-slug>/memory/`).
- Deletes: every Bash command that deletes files has a `description` saying why; change-scope shows it
  in the delete prompt. When a delete runs under change-scope's session trust (no prompt), say that the
  30-minute session trust allowed it. Inside the working directory change-scope asks; outside it, denied.
- The only commands allowed on the Windows host without asking are the chime mod's two fixed low-volume tones
  (question, finished); everything else on Windows still asks.
- The context checkpoint hook and the esp-board skill exist only in Claude Code.
