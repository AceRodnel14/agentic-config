# workagents
_Last checkpoint: 2026-11-17_

## Purpose
Claude Code plugin marketplace (`workagents`) for the user's work machine: "the agentic-config
for work". Replaces agentic-config's work mode over time (removing work mode from agentic-config
is a later, separate task).

## Stack and layout
- `.claude-plugin/marketplace.json`: marketplace `workagents`, one plugin `work-std`.
- `plugins/work-std/`:
  - `agents/lead.md` (main session, Opus), `developer.md` (Go mostly, Python; Sonnet),
    `devops.md` (scripts, CI, Dockerfiles, Terraform on AWS; Sonnet). Workers have no Agent tool.
  - `settings.json` `{"agent": "lead"}`.
  - `standards/core.md` (injected at SessionStart), `go.md`, `python.md`, `terraform.md`
    (Terraform + OpenTofu), `aws.md` (read-only, IAM as control), `devops.md` (shell,
    Dockerfile, Bitbucket Pipelines with OIDC, secrets).
  - `hooks/hooks.json`: SessionStart -> `scripts/session_start.py`; PreToolUse
    (`Bash|Agent|EnterWorktree|Artifact|ArtifactData|ArtifactComments`) -> `scripts/guard.py`,
    which imports `scripts/cloud.py` (aws, terraform/tofu, kubectl/helm rules).
- `templates/user-settings.work.json`: allow rules for read-only commands, deny Read of
  `~/.aws`, `~/.ssh`, `~/.kube`, `.env`, `additionalDirectories` placeholder; merged by the
  user into the work machine's `~/.claude/settings.json` (plugin settings.json can't carry permissions).
- `tests/` (test_guard, test_cloud, test_settings_template), `ruff.toml`, `CHANGELOG.md`, MIT `LICENSE`.
- `.gitlab-ci.yml`: gitlab-actions `lint_all` + plain `sync_to_github` (stages validate, sync, cleanup).

## How to build, test, run
- `claude plugin validate .`
- `uv run --with pytest pytest tests` (313 tests at 0.1.0)
- `uvx ruff check .` and `uvx ruff format --check .`
- Probe the guard: pipe `{"tool_name":"Bash","tool_input":{"command":"..."},"cwd":"..."}` into
  `python3 plugins/work-std/scripts/guard.py` (deny prints JSON, allow prints nothing).

## Deploy target
GitLab (`gitlab.com`), mirrored to GitHub by `sync_to_github` after merge (the GitHub repo must
exist first). Work machine (WSL/Linux, python3 present) installs from the GitHub mirror:
`claude plugin marketplace add <clone>` then `claude plugin install work-std@workagents`, with
platform-std disabled there (both set the main agent; winner undefined).

## Conventions
- Developed from the home WSL under agentic-config's platform-std (NOT work-std): home rules
  apply here (`ai/<version>` branches, `AI-ed: ` commits and MR titles, push-option MRs, user merges).
- Version lives in `plugins/work-std/.claude-plugin/plugin.json`; CHANGELOG section per version.
- Never enable work-std at home: its guard blocks commits.
- No secrets, account IDs or internal hostnames: the repo is public on GitHub. `.gitignore` is a
  plain list (no `.*` rule, it would hide `.claude-plugin/`).

## Decisions and rationale
- Hard rule (user): unless told, never make big changes; ONLY MEET THE REQUIREMENTS. core.md
  also has work versions of platform-std's "Task scope" and "Keep it simple".
- Cloud (user): agents don't run aws, terraform/tofu plan or live kubectl/helm reads unless
  explicitly asked; by default they hand the user the command with a one-line explanation.
  Guard (cloud.py): read-only aws ops (describe-/list-/get-/... , s3 ls, sts
  get-caller-identity, configure list/get) , `plan -lock=false` and live cluster reads return
  "ask" (the user's Allow is the OK); any deny in the same command wins. Denied: aws writes,
  secret/credential reads, data moves, endpoint overrides; plan without -lock=false, plan -out,
  apply/destroy/import/refresh/state changes/force-unlock/test, -json/-raw/-show-sensitive,
  TF_CLI_ARGS*; cluster changes and secret reads (get secret -o/--template, get --raw,
  config view --raw/--flatten, helm get values/all/manifest). Offline commands (fmt,
  validate, init -backend=false, kustomize, helm template/lint) run. Tools are matched only
  in command position (first word, after wrappers, find -exec, `--` of runners like aws-vault).
  terragrunt deliberately not covered (user). Rules from rnd: research/aws-terraform-readonly-guard.md.
- Not adopted from agentic-config (user): mods (none at work), context store/checkpoint,
  apps/templates, gitlab-ci/frontend/embedded standards, WSL /mnt guard, release skill.
  Nothing adopted from aitmpl.com (claude-code-templates): generic duplicates, no AWS guard.
- Team: lean lead + developer + devops only (no reviewer/rnd/qa); the lead reviews the
  uncommitted diff and suggests a commit message and PR text in chat.
- Work rule: agents only edit the working tree; the user commits and opens PRs (Bitbucket).
  Enforced by guard.py, always on (no home/work detection). No MCP rule (no MCP use at work yet).
- guard.py works on shell tokens (shlex, punctuation_chars), not raw-text regex: quoted text is
  data; recurses into shell `-c`, eval, quoted ssh args, `$( )`/backticks, heredocs fed to a shell
  (cat/tee heredocs are data). Fails closed (exit 2).
- Denied: commit/push/pull/merge/rebase/reset/restore/notes/replace/filter-*/symbolic-ref etc.;
  stash except list/show; tag except listing; branch create/delete/rename/upstream; checkout with
  `--`, `.`, -f/-b/-p or an existing file path; switch -c/--discard-changes; clean except dry run;
  reflog expire/delete; fetch `a:b`; worktree except list; alias creation and use of existing
  aliases (`git config --get alias.<sub>` for unknown subcommands); help only when it's the whole
  args; gh pr / glab mr writes, `bb`, curl/wget/httpie/gh api writes to PR APIs (incl. GraphQL);
  EnterWorktree, worktree/remote agents, Artifact publish/delete, ArtifactData/Comments writes.
- Terraform standard: S3 backend with `use_lockfile = true`, partial backend config, pinned
  `hashicorp/aws ~> 6.0`, lock file for linux_amd64 + darwin_arm64, never apply. No arm64 build mandate at work.

## Current work
- 0.1.0 in MR !1 (`ai/0.1.0`): first version plus the cloud-rules round (hard rule, cloud.py,
  aws/devops standards, settings template); user merges. No regression test (user declined).
- After merge: create the GitHub mirror repo, then install on the work machine.
- Later: remove work mode from agentic-config.
- Possible README residual-risk addition: checkout-path and alias checks use the hook's cwd, so
  `cd sub && git checkout f` / `git -C other ci` are judged against the wrong folder.

## Gotchas
- Known residual risks (README): `$g push`, script files, `printf ... | sh`, other languages,
  make/boto3, `~/.aws/config` endpoint_url, env exported in an earlier Bash call, get-*
  calls returning env vars (IAM is the backstop); unquoted `echo git push` is a false deny.
  Don't use bypass-permissions mode with work-std (asks not guaranteed).
- The user runs Claude in VS Code at work: the cwd is the opened folder; extra folders via
  `/add-dir` or `additionalDirectories`. agentic-config prompted on every Bash call at work
  because platform-std asks off the trusted host; work-std doesn't.
- Editing this repo from a home session: platform-std's guard matches "git ... commit" anywhere
  in Bash text (heredocs too), so edit test files with Edit/Write, not shell heredocs.
