
## Claude Code specifics
- The tool's question prompt is AskUserQuestion. Teammates are spawned with the Agent tool
  (agent type `platform-std:<name>`, `name` set to the short name) and messaged with SendMessage.
- The main agent is set by platform-std's `settings.json` (`{"agent": "orchestrator"}`).
- Local agent memory is Claude Code's auto-memory (`~/.claude/projects/<cwd-slug>/memory/`).
- Deletes: every Bash command that deletes files has a `description` saying why; change-scope shows it
  in the delete prompt. When a delete runs under change-scope's session trust (no prompt), say that the
  30-minute session trust allowed it. Inside the working directory change-scope asks; outside it, denied.
- The only commands allowed on the Windows host without asking are the chime mod's two fixed low-volume tones
  (question, finished); everything else on Windows still asks.
- Browser integration: Claude in Chrome. If it can't connect (the docs list WSL as unsupported), use the
  Playwright fallback above.
- The context checkpoint hook and the esp-board skill exist only in Claude Code.
