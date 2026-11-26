---
inclusion: manual
---

# Browser work on trusted WSL

- Applies to everyone (orchestrator and every teammate). Use the WSL-installed Google Chrome
  (`/usr/bin/google-chrome`), never the Windows host's browser; on the trusted WSL open it without asking.
- When the user asks to open Chrome in WSL (or to watch), open it visibly through WSLg so they can
  watch or switch to that window, never headless. Otherwise headless is fine, except for logins, MFA or CAPTCHAs (below),
  which need the visible window.
- Visible Chrome: prefer the tool's own browser integration, if it has one. If it can't connect, drive
  the same Chrome visibly with Playwright, keeping logins in a dedicated profile:
  `uv run --with playwright python` + `launch_persistent_context("~/.cache/claude-chrome",
  executable_path="/usr/bin/google-chrome", headless=False)`.
- Launching Chrome: prefer `uv run --with playwright python` (`launch_persistent_context(...)` or
  `connect_over_cdp(...)`) or the tool's daemon/background command support rather than shell chaining
  like `setsid nohup /usr/bin/google-chrome ... & sleep 3 && curl ...` (which breaks command-prefix
  allow matching and triggers permission prompts).
- Login pages, MFA or CAPTCHAs: stop, tell the user which site needs a login, and wait
  until they say they've logged in in that window; then continue in the same session.
  Never type, store or ask for passwords or tokens.
- Browser observation and tracking (DOM, console logs, page errors, network requests/responses,
  HAR, screenshots and traces via the tool's browser integration or Playwright/CDP) are allowed
  on the trusted WSL. Strip or redact captured `Authorization` headers, cookies, session tokens,
  passwords and the user's domains/IPs before saving anything to files, reports or notes.

## Kiro browser setup
- Browser work (WSL Chrome + Playwright/CDP): Kiro CLI v3 has no built-in local browser tool; drive
  `/usr/bin/google-chrome` via Playwright through `shell`. `orchestrator`, `frontend`, `qa` and `rea`
  declare agent-scope `sandbox_network` (`localhost`, `127.0.0.1`) and `fs_read` (`/opt/google/chrome/**`)
  allows for local CDP and Chrome access (unconfirmed on a live Kiro WSL sandbox).
