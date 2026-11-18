# workagents
_Last checkpoint: 2026-11-18_

## Purpose
Claude Code plugin marketplace (`workagents`) for the user's work machine: "the agentic-config
for work". Replaces agentic-config's work mode over time (removing work mode from agentic-config
is a later, separate task). Since 0.1.1 the same setup is also generated for Kiro CLI v3.

## Stack and layout
- `.claude-plugin/marketplace.json`: marketplace `workagents`, one plugin `work-std`.
- `plugins/work-std/` (the single source of truth; Kiro is generated from it):
  - `agents/lead.md` (main session, Opus), `developer.md` (Go mostly, Python, and web UIs in
    TypeScript/React; Sonnet), `devops.md` (scripts, CI, Dockerfiles, Terraform on AWS; Sonnet).
    Workers have no Agent tool.
  - `settings.json` `{"agent": "lead"}`.
  - `standards/core.md` (injected at SessionStart), `go.md`, `python.md`, `frontend.md`
    (repo stack first; new UIs React + TS ~6.0 + Vite, npm ci, typed API client, no CDNs),
    `terraform.md` (Terraform + OpenTofu), `aws.md` (read-only, IAM as control), `devops.md`
    (shell, Dockerfile, Bitbucket Pipelines with OIDC, secrets).
  - `hooks/hooks.json`: SessionStart -> `scripts/session_start.py`; PreToolUse
    (`Bash|Agent|EnterWorktree|Artifact|ArtifactData|ArtifactComments`) -> `scripts/guard.py`,
    which imports `scripts/cloud.py`. `guard.check(event) -> (decision, reason)` is shared by
    `main()` and the Kiro adapter.
- `kiro/` (Kiro CLI v3 build target):
  - `build.py` (stdlib only) + `mapping.json` (models opus/sonnet -> `claude-opus-5.5` /
    `claude-sonnet-5.5`, tools, per-standard steering inclusion, per-agent tools/resources/
    description/body_rewrites, hooks) -> `generated/` (committed, never hand-edited):
    `agents/work-std-{lead,developer,devops}.md`, `steering/work-std-*.md`,
    `hooks/work-std-guard.json` (matchers `shell` and `@mcp`, `python3 -B
    "{{KIRO_HOME}}/work-std/scripts/kiro_guard.py"`), `work-std/scripts/` (byte copies).
  - `kiro_guard.py`: checks any tool call with a string `tool_input.command` as Bash via
    `guard.check()`; blocks `mcp_*aws*`, shell tool IDs without a command, bad input; deny and
    ask both exit 2 with `work-std:` on stderr.
  - `extra/steering/work-std-kiro.md`: always-on Claude -> Kiro name translation.
- `install.sh claude|kiro`: idempotent, rerun = update. claude: marketplace add/install or
  update. kiro: copies (not symlinks) into `${KIRO_HOME:-~/.kiro}`, scripts first, fills
  `{{KIRO_HOME}}` JSON-escaped, prunes stale `work-std-*`, never touches settings/permissions/mcp.
- `templates/user-settings.work.json`: allow rules for read-only commands, deny Read of
  `~/.aws`, `~/.ssh`, `~/.kube`, `.env`, `additionalDirectories` placeholder.
- `tests/` (guard, cloud, settings template, kiro build golden tree, kiro guard), `ruff.toml`,
  `CHANGELOG.md`, MIT `LICENSE`.
- `.gitlab-ci.yml`: gitlab-actions `lint_all` + plain `sync_to_github` (stages validate, sync, cleanup).

## How to build, test, run
- `claude plugin validate .`
- `uv run --with pytest pytest tests` (352 tests at 0.1.1; run twice to catch cache issues)
- `uvx ruff check .`, `uvx ruff format --check .`, `shellcheck install.sh`
- After any change under `plugins/work-std/` or `kiro/`: `python3 kiro/build.py` and commit
  `kiro/generated/` with it (`tests/test_kiro_build.py` fails when stale; the build fails on
  anything unmapped, naming it).
- Probe the guard: pipe `{"tool_name":"Bash","tool_input":{"command":"..."},"cwd":"..."}` into
  `python3 plugins/work-std/scripts/guard.py` (deny prints JSON, allow prints nothing).

## Deploy target
GitLab (`gitlab.com`), mirrored to GitHub by `sync_to_github` after merge. Work machine
(WSL/Linux/macOS, python3 present) clones the GitHub mirror and runs `install.sh claude` and/or
`install.sh kiro` (then `kiro-cli settings --global chat.defaultAgent work-std-lead`).
platform-std must be disabled there (both set the main agent).

## Conventions
- Developed from the home WSL under agentic-config's platform-std (NOT work-std): home rules
  apply here (`ai/<version>` branches, `AI-ed: ` commits and MR titles, push-option MRs, user merges).
- Version lives in `plugins/work-std/.claude-plugin/plugin.json`; CHANGELOG section per version.
  Bump it for every release: installed Claude copies only update when it changes.
- Never enable work-std at home: its guard blocks commits.
- No secrets, account IDs, home paths or internal hostnames: the repo is public on GitHub.
  `.gitignore` is a plain list (no `.*` rule, it would hide `.claude-plugin/`).

## Decisions and rationale
- Hard rule (user): unless told, never make big changes; ONLY MEET THE REQUIREMENTS.
- Cloud (user): agents don't run aws, terraform/tofu plan or live kubectl/helm reads unless
  explicitly asked; they hand the user the command. cloud.py returns "ask" for read-only aws,
  `plan -lock=false` and live cluster reads; writes, secret reads, endpoint overrides,
  apply/state changes and cluster changes are denied. Rules: research/aws-terraform-readonly-guard.md.
- Work rule: agents only edit the working tree; the user commits and opens PRs (Bitbucket).
  guard.py works on shell tokens (quoted text is data), recurses into `-c`, eval, ssh,
  `$( )`, heredocs fed to a shell; fails closed.
- Team: lean lead + developer + devops only; frontend is part of developer (user, 0.1.1), no
  separate frontend agent.
- Kiro (user, 0.1.1; research/kiro-cli-v3-config.md, adopted): Claude config is the source,
  Kiro is generated + drift test (no one-off CI job); everything Kiro under `kiro/`; JSON map,
  no YAML dep; global install into `~/.kiro` by copy (Kiro IDE ignores symlinked steering);
  ask -> deny (Kiro PreToolUse can't ask); shell check keyed on `tool_input.command`, not tool
  IDs (undocumented); no `permissions.yaml`; lead limited to the two work-std subagents, no
  `@builtin`/`*`/`@mcp`; SessionStart dropped (core steering `inclusion: always`).
- Not adopted from agentic-config (user): mods, context store/checkpoint, apps/templates,
  gitlab-ci/embedded standards, WSL /mnt guard, release skill.
- Terraform standard: S3 backend with `use_lockfile = true`, pinned `hashicorp/aws ~> 6.0`,
  lock file for linux_amd64 + darwin_arm64, never apply.

## Current work
- 0.1.0 merged (MR !1). 0.1.1 in MR !2 (`ai/0.1.1`): frontend standard for developer, Kiro CLI
  v3 build target, `install.sh`; user merges.
- First real Kiro install (not testable at home): confirm a commit attempt is blocked
  (exit 2 blocks), `kiro-cli chat --list-models` has the 5.5 IDs (else fix mapping.json,
  rebuild), MCP tools arrive as `mcp_<server>_<tool>`, and whether the IDE uses `.md` agent
  profiles and global hooks.
- Local `ai/0.1.0` branch is stale (replaced by `ai/0.1.1`); user may delete it.
- Later: remove work mode from agentic-config.

## Gotchas
- Known residual risks (README): `$g push`, script files, `printf ... | sh`, other languages,
  make/boto3, `~/.aws/config` endpoint_url, get-* calls returning env vars (IAM is the
  backstop); unquoted `echo git push` is a false deny. No bypass-permissions mode with work-std.
- Kiro: unknown shell tool IDs that send no `command` pass; `@mcp/aws/...`-style names would
  pass the AWS MCP block if Kiro ever used them.
- Editing this repo from a home session: platform-std's guard matches "git ... commit" anywhere
  in Bash text (heredocs too), so write such content with Edit/Write or files.
- Home sessions in Claude Code auto mode: the auto-mode classifier blocks `git push` that the
  user didn't explicitly ask for in the conversation (seen for subagent pushes); settings
  `defaultMode` is acceptEdits, so start sessions in that mode or say "push" explicitly.
