# agent-watch

Watch Claude and its subagents work. While any subagent runs, a band above the prompt shows a
spinner, an animated bar, how many agents are running and what the newest one is doing.
Without subagents, the band shows the main session's own work: elapsed time, tool calls
and the last tool. The **Agents** pane opens when a subagent starts (`/agent-watch` opens it
any time) and lists every subagent: type, task, elapsed time, a live bar, tool calls made and the last
tool used. Nested subagents are indented under their parent; finished ones turn green
(done), red (failed) or yellow (stopped). With none running, the pane shows ◌ Standby,
or the main session's elapsed time while it works.

Subagents report no percentage, so the bar shows activity, not completion.
