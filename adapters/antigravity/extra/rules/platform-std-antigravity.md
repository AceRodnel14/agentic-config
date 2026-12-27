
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
