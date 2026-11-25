
## Kiro specifics
- The main agent is `platform-std-orchestrator` (`kiro-cli settings --global chat.defaultAgent
  platform-std-orchestrator`). Teammates are the custom agents `platform-std-<name>`, started with the
  `subagent/platform-std-<name>` tools. The orchestrator may start only those.
- Teammates report back to the orchestrator only; they can't message each other or be messaged later.
  Send a follow-up as a new subagent call that carries the previous report. Each subagent call starts
  from its own agent file, so every prompt includes the repo, the scope, the reviewer's brief and the
  file paths.
- The tool's question prompt: ask the user in chat and wait for the answer.
- The platform-std guard blocks rule breaks (exit 2, reason on stderr). Kiro hooks can't ask: anything
  the guard would ask about (Windows executables) is blocked, so ask the user in chat and let them run it.
  The trusted-host rule (ask before changes off the trusted WSL) is left to Kiro's own approval settings.
- There is no delete prompt, context checkpoint hook or esp-board skill. Ask before deletes, offer a
  context save when a change is done, and connect boards by hand.
- Browser work (WSL Chrome + Playwright/CDP): Kiro CLI v3 has no built-in local browser tool; drive
  `/usr/bin/google-chrome` via Playwright through `shell`. `orchestrator`, `frontend`, `qa` and `rea`
  declare agent-scope `sandbox_network` (`localhost`, `127.0.0.1`) and `fs_read` (`/opt/google/chrome/**`)
  allows for local CDP and Chrome access (unconfirmed on a live Kiro WSL sandbox).
- Local agent memory: none. The saved project context (`context/<repo>.md`) is printed at session start.
- `CLAUDE.md` is named in these standards only as a file repos must not have.
