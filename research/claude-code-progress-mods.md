# Claude Code progress mods: Savvy Progress and crab-cam vs agent-watch
_Updated: 2026-10-31 · Status: adopted · Repos: agentic-config (plugins/agent-watch, plugins/burn-meter)_

## Question
Replace our agent-watch mod (band above the prompt + Agents pane) with something more fun and
informative? Candidates: Savvy Progress (`savvy-progress@claude-kit`, `/agents-info`) and crab-cam
(`crab-cam@agent-kit`). Wanted: plan usage, cost, per-subagent tokens/context, per-subagent model.
Source-read only: both repos cloned to a scratchpad, nothing installed or run, no live UI test.

## Decision
Adopted 2026-10-31: only the agent-watch Agents pane is upgraded (own coloured costume crab sprites per teammate, nothing copied from third parties; live model, context % and estimated cost); the band and burn-meter stay untouched.

## Recommendation
Keep agent-watch and merge ideas into it (the simple option). Neither candidate covers everything,
and the one that comes closest (Savvy Progress) is built around its own savvy-flow workflow.
- Savvy Progress is the better informational match: per subagent it shows model, effort, context fill,
  tokens, estimated cost and time. Its band, though, appears only when savvy-flow reports a plan or a
  `savvy-*` worker starts. For ordinary subagents you only get the pane (`/agents-info`, or auto-open
  with option `autoOpen: any`). No plan-usage figures: keep burn-meter.
- crab-cam is the fun one, informative only on activity. No cost, no context per subagent (only
  model + total tokens). It also draws the 5h/weekly limits and context itself (overlaps burn-meter),
  and it may swallow burn-meter's band segment (see Compatibility).
- Merge into agent-watch: show the model while running (not only when finished), a context-fill %,
  and optionally an estimated cost per subagent with a small price table (document it as an estimate).
  Optionally a few playful touches (per-agent colour, a crab glyph). No third-party code, no new
  supply-chain surface.
- If the user still wants to try one: Savvy Progress, vendored at a pinned commit, without savvy-flow,
  `autoOpen: any`, and replacing agent-watch only after a live check in the desktop app and terminal.
  crab-cam only as an extra if the band order is verified to keep burn-meter.

## What each shows
Savvy Progress 1.2.1 (savvy-progress/README.md, hooks/register.tsx):
- Progress bar: flow title, phase, accepted/planned tasks, crew-size button, dismiss button.
- Agents panel (`/agents-info` toggles, `/agents-info open` opens): running/finished/planned subagents
  with model (name + effort), task steps (`step` tool, else context fill in grey), context % and
  tokens, estimated cost, elapsed time; totals tile (cost, tokens, time). Desktop draws SVG rows;
  terminal gets a text fallback. Languages: en, ru, he (RTL).
- Plan usage (5h/week): no. Main-session cost: no (subagents only).
- Cost: `PRICES` table in hooks/register.tsx, USD per million tokens (input, output, cache read,
  cache write), regex-matched on the model id, list prices as of 2026-10-10. Cost per model request
  = sum(tokens x price)/1e6, summed per subagent. Cache writes priced at the 1-hour rate (2x input), so
  5-minute writers are overestimated. Haiku 5.5 switches to long-prompt prices above 100k prompt
  tokens. Unknown model ids fall back to Opus 5.5 prices. Hard-coded: goes stale when prices change.
  Context window assumed 1M (200k for Haiku 4 / Claude 3).
crab-cam 0.4.0 (crab-cam/README.md):
- Crab above the prompt acts out the current tool/activity (see list), with a one-line detail.
- Shell meter: ribs = context window, 5 pearls = 5h limit, 7 small pearls = weekly limit (red above 85%);
  `/crab-cam details` adds figures. Read via the engine's usage API, so no polling.
- Crab crew pane: per subagent a card with its own crab, title (task), elapsed time, scene line, pills
  (agent type, model, tokens once known) and a Steps list (last 50). Grouped subagents/workflows.
- No cost. No per-subagent context fill. Model and total tokens only.

## crab-cam designs (all of them)
No themes, variants or settings to pick a look: the plugin has no userConfig, only commands
(`/crab-cam` hide/show, `demo`, `meter`, `details`, `commands`, `crew`).
- One crab (Claude orange #D97757), 26 activity scenes chosen automatically by the tool called
  (shell commands are classified by content): idle, thinking, reading, coding, writing, designing,
  terminal, searching, web, briefing, delegating, talking, asking, planning, tool, done, permission,
  compacting, error, waiting, testing, git, installing, skill, memory, sharing. Each has its own
  prop animation (README table lists the triggers).
- Per-subagent looks: yes, in the crew pane and band. Body colour by arrival order in a round:
  green #1D9E75, purple #7F77DD, pink #D4537E, blue #378ADD, amber #BA7517, olive #639922 (repeats past
  six; orange stays Claude's). Each subagent acts out its own scene. Colour is not user-selectable.
- Surfaces: terminal (block glyphs), desktop app, VS Code. README says "optimised for the desktop app".
  Requires Claude Code >= 2.1.287 (tested 2.1.288).
Savvy Progress also has crabs (pixel "Clawd" costumes, from the DockCrab project): one costume per
savvy tier (astronaut = fable, detective = heavy, engineer = careful, chef = medium, racer = light,
plus an explore costume); other subagents get the plain crab in grey. Tier colours: fable #7F77DD,
heavy #D85A30, careful #BA7517, medium #378ADD, light #1D9E75, other #888780. The costume follows
the agent type, not the arrival order; `prefers-reduced-motion` stops animation.

## Is savvy-flow needed?
No. savvy-progress works alone; README: "work on their own and light up together". Without savvy-flow
the progress bar/plan/task matching and the `step` bars are absent (the panel falls back to context
fill), costumes apply only to `savvy-*` agent types. savvy-flow is a delegation workflow (skill with
five worker agents on Fable/Opus tiers) that changes how Claude works: do not adopt it as part of a
monitoring swap. Note: savvy-progress adds text to the prompt of `savvy-*` subagents on spawn and
registers an always-loaded `step` tool (extra tool in every agent's list).

## Security and maintenance
- Both are pure function-hook modules (`hooks/register.tsx`, engine API `claude-code`). Neither has
  shell-command hooks, scripts, child_process, filesystem writes, `fetch` or any URL call in the code
  (grep of the sources: imports are only `claude-code` and local files). No network, no files written
  (state in engine atoms). Both read tool-call arguments (commands, file paths, patterns) to label
  activity: crab-cam shows them on screen; savvy shows task titles. Savvy registers two MCP-style
  tools (`progress`, `step`); `progress` from a subagent is ignored and inputs are bounded.
- Mods run inside the Claude Code process with access to all session events, so review matters even
  without network code: pin to a commit and re-read the diff on updates.
- Function hooks are an early-access API (savvy tested on 2.1.286, crab-cam 2.1.287+); may break on
  updates.
- Licence: both MIT (single authors; crab-cam says unofficial, not affiliated).
- Maintenance: claude-kit 35 commits, first 2026-10-04, last 2026-10-13 (head c871c15, merges of
  community PRs), no tags/releases (plugin version in plugin.json 1.2.1). agent-kit 39 commits,
  2026-10-04 to 2026-10-28 (head cba4c49), tags crab-cam-v0.1.0 to v0.4.0. Both are about four weeks
  old, single-maintainer, and pre-1.0 or fast-moving. savvy-progress has tests (4 files); crab-cam
  has tests too.
- Not checked: the session-band plugin in claude-kit (out of scope; ships a macOS Swift notifier).

## Compatibility with our setup
- Our platform-std/change-scope hooks: platform-std uses classic command hooks (PreToolUse guard for
  Bash/Edit/Write/Read/Grep/Glob, SessionStart, UserPromptSubmit); change-scope is a function-hook
  module. Neither candidate denies tool calls (savvy's agent.spawn handler only appends to prompts and
  passes through denials), so no logical conflict expected. Not tested live.
- Band chain: handlers for `ui.render AbovePrompt` nest via `next(e)`. burn-meter calls `next` first
  and wraps the result with its usage at the right end. savvy-progress also calls `next` and draws
  the rest below its row (only while a flow exists; otherwise passes through), so it composes.
  crab-cam returns its own tree and does NOT call `next` (except hidden/survey/other surface), so any
  band beneath it (burn-meter's, agent-watch's) is dropped when crab-cam is the outer handler. Which is
  outer depends on plugin load order: unknown, needs a live test. crab-cam also duplicates burn-meter's
  5h/week data and would need `/crab-cam meter` off.
- agent-watch must be removed (or its band hidden) when adding either: both want the same band and
  an Agents-like pane. Pane ids differ (`savvy-agents`, crab-cam's own), so no pane id clash.
- Install options: (a) `claude plugin marketplace add <owner>/<repo>` then `claude plugin install`:
  tracks upstream default branch; crab-cam updates on plugin.json version bump, savvy has marketplace
  version metadata. Convenient, but a compromised or changed upstream reaches us on update; whether a
  ref can be pinned in `marketplace add` was not verified. (b) Vendor the plugin folder into
  agentic-config under a plugin entry, recording upstream URL, commit SHA and licence in a
  README/NOTICE; updates are deliberate reviewed MRs. (c) For a quick trial, `claude --plugin-dir
  <clone>` (or the `CLAUDE_CODE_PLUGIN_DIRS` env var, per the claude-kit README). Preferred: (b) with
  the pinned SHA (savvy c871c153ead54ad9547cc717d0f3e5a676c73986, crab-cam
  cba4c49f8b5ce18ce3b302f88fc092d8109d0a8f), otherwise (c) for trying.

## Alternatives considered
- Keep agent-watch unchanged: nothing new; simplest, but lacks live model, context %, cost.
- Savvy Progress: best data; band tied to its workflow; estimated cost from hard-coded prices.
- crab-cam: most fun; least data; band conflict risk.
- Both together: two panes and two bands; not recommended.

## Risks and open questions
- No live test of either in the desktop Code tab/terminal under WSL; band ordering with burn-meter
  and agent-watch unverified. A one-session trial with `--plugin-dir` would answer it.
- Price table staleness (savvy); cost is not a bill. Context fill assumes window sizes.
- Early-access hook API may change; third-party mods break first.
- Would change the recommendation: a live test showing crab-cam keeps burn-meter and the user valuing
  the visuals over data (then adopt crab-cam vendored); or savvy-progress showing the band for any
  subagent (then it could replace agent-watch).

## Evidence
- https://github.com/JohnnyVizz/claude-kit (README.md; plugins/savvy-progress/README.md,
  hooks/register.tsx PRICES/costOf/ui.render; plugins/savvy-flow/README.md; LICENSE MIT)
- https://github.com/sTomerG/agent-kit (plugins/crab-cam/README.md, hooks/scenes.ts, hooks/crew.ts
  CREW_COLOURS, hooks/register.tsx ui.render; LICENSE MIT; CLAUDE.md)
- Local: plugins/agent-watch/README.md, hooks/register.tsx; plugins/burn-meter/README.md,
  hooks/register.tsx; plugins/platform-std/hooks/hooks.json.
- Commands used: git clone into scratchpad, git log/tag, grep for fetch/child_process/fs/URLs.
