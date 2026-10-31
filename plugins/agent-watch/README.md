# agent-watch

Watch Claude and its subagents work. While any subagent runs, a band above the prompt shows a
spinner, an animated bar, how many agents are running and what the newest one is doing.
Without subagents, the band shows the main session's own work: elapsed time, tool calls
and the last tool with what it is doing. Another plugin's part of the band (burn-meter's
`5h 74% · 1w 53%`) stays at its right end. The **Agents** pane opens when a subagent starts (`/agent-watch` opens it
any time) and lists every subagent: type, task, elapsed time, a live bar, tool calls made and the last
tool used with what it is doing (`Bash · run tests`: the Bash description or only the command's first word,
file names, search patterns, hosts). Nested subagents are indented under their parent; finished ones turn green
(done), red (failed) or yellow (stopped). With none running, the pane shows ◌ Standby,
or the main session's elapsed time while it works.

Subagents report no percentage, so the bar shows activity, not completion.

## Crabs, model, context and cost (Agents pane only)
Each row starts with a crab: pixel art on the desktop (and VS Code), a small coloured text crab
(`\(°,°)/`) in the terminal. It waves its claws while working; done, failed (red eyes) and
stopped (closed eyes) have their own pose. Rows show a short name: the spawn's `name`, else the
type without its `plugin:` prefix (`platform-std:qa` reads `qa`).

| Who | Costume | Colour |
| :- | :- | :- |
| orchestrator (main session, in the header while it works) | captain's hat | cyan |
| reviewer | detective: deerstalker, magnifying glass | red |
| rnd | astronaut helmet | teal |
| rea | explorer: pith hat, map | purple |
| backend | engineer: goggles, wrench | blue |
| frontend | painter: beret, brush | green |
| infra | builder: hard hat | amber |
| qa | inspector: lab goggles, clipboard | yellow |
| any other subagent | plain crab | a spare colour by start order (never grey) |

The second line is the progress bar and the third the tool count and the latest tool. The
fourth shows the model that answered the latest step and the context fill (`ctx 25%`), the
fifth an estimated cost (`≈ $0.09 est.`) summed over the subagent's model responses:
- Prices are list API prices per million tokens in `hooks/pricing.ts` (as of `PRICES_AS_OF`);
  update the table when prices change. On a subscription plan nothing is billed per token, so it
  is what the work would cost on the API.
- Cache writes are priced at the 5-minute rate (1.25x input); 1-hour writes (2x) are undercounted.
- A model missing from the table shows `≈ ? est.`.
- Context % is the latest request's input tokens over the subagent model's own window (from the
  table); the session's window is used only for a model the table doesn't know.
- On the desktop, the crab's description (alt text) carries the full type, e.g. `platform-std:qa`.

The band above the prompt, and burn-meter's `5h · 1w` usage in it, are unchanged.
