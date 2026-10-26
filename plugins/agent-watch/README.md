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
