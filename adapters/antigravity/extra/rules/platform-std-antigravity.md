
## Antigravity specifics (experimental)
- The main agent is `platform-std-orchestrator` (select it in `/agents`). Teammates are the custom agents
  `platform-std-<name>`, started as subagents. A subagent starts from its own agent file, so every prompt
  includes the repo, the scope, the reviewer's brief and the file paths. Follow-up work for a teammate
  goes to the same subagent conversation when the tool allows it, otherwise to a new subagent call that
  carries the previous report.
- The tool's question prompt: ask the user in chat and wait for the answer.
- The domain standards are not always loaded: read the matching rule file by path before working in
  that area (Domain standards list above).
- The platform-std guard hook denies rule breaks and asks before Windows executables. The trusted-host
  rule (ask before changes off the trusted WSL) is left to Antigravity's own review settings.
  Hook failures are not documented, so the hook blocks on its own errors. Never work around a deny:
  tell the user what was blocked and why.
- There is no delete prompt, context checkpoint hook or esp-board skill. Ask before deletes, offer a
  context save when a change is done, and connect boards by hand.
- Local agent memory: none. The saved project context (`context/<repo>.md`) is added at session start.
- `CLAUDE.md` is named in these standards only as a file repos must not have.
