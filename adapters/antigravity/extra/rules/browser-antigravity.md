
## Antigravity browser setup
- Browser work (WSL Chrome + Playwright/CDP): Antigravity's terminal sandbox unmounts `/opt` (breaking
  `/usr/bin/google-chrome`), hides WSLg sockets and blocks `unshare`, and IDE `/browser` is
  local-workspace-only. On the trusted WSL (IDE **Turbo** / Terminal Sandbox off or `unsandboxed(...)`
  rules), `uv run --with playwright python` (`launch_persistent_context(...)` or
  `connect_over_cdp(...)`) and `run_command` with `IsDaemon: true` launch and drive
  `/usr/bin/google-chrome` (headless or visible via WSLg with `~/.cache/claude-chrome`) and track
  DOM, console and network events directly without `setsid nohup ... & sleep ... && curl ...`
  (which breaks command-prefix allow matching and triggers prompts), while `PreToolUse` guards `/mnt/`,
  `.substitute` (including `file://` URLs on browser/MCP tools), git and cluster rules.
