# Platform standards (platform-std)

These apply in every repo where the platform-std plugin is enabled. A repo's own
CLAUDE.md may add to them; it overrides only where it says so explicitly.

## Git and merge requests (hard rules)
These apply to every AI-assisted change (anything Claude helps with), in every repository.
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

## Host boundary
- Inside the trusted WSL environment you may work freely.
- ONLY on the trusted WSL (`AGENTIC_TRUSTED_HOST=1`): you may download and install
  tools and packages (apt, curl installers, npm, uv, go install, ...) and use `sudo`
  without asking. Say what you installed. On any other machine, always ask first.
- `/mnt/` (Windows drives and WSL internals) is off-limits: never read, write or run
  anything there. Keep all work in the WSL filesystem.
- Windows executables (`*.exe`, PowerShell, cmd) need the user's approval first.
  Outside the trusted WSL, ask before every change.

## Browser work (trusted WSL)
- Use the WSL-installed Google Chrome (`/usr/bin/google-chrome`), never the Windows
  host's browser. It shows on the user's desktop through WSLg.
- Always run it visibly so the user can watch; never headless unless the user asks.
- Prefer Claude in Chrome. If it can't connect (the docs list WSL as unsupported), drive
  the same Chrome visibly with Playwright, keeping logins in a dedicated profile:
  `uv run --with playwright python` + `launch_persistent_context("~/.cache/claude-chrome",
  executable_path="/usr/bin/google-chrome", headless=False)`.
- Login pages, MFA or CAPTCHAs: stop, tell the user which site needs a login, and wait
  until they say they've logged in in that window; then continue in the same session.
  Never type, store or ask for passwords or tokens.

## Docker
- Docker (Docker Desktop via WSL) is allowed: build and run images locally to test them.
- Supporting services (databases, caches, queues) run only in isolation: the repo's
  docker-compose stack or a throwaway container, never shared or pre-existing ones.
  Details: {{PLUGIN_ROOT}}/standards/containers.md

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
- Project-specific knowledge lives only in that repo (its CLAUDE.md) and in its own
  context file `context/<repo-name>.md`. Never write it into another project's file or
  into these shared standards.
- Ask the user before saving project notes (findings, decisions, context checkpoints).
- Don't carry one project's specifics (names, endpoints, schemas, decisions) into
  another project unless the user says to.

## Domain standards (read the matching file before working in that area)
- New applications (containerized, HTTP behind Traefik, self-hosting README, CI): {{PLUGIN_ROOT}}/standards/apps.md
- Go services/APIs: {{PLUGIN_ROOT}}/standards/go.md
- Python scripts: {{PLUGIN_ROOT}}/standards/python.md
- Frontend (web and ESP): {{PLUGIN_ROOT}}/standards/frontend.md
- Containers, Compose, Kubernetes: {{PLUGIN_ROOT}}/standards/containers.md
- GitLab CI, GitHub mirrors, infra repos with sensitive data: {{PLUGIN_ROOT}}/standards/gitlab-ci.md
- OpenTofu/Terraform: {{PLUGIN_ROOT}}/standards/terraform.md
- ESP32/Arduino (PlatformIO), incl. connecting boards to WSL: {{PLUGIN_ROOT}}/standards/embedded.md

## Agents and how they work together
- `platform-std:backend`, `platform-std:frontend`, `platform-std:infra` implement
  changes in their area.
- `platform-std:rea` reverse-engineers existing apps (usually web apps) and asks the
  reviewer whether and how each piece can be built in the target stack.
- `platform-std:reviewer` briefs the others on standards before larger work, reviews
  every change, and finalises the MR (`ai/` branch, `AI-ed: ` commits and title, push,
  MR description).
- Teams by default (the user's standing request, in every repo): for any task that
  changes code, infra or CI, start an agent team with the platform-std:team skill
  without being asked. Questions, reading and one-line fixes stay in the main session.
- Teammates are spawned only when their area is needed; one that has finished stays
  idle on standby and is messaged for later work in its area, never re-spawned.
- Flow: reviewer brief → implementer(s) → reviewer → MR.
  Reverse-engineering: rea ⇄ reviewer (feasibility) → plan → implementers → reviewer → MR.
