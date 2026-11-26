
## Kiro browser setup
- Browser work (WSL Chrome + Playwright/CDP): Kiro CLI v3 has no built-in local browser tool; drive
  `/usr/bin/google-chrome` via Playwright through `shell`. `orchestrator`, `frontend`, `qa` and `rea`
  declare agent-scope `sandbox_network` (`localhost`, `127.0.0.1`) and `fs_read` (`/opt/google/chrome/**`)
  allows for local CDP and Chrome access (unconfirmed on a live Kiro WSL sandbox).
