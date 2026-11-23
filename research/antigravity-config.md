# Google Antigravity config (rules, skills, agents, hooks, MCP, permissions)
_Updated: 2026-11-22 (addendum: MCP and subagent tool names in hooks) · Status: adopted · Repos: agentic-config 1.0.0 (adapters/kiro, adapters/antigravity)_

**Reviewer decision (adopted with three deviations from the recommendation below; these win where they differ):**
1. context-checkpoint stays Claude-only in 1.0.0: no PreInvocation hook, no Kiro steering nudge.
2. No CLI `permissions.deny` is written to `~/.gemini/antigravity-cli/settings.json` (install never edits user settings); the README lists it as an optional manual step.
3. Kiro deny rules go in agent-scope `permissions` in the generated agent files, not a user-scope permissions.yaml (see kiro-cli-v3-config.md).
4. Not adopted: any repo-level fallback (workspace `AGENTS.md`, `GEMINI.md`, `.agents/` rules, skills, agents, hooks, `mcp_config.json`, and the side-by-side table cells "or repo AGENTS.md"). core.md rules out tool instruction files in repos (CLAUDE.md, GEMINI.md, AGENTS.md, .kiro/steering/, .agents/); everything is generated at user level under `~/.gemini/config/`, and per-repo context comes only from the SessionStart hook. The workspace locations in the evidence table are documentation of the product, not output of the adapter.

## Question
How to generate a global (user-level) Antigravity config from the tool-agnostic core (standards, role prompts, SKILL.md skills, Python guard, per-repo context files), and what can be enforced vs only advised. Docs only (antigravity.google/docs, fetched 2026-11-22 via a page summariser, so wording is paraphrase); not installed, nothing run. App 2.34.0 (2026-11-20), CLI `agy` v1.2+.

## Recommendation
- Generate into **`~/.gemini/config/`**, the one global root the App, CLI and IDE all read: `rules/*.md`, `skills/<n>/SKILL.md`, `agents/<n>.md`, `hooks.json`, `mcp_config.json`. Copy files (symlinks undocumented).
- Always-on core: one `~/.gemini/config/rules/<n>.md` per standard with front matter `trigger: always_on` (24,000 bytes per file; 20,000-token aggregate budget for always-on rules, largest replaced by a pointer when exceeded). Use `trigger: model_decision` + description for domain standards to save budget. Do not also write `~/.gemini/GEMINI.md` (Gemini CLI reads it too; avoids double loading).
- Roles: `~/.gemini/config/agents/<role>.md` (front matter + body prompt); `mainAgent: true` for the orchestrator so it is selectable as primary in `/agents`; teammates `subagent: true`.
- Guard: `~/.gemini/config/hooks.json`, `PreToolUse`, matcher `run_command` (plus the file-write tools for path rules); adapter reads stdin, calls `check(event)`, prints `{"decision":"deny","reason":...}`. Second layer: CLI `permissions.deny` in `~/.gemini/antigravity-cli/settings.json`.
- Session start: `SessionStart` hook returning `injectSteps` with the per-repo `context/<repo>.md` chosen from `workspacePaths` on stdin.
- Context-checkpoint nudge: `PreInvocation` hook (has `lastUserInput`, can inject `ephemeralMessage`).
- Skills: copy SKILL.md folders to `~/.gemini/config/skills/`. Workflows are deprecated: generate none.

## Alternatives considered
- Plugin (`~/.gemini/config/plugins/<n>/` with `plugin.json`, skills/agents/rules/hooks.json/mcp_config.json): gives `agy plugin install <git-url|path>` and enable/disable, but hook commands run with the plugin root as cwd and the docs show no path variables; adds a layer. Possible later step; start with plain files.
- Gemini CLI extension reuse: not read by Antigravity unless `agy plugin import gemini`. `agy plugin import claude` is listed on the plugins page but its behaviour is undocumented: unconfirmed - user check.
- `~/.gemini/GEMINI.md`: read by Antigravity CLI, but shared with Gemini CLI.

## Evidence (all https://antigravity.google/docs/<page>, fetched 2026-11-22)
| Topic | Finding | Status |
|---|---|---|
| Rules locations | Global standalone `~/.gemini/AGENTS.md`, `~/.gemini/GEMINI.md`, `~/.gemini/config/AGENTS.md`, `~/.gemini/config/GEMINI.md` (no front matter, always on); modular `~/.gemini/config/rules/*.md` (front matter required). Workspace: `<dir>/AGENTS.md\|GEMINI.md`, `<dir>/.agents/{AGENTS.md,GEMINI.md}`, `<dir>/.agents/rules/*.md` (legacy `.agent/rules`), workspace folder up to repo root; subfolders below not loaded. Rules cumulative; AGENTS.md vs GEMINI.md precedence unspecified. /rules/ | confirmed |
| Rule front matter | `trigger`: `model_decision`, `always_on`, `glob`, `manual` (camelCase invalid; missing or bad trigger = file silently discarded); `description`; `globs`. Include `@[label](path)` inlines a file (relative to the rule, `~/` ok). `.agents/rules.json` for sharing. /rules/ | confirmed |
| Layout | `.agents/` (workspace) and `~/.gemini/config/` (global): rules, skills/<n>/SKILL.md, agents/<n>.md or agents/<n>/agent.md, plugins/, hooks.json, mcp_config.json. Legacy `.agent/`, `_agents/`. /customization-discovery/ | confirmed |
| Skills | SKILL.md with `description` (required), `name` optional (defaults to folder since 2.34.0); progressive disclosure; `/<skill>` slash command; CLI also reads `~/.gemini/skills/` and `~/.gemini/antigravity-cli/skills/` (App does not). Called an open standard (agentskills.io); full spec conformance not stated. /skills/ , /changelog/ | confirmed; conformance unconfirmed |
| Workflows | Deprecated ("replace with skills", "a new workflows system is on the way"); paths `.agents/workflows/`, `~/.gemini/config/global_workflows/`; 12,000 char limit; skill wins on name clash. A third-party Oct 2026 cutoff claim not found in official docs. /migration/workflows-to-skills | confirmed |
| Custom agents | `agents/<n>.md`; fields name, description, tools[], `mainAgent` (default true), `subagent` (default true), `model` (`inherit`/`flash`/`pro`), `commandExecutionPolicy` (`off`/`auto`/`eager`/`sandbox`, default sandbox), mcpServers, skills, plugins. Misspelled tool name may hang the subagent. Primary agent chosen in CLI `/agents`; `--agent` flag not documented. /subagents/ | confirmed; valid `tools` names undocumented |
| Multi-agent | Parent calls `invoke_subagent` (role + prompt; workspace `inherit` / `branch` worktree / `share`); clean context; parallel; agents message each other by conversation ID (`send_message`; idle agent wakes with its context) and can read each other's transcripts; depth limit 10; subagents inherit parent command prefixes/sandbox. Built-ins: research, browser, self. Tools `define_subagent`, `manage_subagents`. /subagents/ , /hooks/ | confirmed |
| Swarm / teamwork | `/swarm`: coordinator creates its own workers + verifier, shared message board (@name/@group/@all); docs do not let you define worker roles or prompts; preview, all plans. `/teamwork`: fixed roles, paid plans. Poor fit for a fixed 7-teammate team; use `invoke_subagent` with custom agent files. /swarm | confirmed |
| Hooks | Events SessionStart, PreToolUse, PostToolUse, PreInvocation, PostInvocation, Stop. Files `.agents/hooks.json`, `~/.gemini/config/hooks.json`, plugin hooks.json; App, CLI, IDE. Handler `{type:"command", command, timeout (s, default 30)}`; matcher on tool name for Pre/PostToolUse. stdin JSON camelCase: `conversationId, workspacePaths, transcriptPath, modelName, lastUserInput`; PreToolUse adds `toolCall{name,args}`, `stepIdx`. Tool names: `run_command, view_file, write_to_file, replace_file_content, multi_replace_file_content, list_dir, find_by_name, grep_search, search_web, read_url_content, invoke_subagent, send_message`. Hooks inside `~/.gemini/antigravity-cli/settings.json` are not loaded. /hooks/ | confirmed |
| PreToolUse output | stdout JSON, `decision` required: `allow`, `auto_approve`, `deny` ("hard blocks"), `ask`, `force_ask`, `deny_unless_prior_grant`; optional `reason`, `overwrite` (shallow arg merge), `permissionOverrides`. Docs give no exit-code semantics and no fail-open/closed rule for crash, bad JSON or timeout. /hooks/ | decision JSON confirmed; failure mode unconfirmed - user check |
| Injection | SessionStart and PreInvocation return `injectSteps[]` of `systemMessage{systemMessage}`, `userMessage`, `ephemeralMessage`, `errorMessage`; PreInvocation `terminationBehavior: "terminate"` stops before the model call. No UserPromptSubmit event; PreInvocation covers it. /hooks/ | confirmed |
| Permissions | `action(target)` rules, Deny > Ask > Allow: `command(prefix)`, `command(regex:...)`, `read_file`, `write_file`, `read_url`, `mcp`. `$(...)`, backticks, brace expansion disable prefix matching (then exact match or prompt). `a && b` runs under `command(git)` if each part fits. CLI: `permissions` in `~/.gemini/antigravity-cli/settings.json`, plus `toolPermission` (`strict`, `request-review`, `proceed-in-sandbox`, `always-proceed`), `agentMode`, `enableTerminalSandbox`. App: presets Request Review / Default / Auto / Turbo; allow/ask/deny edited in UI, no file path documented. IDE: allow/deny lists in UI, strict mode. Admin `admin_settings.json` can enforce ceilings (2.33.0). /permissions/ , /settings/ , /changelog/ | confirmed; App/IDE deny rules not file-generatable (unconfirmed) |
| Bypass history | 2.33.0 (2026-11-17) fixed "hooks or wildcard rules could bypass enforced command review" and BOM-prefixed hooks.json/agents/rules being ignored on Windows. Write generated files without BOM. /changelog/ | confirmed |
| MCP | `~/.gemini/config/mcp_config.json`, `.agents/mcp_config.json`: `{"mcpServers":{name:{command,args,env,cwd}` or `{serverUrl,headers}`, plus `disabled`, `enabledTools`, `disabledTools`, `timeoutSeconds`}`; remote = Streamable HTTP only; no env interpolation documented (no secrets in generated files). Gemini `settings.json` MCP not read. /mcp/ , /cli/gcli-migration/ | confirmed |
| Gemini CLI overlap | Antigravity CLI reads `~/.gemini/GEMINI.md`, workspace GEMINI.md/AGENTS.md, `~/.gemini/skills/`, shared MCP file; does NOT read workspace `.gemini/skills/` or `settings.json` MCP; extensions only via `agy plugin import gemini`; Gemini CLI hooks/policies/commands/agents: not stated. So the Gemini CLI extension does not cover Antigravity (except GEMINI.md and `~/.gemini/skills`), and vice versa. /cli/gcli-migration/ | confirmed partial |
| Models | App list: Gemini 4 (Neon, Carbon, Argon, Hydrogen), Gemini 3.x Flash, 3.1 Pro, Claude Sonnet 5.5 and Opus 5.5 (Thinking), Orchestrator; Sonnet/Opus 4.6 and GPT-OSS removed 2026-11-30. Agent `model` accepts only `inherit`/`flash`/`pro`. CLI `--model`, `/model`, `agy models`. No default named; likely a Gemini model, not Claude: unconfirmed - user check. /models/ | list confirmed; default unconfirmed |
| Symlinks | Docs silent. Copy. | unconfirmed |
| Plugins | `agy plugin install <name\|git url\|path>`, `import [gemini\|claude]`, list/enable/validate; manifest `plugin.json` or `.antigravity-plugin/plugin.json`; may ship rules, skills, agents, hooks.json, mcp_config.json; multi-tool repos may carry `.claude-plugin/plugin.json` alongside. /plugins/ , /build-plugins | confirmed |

## Enforcement answer (git/MR rules, host-mount path guard)
- Enforceable (blocking) when the hook loads: PreToolUse `deny` on `run_command` (pushes to main, merges, host-mount paths in the command text) and on the file-write tools for path rules; plus `permissions.deny` in CLI settings as an independent layer.
- Weaknesses: prefix rules skip commands containing `$(...)`; hook failure mode undocumented (assume fail-open, so the adapter catches every exception and prints a deny); App/IDE deny lists live in the UI, not generated files; 2.33.0 shows bypass bugs existed; another hook returning `allow`/`auto_approve` could loosen policy, so ship one guard hook only.
- Real barrier stays server-side (protected branch settings); rule text is the advisory third layer.

## Risks and open questions
- Unconfirmed - user check on a real install: hook crash/timeout behaviour; whether `deny` holds under `commandExecutionPolicy` eager/auto and Turbo; SessionStart firing in headless and for subagents; exact key holding the command string in `toolCall.args`; `--agent` flag; symlink handling; `agy plugin import claude`; default model.
- Fast-moving product (App 2.31 to 2.34 in two weeks); docs and behaviour drift.
- Orchestrator + 7 teammates maps natively (`invoke_subagent` + custom agents, peer `send_message`), but "lead only delegates" is prompt convention, not enforced.
- A non-Claude default model is likely (Gemini), so the README credit line should not assume Claude.
- Guard matcher: always set `matcher` explicitly (omitting it is undocumented). A guard that must block MCP tools (for example an AWS MCP server) has to match both the eager name `mcp_<server>_<tool>` and the lazy wrapper `call_mcp_tool` (inspect `ServerName`/`ToolName`/`Arguments`); which name hooks see for lazy tools is unconfirmed - user check. See the addendum below.
- A subagent spawned with `Workspace: branch` works in an isolated git worktree, so path/cwd checks in the guard must not assume the main workspace path; arg key casing in hook payloads unconfirmed - user check.

## Addendum 2026-11-22: MCP and subagent tool names in hooks
Re-fetched 2026-11-22 from https://antigravity.google/docs/hooks , /docs/mcp , /docs/subagents (summariser paraphrase, plus short quotes). Docs only, nothing run.

| # | Point | Finding | Status |
|---|---|---|---|
| 1 | Matcher | Hooks page: for PreToolUse/PostToolUse "you can use a regular expression in the `matcher` field"; `""` or `"*"` matches all tools; matcher ignored for SessionStart, PreInvocation, PostInvocation, Stop. Behaviour when `matcher` is omitted is not stated. | regex and `""`/`"*"` confirmed; omitted = unconfirmed - user check |
| 2 | MCP tool names | MCP page: tools are lazy by default; with `"eager": true` the tool is registered as `mcp_<serverName>_<toolName>` and called directly. Lazy tools are called "through the built-in `call_mcp_tool` tool (passing `ServerName`, `ToolName`, and `Arguments`)"; schemas stored at `<app-data-dir>/mcp/<serverName>/<toolName>.json`. If schema files cannot be written, all of that server's tools fall back to eager. The hooks page does not mention either name; which name a PreToolUse hook sees for a lazy call is not documented (most likely `call_mcp_tool` with the real target in `toolCall.args`). Permission rules use `mcp(server/tool)`, `mcp(server/*)`, `mcp(*)`. | eager name and `call_mcp_tool` args confirmed (MCP page); hook-visible name for lazy tools unconfirmed - user check |
| 3 | `invoke_subagent` args | Hooks page (Agent collaboration): "Arguments: `Subagents` (array of specs with `Prompt`, `Role`, `TypeName`, `Workspace` (optional))" (PascalCase). Subagents page: `Workspace` values `inherit`, `branch` ("isolated Git worktree", cleaned up when the subagent is killed), `share`; it defines no argument schema itself. Hooks page says hook I/O field names are camelCase, which may or may not cover tool-arg keys inside `toolCall.args`. | list/spec fields and values confirmed; casing inside hook payload unconfirmed - user check |

Mapping note: a generated guard hook for Antigravity should (a) set `matcher` explicitly, for example `run_command|write_to_file|replace_file_content|multi_replace_file_content|call_mcp_tool|mcp_.*`; (b) for MCP rules, match both `mcp_<server>_<tool>` and `call_mcp_tool` with `ServerName`/`ToolName` read case-insensitively from `toolCall.args`; (c) treat `Workspace: branch` worktrees as separate cwd roots. Log the first real payloads on an install to settle the unconfirmed rows.

## Side-by-side (Claude Code / Kiro CLI v3 / Antigravity); Kiro details in kiro-cli-v3-config.md
| Item | Claude Code | Kiro | Antigravity |
|---|---|---|---|
| Always-on instructions | CLAUDE.md, rules | `~/.kiro/steering/*.md` (`inclusion: always`), AGENTS.md | `~/.gemini/config/rules/*.md` (`trigger: always_on`), AGENTS.md/GEMINI.md |
| Per-repo context | project CLAUDE.md + SessionStart stdout | SessionStart stdout by cwd (unconfirmed) or repo AGENTS.md | SessionStart `injectSteps` by `workspacePaths`, or repo AGENTS.md |
| Roles/subagents | agents/*.md | `~/.kiro/agents/*.md`, `subagent/<n>` tools | `~/.gemini/config/agents/*.md`, `invoke_subagent` |
| Team messaging | SendMessage between teammates | report-to-lead only | `send_message` by conversation ID |
| Skills | SKILL.md | `~/.kiro/skills` (IDE + CLI; `skill://` for custom agents) | `~/.gemini/config/skills` |
| Pre-tool blocking | PreToolUse hook, ask supported | PreToolUse exit 2 (stderr), no ask; permissions.yaml deny | PreToolUse JSON `deny`/`ask`; failure mode unconfirmed; settings `permissions.deny` (CLI) |
| Session-start injection | SessionStart stdout | SessionStart stdout (unconfirmed) | SessionStart `injectSteps` |
| Prompt-submit hook | UserPromptSubmit (inject/block) | CLI cannot block; injection undocumented | none; PreInvocation inject/terminate |
| Global config dir | `~/.claude` | `~/.kiro` | `~/.gemini/config` (+ `~/.gemini/antigravity-cli/settings.json`) |
| Copy vs symlink | either | copy (IDE ignores symlinks) | copy (undocumented) |
| Git/MR rules + host-path guard | enforced by hook | enforced via hook + permissions deny (tool_name unconfirmed) | enforced via hook + CLI deny (fail mode unconfirmed); App/IDE deny in UI |
| Default model | Claude | Auto router, not necessarily Claude | likely Gemini; not stated |
