# workagents
_Last checkpoint: 2026-12-15_

## Session summary

Work-focused agent configuration for Claude Code, Kiro, and experimental Antigravity. Edit
shared instructions under core/ and tool-specific sources under adapters/. Rebuild generated
copies with python3 build.py and verify with python3 build.py --check and targeted tests.
The work agent setup is designed around working-tree edits and user-controlled delivery.

## Purpose
The user's work agent setup ("the agentic-config for work") for three tools: Claude Code
(marketplace `workagents`, plugin `work-std`), Kiro CLI v3 and Google Antigravity
(experimental). A lean lead + developer + devops team that only edits the working tree.

## Stack and layout
- Since 1.0.0 (MR !4): the agentic-config 1.0.0 approach, one tool-agnostic source in `core/`:
  - `core/standards/{core,aws,devops,frontend,go,python,terraform}.md`;
  - `core/roles/{lead,developer,devops}.md` (front matter name, description, model opus|sonnet);
  - `core/scripts/guard_rules.py` (`check_shell(command, cwd) -> (allow|ask|deny, reason)`, never
    raises, errors deny; git history/discard, PR/MR creation, wrappers `-c`/eval/ssh/`$( )`/heredocs)
    and `core/scripts/cloud.py` (aws, terraform/tofu, kubectl/helm rules).
  - Core text uses `{{STANDARDS}}/<name>.md` and neutral wording; tool specifics live in notes.
- `build.py` (stdlib, copied from agentic-config and extended with `json_values`, `{"raw": ...}`,
  bare `{{STANDARDS}}/`, `bare_ref`, `quote_front_matter`) + `adapters/<tool>/mapping.json` ->
  committed trees.
- `adapters/claude/`: `source/work-std/` (plugin.json, `settings.json` lead = main agent, hooks,
  scripts `session_start.py` + guard entry with the Claude-only EnterWorktree / Agent isolation /
  Artifact denies, `notes/core-claude.md` appended to core) -> GENERATED `work-std/`.
- `adapters/kiro/`: mapping, `scripts/kiro_guard.py` (ask -> deny, exit 2, `mcp_*aws*` deny),
  `extra/steering/work-std-kiro.md` (its own always-on steering file, not appended) ->
  `generated/` (mirrors `~/.kiro`: `agents/work-std-*`, `steering/work-std-*`,
  `hooks/work-std-guard.json`, `work-std/scripts/`).
- `adapters/antigravity/`: mapping, `scripts/antigravity_guard.py`, `extra/rules/work-std-antigravity.md`
  (appended to core) -> `generated/` (mirrors `~/.gemini/config`: `rules/work-std-*` core
  always_on, others manual; `agents/work-std-*` lead `mainAgent`, models pro/flash, no tools list;
  root `hooks.json` one PreToolUse group, matcher `"*"`; `work-std/scripts/`).
- `install.sh claude|kiro|antigravity`; `templates/user-settings.work.json`; `tests/`;
  `ruff.toml`, `CHANGELOG.md`, MIT `LICENSE`; `.gitlab-ci.yml` (gitlab-actions `lint_all` + `sync_to_github`).

## How to build, test, run
- After any change under `core/` or `adapters/`: `python3 build.py`, commit the generated trees;
  `python3 build.py --check` (also in `tests/test_build.py`).
- `uv run --with pytest pytest tests` (490 at 1.0.0; run twice). `tests/test_install.py` skips
  without bash (CI's `uv:python3.12-alpine` has none; 472 pass + 18 skip there).
- `uvx ruff check .`, `uvx ruff format --check .`, `shellcheck install.sh`, `claude plugin validate .`.
- Probe a guard by piping hook JSON into the generated script (Claude: `tool_input.command`;
  Kiro: same, exit 2 = block; Antigravity: `{"toolCall":{"name","args"},"workspacePaths":[...]}`).
- Install checks in temp homes only: `HOME=<tmp> KIRO_HOME=<tmp>/.kiro bash install.sh kiro`
  (`AGY_HOME` for antigravity; a fake `claude` on PATH for claude).

## Deploy target
GitLab (`gitlab.com`), mirrored to GitHub by `sync_to_github`. The work machine (Linux, macOS
or WSL with python3) clones the GitHub mirror: `install.sh claude` adds the marketplace from the
clone (directory source, read live: pull + restart), `install.sh kiro` then
`kiro-cli settings --global chat.defaultAgent work-std-lead`, `install.sh antigravity` then select
`work-std-lead` in `/agents`. Every mode refuses a stale build. platform-std must be disabled there.

## Conventions
- Developed from the home WSL under agentic-config's platform-std (NOT work-std): home rules apply
  (`ai/<version>` branches, `AI-ed: ` commits and MR titles, push-option MRs, user merges, green
  MR pipeline before calling it done).
- Version in `adapters/claude/source/work-std/.claude-plugin/plugin.json` (the generated copy
  follows); CHANGELOG section per version.
- Never enable work-std at home: its guard blocks commits.
- No secrets, account IDs, home paths or internal hostnames: the repo is public on GitHub.
  `.gitignore` is a plain list (no `.*` rule).
- Edit `core/` and `adapters/<tool>/{source,scripts,extra,mapping.json}`; never generated trees.
- README credit line: `_Developed with assistance from AI (<model> in <tool>)._`.

## Decisions and rationale
- Hard rule (user): unless told, never make big changes; ONLY MEET THE REQUIREMENTS.
- 1.0.0 (user): same approach as agentic-config 1.0.0 (neutral core + adapters), version 1.0.0.
  Generated names stay `work-std-*` so existing Kiro installs update in place.
- Cloud (user): agents don't run aws, terraform/tofu plan or live kubectl/helm reads unless
  explicitly asked. cloud.py asks for read-only aws, `plan -lock=false` and live cluster reads;
  writes, secret reads, endpoint overrides, apply/state changes and cluster changes are denied.
  Claude: permission prompt; Kiro: ask -> deny, agent hands the user the command; Antigravity:
  review prompt ("the review prompt is the OK"). Rules: research/aws-terraform-readonly-guard.md.
- Work rule: agents only edit the working tree; the user commits and opens PRs (Bitbucket).
- Antigravity guard also denies AWS MCP (`mcp_.*aws.*`, or `call_mcp_tool` with an aws
  ServerName/ToolName) and `invoke_subagent` with `Workspace: branch` (git worktree); fails closed,
  always exit 0 with decision JSON. Research: research/antigravity-config.md (+ 2026-11-22 addendum).
- No SessionStart for Kiro or Antigravity (core is always-on there); no context store, checkpoint,
  stale-plugin check, mods, skills or extra permission files.
- Team: lean lead + developer + devops; frontend is part of developer.
- Terraform standard: S3 backend with `use_lockfile = true`, pinned `hashicorp/aws ~> 6.0`,
  lock file for linux_amd64 + darwin_arm64, never apply.

## Current work

- GitLab main records 1.0.0 from merged MR !4, with the shared multi-tool layout.
- Local CI work adds downloadable lint reports under 1.0.0.

## Gotchas
- Known residual risks (README): `$g push`, script files, `printf ... | sh`, other languages,
  make/boto3, `~/.aws/config` endpoint_url, get-* calls returning env vars (IAM is the backstop);
  unquoted `echo git push` is a false deny. No bypass-permissions mode with work-std.
- Antigravity: the built-in research/browser subagents can't be removed (lead delegation is prompt
  convention); hook failure behaviour undocumented.
- `install.sh kiro` rewrites identical files on rerun (mtime only; since 0.1.1).
- Editing this repo from a home session: platform-std's guard matches "git ... commit" anywhere
  in Bash text (heredocs too), so write such content with Edit/Write.
- change-scope only allows deletes inside the session's working directory; teammates working in
  another folder hand deletes back to the orchestrator.
- Home sessions in auto mode: the classifier blocks `git push` the user didn't explicitly ask for.
