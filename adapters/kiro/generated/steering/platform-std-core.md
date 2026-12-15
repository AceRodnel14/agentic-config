---
inclusion: always
---

# Platform standards

Use the repository's applicable instructions and the task-specific files below.
An explicit project context rule can override a shared convention. The active
tool's permissions and approvals apply to every agent.

## Git, workspace and host

- Use `ai/` branches and `AI-ed: ` prefixes for commits and MR titles. The user
  merges. Never commit or push to `main` or `master`, or merge an MR. When prompted
  to push to GitLab and create or update an MR, follow {{KIRO_HOME}}/steering/platform-std-delivery.md.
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
  data in captures. Read {{KIRO_HOME}}/steering/platform-std-browser.md for browser work.
- Local Docker builds and tests are allowed. Use the project's Compose stack
  or temporary containers for dependencies, isolated from shared services.
  See {{KIRO_HOME}}/steering/platform-std-containers.md.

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
  adoption guidance in {{KIRO_HOME}}/steering/platform-std-gitlab-ci.md.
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

- New apps and self-hosting docs: {{KIRO_HOME}}/steering/platform-std-apps.md
- Go services: {{KIRO_HOME}}/steering/platform-std-go.md
- Python scripts: {{KIRO_HOME}}/steering/platform-std-python.md
- Frontend: {{KIRO_HOME}}/steering/platform-std-frontend.md
- Containers, Compose, Kubernetes: {{KIRO_HOME}}/steering/platform-std-containers.md
- GitLab CI, mirrors, and sensitive infra: {{KIRO_HOME}}/steering/platform-std-gitlab-ci.md
- OpenTofu/Terraform: {{KIRO_HOME}}/steering/platform-std-terraform.md
- ESP32 and Arduino: {{KIRO_HOME}}/steering/platform-std-embedded.md

## Kiro specifics
- The main agent is `platform-std-orchestrator` (`kiro-cli settings --global chat.defaultAgent
  platform-std-orchestrator`). Teammates are the custom agents `platform-std-<name>`, started with the
  `subagent/platform-std-<name>` tools. The orchestrator may start only those.
- Teammates report back to the orchestrator only; they can't message each other or be messaged later.
  Send a follow-up as a new subagent call that carries the previous report. Each subagent call starts
  from its own agent file, so include the repo, scope, applicable standards and file paths.
- The tool's question prompt: ask the user in chat and wait for the answer.
- The platform-std guard blocks rule breaks (exit 2, reason on stderr). Kiro hooks can't ask: anything
  the guard would ask about (Windows executables) is blocked, so ask the user in chat and let them run it.
  The trusted-host rule (ask before changes off the trusted WSL) is left to Kiro's own approval settings.
- There is no delete prompt, context checkpoint hook or esp-board skill. Ask before deletes
  and connect boards by hand.
- Local agent memory: none. The saved project context summary is printed at session start.
