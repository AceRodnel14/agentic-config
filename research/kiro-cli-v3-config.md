# Kiro CLI v3 config (agents, hooks, steering, skills, permissions)
_Updated: 2026-11-22 (multi-tool addendum at the end) · Status: adopted · Repos: agentic-config 1.0.0 (adapters/kiro, adapters/antigravity)_

**Adopted choices:** copy into ~/.kiro (never symlink, IDE ignores symlinks); no user-scope permissions.yaml; agent-scope permissions used only to restrict the lead's subagents; ask maps to deny; shell check keyed on tool_input.command, not tool_name.

## Question
How to generate a global `~/.kiro/` config (agents, hooks, steering, skills, permissions) for Kiro CLI v3 (3.0.0+) from a Claude Code plugin, IDE-compatible where possible, with a PreToolUse guard that blocks commands. Docs only; Kiro not installed, nothing spiked.

## Recommendation
- Agents: `~/.kiro/agents/<name>.md` (YAML front matter + body = system prompt). Default agent via `kiro-cli settings --global chat.defaultAgent <name>` (a setting, not in the profile).
- Guard: standalone `~/.kiro/hooks/<id>.json` (`version: v1`, PascalCase `PreToolUse`), command exits **2** with the reason on **stderr** to block. Do not rely on JSON `permissionDecision` (not documented for Kiro). No "ask" from PreToolUse; use deny, or `permissions.yaml` `effect: ask` for ask semantics.
- Second layer: `~/.kiro/settings/permissions.yaml` with `deny` shell globs (deny always wins; compound commands are split and each part checked).
- Do not symlink into `~/.kiro`: copy/generate files (known IDE bugs, below).
- Skills and steering: copy to `~/.kiro/skills/<name>/SKILL.md` and `~/.kiro/steering/*.md`; list both in each custom agent's `resources` for safety.

## Alternatives considered
- JSON agent profiles: also valid, better for generated configs, but the Markdown form maps 1:1 from Claude agents/*.md.
- Agent-inline `hooks`: CLI only at agent scope; standalone hooks work in CLI and IDE (shared schema) and apply to every agent, which suits a guard.
- JSON stdout deny (Claude style): undocumented in Kiro; rejected.

## Evidence (all kiro.dev, fetched 2026-11-18; quotes via fetch summariser, mostly paraphrase)
| Topic | Finding | Status |
|---|---|---|
| Agent file | `~/.kiro/agents/*.md` or `.kiro/agents/`; "front matter holds the config and the body is the system prompt"; local wins over global with warning. https://kiro.dev/docs/custom-agents/configuration-reference/ , /docs/custom-agents/creating/ | confirmed |
| Front matter fields | name (optional, from filename), description, prompt (inline or file://), mcpServers, tools, permissions, excludedTools, resources, hooks, includeMcpJson, includePowers, model, welcomeMessage. Legacy 2.x (toolAliases, allowedTools, toolsSettings, keyboardShortcut) ignored by V3. | confirmed |
| tools selectors | `read write shell web subagent` tags, `knowledge`, `@server`, `@server/tool`, `@mcp`, `@builtin`, `*`; `excludedTools` subtracts | confirmed |
| resources | `file://` (rel. to config or abs; limits 32 files / 100k chars total / 50k per file, from 3.1.0), `skill://` (name+description only at start), `knowledgeBase`. Sub-agent with own file:// resources uses them, else inherits parent. | confirmed |
| Custom agents and steering/skills | Config ref: custom agents inherit default steering, skills and AGENTS.md unless `chat.disableInheritingDefaultResources` true. Skills page and steering search summary say custom agents do not load them by default, add to resources. Contradiction. https://kiro.dev/docs/skills/ | conflicting; list explicitly in resources |
| Model IDs | Dotted form, e.g. `claude-sonnet-4.6`, `claude-opus-4.7`, `claude-opus-5.5`, `claude-sonnet-5.5` (latter two from a third-party article quoting `kiro-cli chat --list-models`, 2.34.0). Official page gives only display names. Verify with `/model` or `kiro-cli chat --list-models`; no fallback if unavailable. https://kiro.dev/docs/models/available-models/ | 5.5 IDs unconfirmed officially; Opus 5 / Sonnet 5 IDs not found |
| Default agent | `kiro-cli settings --global chat.defaultAgent <name>`; workspace override `--workspace`. Not in the profile. https://kiro.dev/docs/reference/settings/ . Built-ins: `kiro_default`, `kiro_planner`. | confirmed |
| Subagents | Built-in tool `invoke_sub_agent` plus per-agent `subagent/<name>` tools. Restrict spawnable agents: list `subagent/<name>` in `tools` + `permissions` rule `capability: subagent, match: [names], effect: allow`; do NOT include `@builtin` or `*` (they include invoke_sub_agent, can start any agent). Sub-agent calls checked against parent policy and own; deny from either wins. Sub-agent's own tools set in its own profile. Unknown name fails. https://kiro.dev/docs/custom-agents/subagents/ | confirmed (page itself says general section conflicts) |
| Hook file | `.kiro/hooks/<id>.json` or `~/.kiro/hooks/`: `{"version":"v1","hooks":[{"name","trigger","matcher","action":{"type":"command","command":"..."},"timeout","enabled","confirm","description"}]}`; global + workspace run together; timeout default 60 s, 0 disables. https://kiro.dev/docs/hooks/ | confirmed |
| Triggers | SessionStart (alias AgentSpawn/agentSpawn), UserPromptSubmit, PreToolUse, PermissionRequest (3.4.0+), PostToolUse, Stop, SessionEnd (V3), PreCompact/PostCompact (3.1.0+), PostFileSave/FileCreate/FileDelete, Pre/PostTaskExecution, Manual. https://kiro.dev/docs/hooks/types/ , /docs/cli/v3/hooks-migration/ | confirmed |
| Matcher | PreToolUse/PostToolUse: tool ID, category tag, `@mcp`, `@<server>`, wildcard, or regex on tool ID; file events: regex on path; default always. | confirmed |
| stdin | PreToolUse: `{"hook_event_name":"PreToolUse","cwd","session_id","tool_name","tool_input":{...}}`; example tool_name `mcp_postgres_query` (internal `mcp_<server>_<tool>`). SessionStart: `{hook_event_name,cwd,session_id}` (doc example uses `agentSpawn`). V3 sends no `tool_tags`. | confirmed shape; built-in tool_name values NOT documented |
| Tool IDs | Tools page: `read_file, list_directory, file_search, grep_search, code, introspect, fs_write, fs_append, str_replace, delete_file, execute_bash, execute_pwsh, remote_web_search (shown web_search), web_fetch, invoke_sub_agent, subagent/<agent>`. Built-in-tools reference page instead lists `read, write, shell, glob, grep, web_search, web_fetch, subagent`. https://kiro.dev/docs/tools/ , /docs/reference/built-in-tools/ | CONFLICT: actual hook `tool_name` unconfirmed; match on `tool_input` and tag matchers, log first real payload |
| Blocking | Exit 0 ok; **exit 2: PreToolUse only, block, STDERR returned to LLM**; other: "Hook failed; STDERR shown as warning". https://kiro.dev/docs/reference/exit-codes/ , /docs/cli/2x-reference/ . Hook Actions page says any non-zero exit blocks PreToolUse and UserPromptSubmit (stderr to agent). Another source says hook cannot stop a call already approved elsewhere. | exit 2 confirmed; "other non-zero" conflicting; use 2 always |
| Ask | No PreToolUse ask/JSON decision documented. PermissionRequest (3.4.0+) hook can output `{"hookSpecificOutput":{"decision":{"behavior":"allow"\|"deny","message":"..."}}}`; exit 2 = deny; cannot override policy deny. Permission `effect: ask` exists. `permissionDecision` is Claude-only. | confirmed no PreToolUse ask |
| SessionStart context | Exit 0: "STDOUT is added to agent's context"; other: stderr warning to user. | confirmed (doc example under agentSpawn name) |
| UserPromptSubmit | CLI hooks cannot block prompts (V3 migration page). | confirmed |
| Steering | `~/.kiro/steering/` (global), `.kiro/steering/` (workspace wins). Front matter first in file: `inclusion: always (default) \| fileMatch \| manual \| auto`; `fileMatchPattern` string or array; auto needs `name`+`description`. Refs `#[[file:path]]` (all), line ranges and `#[[folder:..]]` (IDE + CLI V3). AGENTS.md always included. Global steering supported in IDE and CLI. https://kiro.dev/docs/steering/ | confirmed |
| IDE reads ~/.kiro | Config page lists `~/.kiro/{agents,steering,skills,hooks,powers,settings/mcp.json,settings/permissions.yaml}` as global scope "available in both IDE and CLI"; agent-scope hooks CLI only. IDE 1.0 hook format = same standalone `.json` v1, replacing old `.kiro.hook`; legacy userTriggered stays runnable. https://kiro.dev/docs/configuration/ , /docs/ide/whats-new-v1/hooks/ | mostly confirmed; whether IDE ignores agent files with `hooks` field: search snippet only, unconfirmed |
| Skills | `<dir>/SKILL.md`, required front matter `name` (= folder, lowercase/digits/hyphen, max 64) and `description` (max 1024); optional license, compatibility, metadata; subdirs scripts/ references/ assets/. `~/.kiro/skills` global (IDE+CLI), workspace wins. `$ARGUMENTS`/`${N}` CLI only. Custom agents: add `skill://~/.kiro/skills/*/SKILL.md` to resources. https://kiro.dev/docs/skills/ | confirmed |
| permissions.yaml | User: `~/.kiro/settings/permissions.yaml`; workspace: `~/.kiro/workspace-roots/<hash>/permissions.yaml` (outside repo); agent: `permissions` in profile. `rules:` list of `{capability, match[], exclude[], effect: deny\|ask\|allow\|evaluate}`; capabilities fs_read fs_write shell web_fetch web_search mcp subagent skill power context diagnostics sandbox_network + all/builtin/filesystem. Precedence deny > ask > allow, any scope. Shell: glob `*` only (no `**`, `?`, regex); compound commands (`; && \|\| \|`) split and each checked; unparseable commands blocked (CLI V3). Example: shell deny `rm -rf *`, `sudo *`. https://kiro.dev/docs/permissions/ | confirmed |
| Symlinks | Docs silent. IDE bug: symlinked skill dirs in `~/.kiro/skills` silently ignored (https://github.com/kirodotdev/Kiro/issues/6401, open, maintainer-confirmed; reports of IDE 0.12.x failing, one CLI 2.12.3 report of working); symlinked steering ignored (https://github.com/kirodotdev/Kiro/issues/8121, dup, reopened July 2026; Nix home-manager steering also reported ignored). | CLI behaviour unconfirmed; IDE fails -> copy files |

## Risks and open questions
- Not run on a real Kiro: built-in `tool_name` values, whether non-2 non-zero blocks, and exact V3 SessionStart stdin are unverified. First step after install: a logging hook that dumps stdin for shell/write/read/subagent calls.
- Docs inconsistent on tool IDs (see table) and on non-2 exit codes; the guard should treat exit 2 as the contract and fail closed on its own errors by exiting 2.
- Guard cannot "ask". Hook cannot stop calls already allowed by policy? (one third-party source, unconfirmed); keep `permissions.yaml` deny as an independent layer.
- IDE ignoring profile `hooks` field and `.md` agent support in IDE not confirmed; agent profiles may be CLI-only in practice.
- Model IDs change often; pin none in generated files unless verified with `--list-models`.

## Addendum 2026-11-22: multi-tool restructure (team, context injection, guard, skills)
**Reviewer decision (adopted with deviations from the recommendation below; these win where they differ):**
1. context-checkpoint stays Claude-only in 1.0.0: no Kiro steering nudge.
2. Deny rules go in agent-scope `permissions` in the generated agent files, not a user-scope permissions.yaml (keeps the earlier adopted choice).
3. Antigravity deviations are recorded in antigravity-config.md.
4. Not adopted: the fallback of putting per-repo context in the repo's AGENTS.md (or repo `.kiro/steering/`). core.md rules out tool instruction files in repos (CLAUDE.md, GEMINI.md, AGENTS.md, .kiro/steering/, .agents/); per-repo context comes only from the SessionStart hook.

Docs only (kiro.dev, fetched 2026-11-22); nothing installed or run. Anything needing a real install is marked "unconfirmed - user check".

| # | Topic | Finding | Status |
|---|---|---|---|
| 1 | Team mapping | Lead = custom agent with `tools: [subagent/<name>, ...]` + `permissions` rule `capability: subagent` (main table). Subagents "return findings to the main agent", run in parallel with isolated context; no numeric parallel limit; no subagent-to-subagent messaging documented. A custom agent that spawns needs `subagent` in tools. https://kiro.dev/docs/custom-agents/subagents/ | confirmed; peer messaging = not documented, treat as unsupported |
| 1 | Model tiers | `model` front-matter field per agent exists in the config reference; subagents page silent on it. Model list (https://kiro.dev/docs/models/available-models/) has Claude (Fable 5.1, Opus 5.5/5/4.x, Sonnet 5.5/5/4.x, Haiku 5.5/4.5) and non-Claude (GPT-5.6, Grok, Kimi, MiniMax, GLM, DeepSeek, Qwen) plus **Auto** (router, marked recommended). Page names no default; Auto is the recommended one, so the default model may NOT be Claude. | per-agent field confirmed; subagent honouring it, and the default model: unconfirmed - user check |
| 2 | Session-start injection | SessionStart hook in `~/.kiro/hooks/*.json`: exit 0, stdout added to agent context (doc example uses legacy name `agentSpawn`; hooks/types page does not confirm stdout injection for `SessionStart` by name). Stdin has `cwd`, `session_id`, so the hook can resolve the repo root and print `context/<repo>.md`. https://kiro.dev/docs/hooks/types/ | unconfirmed - user check |
| 2 | Static alternative | `~/.kiro/steering/*.md` with `inclusion: always` (IDE + CLI) for core.md; AGENTS.md in `~/.kiro/steering/` or repo root is always included, no modes. `fileMatch` gates on file path only and cannot select a per-repo file; `#[[file:]]` docs say nothing on absolute/`~` paths. https://kiro.dev/docs/steering/ | confirmed |
| 2 | Recommendation | core.md as global steering (static, robust); per-repo context via SessionStart stdout by cwd; if stdout injection fails, put the per-repo file into the repo's own AGENTS.md. | proposed |
| 3 | Guard port | PreToolUse, exit 2 + stderr (main table). Tool IDs: Tools page `execute_bash` (`execute_pwsh` on Windows CLI V3), `fs_write`, `fs_append`, `str_replace`, `delete_file`; built-in-tools page lists `shell`, `write`, `read`. Still conflicting; hook docs document matcher tags `read write shell web spec`, so match the `shell`/`write` tags and key on `tool_input.command`. https://kiro.dev/docs/tools/ , https://kiro.dev/docs/reference/built-in-tools/ | conflicting (tool_name); tags confirmed |
| 3 | Non-2 exit codes | Exit-codes page re-read: "Any other non-zero: Hook failed; STDERR shown as warning". Hooks page silent. Earlier "any non-zero blocks" claim stays conflicting. Always exit 2. | confirmed per exit-codes page |
| 3 | Enforceable? | Git/MR rules and path guard (a host-mount path rule): enforceable for the shell and write tools via PreToolUse exit 2, plus `permissions.yaml` shell deny globs as independent layer (compound commands split, unparseable blocked). Not enforceable: anything reaching the shell via a tool not matched, a hook that does not load (fail-open on non-2 errors), "ask" semantics. Unmatched `tool_name` makes the hook inert until real payload checked: unconfirmed - user check. | partly enforceable |
| 3 | New since 11-18 | IDE 1.4.236 (2026-11-18): Permission Request hook and Pre Tool Use hooks can change tool input; skill import from GitLab. CLI 3.5.0 (2026-11-17): VPC cloud sessions, MCP org sign-in. Enterprise sandbox controls 2026-11-17. https://kiro.dev/changelog/ . Nothing on tool_name, exit codes, symlinks. | confirmed |
| 3 | context-checkpoint prompt hook | UserPromptSubmit: CLI hooks cannot block (IDE can). Prompt text is env `USER_PROMPT` for shell actions; stdin fields and stdout injection undocumented. https://kiro.dev/docs/hooks/types/ | injection unconfirmed - user check; fallback: steering text telling the agent to offer the checkpoint at the threshold |
| 4 | Skills | `~/.kiro/skills/<n>/SKILL.md`: IDE and CLI both load; workspace wins; custom agents do not load skills by default, add `skill://~/.kiro/skills/*/SKILL.md` to `resources`. Symlinks not mentioned (IDE bug in main table): copy. https://kiro.dev/docs/skills/ | confirmed |

Mapping, core item -> Kiro:
| Core item | Kiro target | Notes |
|---|---|---|
| standards/*.md | `~/.kiro/steering/<n>.md`, `inclusion: always` (domain ones could be `auto`) | copy, add front matter |
| role prompts (orchestrator + 7) | `~/.kiro/agents/<name>.md` | lead lists `subagent/<name>` |
| skills | `~/.kiro/skills/<n>/SKILL.md` + `skill://` in agent resources | copy |
| guard check(event) | `~/.kiro/hooks/guard.json` PreToolUse + adapter | exit 2 only; ask -> deny |
| per-repo context | SessionStart stdout by cwd, else repo AGENTS.md | injection unconfirmed |
| context-checkpoint nudge | steering text | CLI prompt hook cannot block or reliably inject |
| model tiers | `model:` in agent front matter | IDs unverified |
Cannot map: peer messaging between teammates (report-to-lead only); PreToolUse ask; symlinks; guaranteed prompt-time injection in CLI; Claude as default model (Auto is recommended).
