# Browser launch and observation permissions (Antigravity, Claude Code, Kiro)
_Updated: 2026-11-25 · Status: adopted · Repos: agentic-config 1.0.3 (adapters/antigravity, adapters/kiro)_

**Adopted choices (user + reviewer decisions):**
1. Keep Playwright + WSL `/usr/bin/google-chrome` as the cross-tool default (do not add `chrome-devtools-mcp` or `@playwright/mcp`).
2. Antigravity: `commandExecutionPolicy: eager` on all 8 agents (user chose `eager` across all roles so git/MR, Docker, `uv`, package/provider downloads, and WSL Chrome via Playwright/CDP run without sandbox prompts while `PreToolUse` enforces all explicit blocks). Do **not** add `invoke_subagent` to `frontend` (IDE `/browser` does not work in remote WSL workspaces and `frontend` does not spawn subagents in our team model).
3. Antigravity `hooks.json` + `antigravity_guard.py`: add 4 individual `PreToolUse` matchers (`open_browser_url`, `browser_.*`, `call_mcp_tool`, `mcp_.*` — omitting redundant `browser_subagent`); parse `file://` URLs with `urllib.parse.urlparse` + `urllib.parse.unquote` + `posixpath.normpath` (handling non-empty `netloc` so `file://mnt/c/...` cannot bypass) and handle both `dict` and JSON-string `Arguments` on `call_mcp_tool` (fail closed on malformed JSON).
4. Kiro CLI v3: add agent-scope `permissions` for `sandbox_network` (`localhost`, `127.0.0.1`) and `fs_read` (`/opt/google/chrome/**`) on `orchestrator`, `qa`, `rea`, and `frontend` (Kiro `fs_read` `**` glob and local `bubblewrap` WSLg behaviour remain unconfirmed live).

## Question
What permissions are needed to launch WSL Google Chrome (`/usr/bin/google-chrome`) and track/observe browser activity (DOM, console logs, network requests/responses, screenshots, JS evaluation, CDP) across Google Antigravity (IDE, App, CLI `agy`), Claude Code, and Kiro CLI v3, and what can be configured at the `agentic-config` level while staying within platform standards (amd64+arm64, self-hosted, no secrets in repos, keep it simple, never edit user settings in `install.sh`, guard `/mnt/` and `.substitute`)?

## Recommendation
1. **Default path (smallest setup, zero new MCP servers — adopted)**: Keep **Playwright + WSL `/usr/bin/google-chrome`** (`uv run --with playwright python` + `launch_persistent_context("$HOME/.cache/claude-chrome", executable_path="/usr/bin/google-chrome", headless=False)` for visible WSLg or `headless=True` for headless) as the standard cross-tool mechanism, and configure role-scoped permissions in `agentic-config`:
   - **Antigravity (`adapters/antigravity/mapping.json`)**: Set `commandExecutionPolicy: eager` on `qa`, `rea`, and `frontend` (matching `orchestrator` and `reviewer`). Keep `backend`, `infra`, and `rnd` on `commandExecutionPolicy: sandbox`. Do **not** add `invoke_subagent` to `frontend` (IDE `/browser` does not work in remote WSL workspaces, and `frontend` does not spawn subagents in our team model).
     - *Why*: Live checks in `commandExecutionPolicy: sandbox` proved `/usr/bin/google-chrome` cannot execute at all inside Antigravity's Linux namespace sandbox (`/opt` is unmounted so the `/usr/bin/google-chrome` symlink dangles; `unshare(CLONE_NEWUSER)` is blocked by seccomp; WSLg `DISPLAY`, `/tmp/.X11-unix`, `XDG_RUNTIME_DIR`, and `/run/user/<uid>` are hidden; `~/.config` is an empty read-only tmpfs; outbound network is blocked). `qa` already needs unsandboxed execution for Docker (`docker compose`, `manual_cicd_lint.sh`), so `eager` on `qa`, `rea`, and `frontend` solves Docker and WSL Chrome cleanly without weakening `backend`, `infra`, or `rnd`.
     - *Do NOT* use `PreToolUse` `permissionOverrides` or `overwrite: {"BypassSandbox": true}` in `antigravity_guard.py` to auto-unsandbox shell commands matching `google-chrome`/`playwright`: shell chaining or inline `python -c` would let arbitrary code escape the sandbox.
   - **Claude Code (`templates/user-settings.wsl.json`, `adapters/claude/`)**: No change needed for Playwright — `templates/user-settings.wsl.json` already allows `"Bash"`, and Claude Code on WSL does not sandbox away `/opt` or WSLg. Do **not** add `mcp__claude-in-chrome__*`: Claude in Chrome remains officially unsupported on WSL.
   - **Kiro CLI v3 (`adapters/kiro/mapping.json`)**: Kiro CLI v3 has no local built-in browser tool (only Kiro cloud sandboxes preinstall Playwright/Chrome DevTools MCP). For browser-using roles (`orchestrator`, `qa`, `rea`, `frontend`), add agent-scope `permissions` rules allowing `sandbox_network` for `localhost` / `127.0.0.1` (remember: `sandbox_network` is excluded from Kiro's `all` meta-capability) and `fs_read` for `/opt/google/chrome/**` when Kiro's local `bubblewrap` sandbox is active; note in Kiro specifics that `fs_read` `**` glob support and headed WSLg Chrome under local `bubblewrap` sandboxing are unconfirmed live on a real Kiro install.
   - **Guard coverage (`hooks.json` + `antigravity_guard.py`)**: Add 4 individual `PreToolUse` matchers (`open_browser_url`, `browser_.*`, `call_mcp_tool`, `mcp_.*` — dropping redundant `browser_subagent` since `browser_.*` matches it) and extend `antigravity_guard.py` to inspect URL argument keys (`url`, `Url`, `targetUrl`, `startUrl`, `openUrl`, plus `Arguments` under `call_mcp_tool`, supporting both `dict` and JSON-string values and failing closed on malformed JSON). Parse `file://` URLs with `urllib.parse.urlparse` + `urllib.parse.unquote` + `posixpath.normpath` (handling non-empty `netloc` so `file://mnt/c/...` cannot bypass) before calling `guard_rules.check(...)` so `file:///mnt/...`, `file://mnt/...`, and `file://.../.substitute` are hard-denied.

2. **Optional upgrade (not adopted; keep in reserve)**: Configure a shared stdio Browser MCP server (**`chrome-devtools-mcp`** by Google, Apache-2.0, preferred over `@playwright/mcp` for deeper DevTools inspection and alignment with Antigravity's own bundled `chrome-devtools-mcp@1.12.0` backend) targeting `/usr/bin/google-chrome` with `--userDataDir $HOME/.cache/claude-chrome`.
   - *When to reconsider*: If interactive turn-by-turn DOM/console/network/screenshot tracking tools directly in chat are wanted without writing throwaway Playwright scripts, **or** if `frontend`/`qa`/`rea` need to launch WSL Chrome while staying on `commandExecutionPolicy: sandbox` (stdio MCP servers are spawned by the host/Language Server outside the terminal sandbox — verify WSLg env inheritance on live Antigravity IDE/WSL).
   - *Where it would live at `agentic-config` level* (without violating `install.sh`'s rule against editing user settings): inline `mcpServers` in browser-using `agents/*.md` (Antigravity + Kiro) and `.mcp.json` in `adapters/claude/source/platform-std/`, plus optional allow entries in `templates/user-settings.wsl.json` (`"mcp__chrome-devtools__*"`) and documented manual allow entries in Antigravity CLI `~/.gemini/antigravity-cli/settings.json` (`"mcp(chrome-devtools/*)"`) / App-IDE UI.

## Alternatives considered

| Option | Maturity & Licence | Multi-arch (amd64+arm64) | Browser Tracking | Security & Sandbox Fit | Operational Cost | Fit with `agentic-config` |
|---|---|---|---|---|---|---|
| **1. Playwright Python (`uv run --with playwright`) + role `eager` / `Bash`** *(Adopted default)* | High; Microsoft Playwright (Apache-2.0), already in `core.md` & `qa.md` | Full (Python + system Chrome/Chromium on amd64 & arm64) | Full CDP: console, pageerror, network req/res, HAR, DOM/a11y, screenshots, video/trace, JS eval, headed WSLg | `orchestrator`/`reviewer`/`qa`/`rea`/`frontend` run `eager` (still guarded by `PreToolUse`); `backend`/`infra`/`rnd` stay `sandbox`; zero new daemons | Lowest: zero background MCP processes, zero tool-schema token overhead | Best immediate fit; zero new dependencies; works in remote WSL Antigravity IDE windows |
| **2. `chrome-devtools-mcp` (Google official)** *(Optional reserve, not adopted)* | High; Google ChromeDevTools (Apache-2.0); `agy` 1.5.16 itself embeds `v1.12.0` launcher | Full (Node.js `npx` + system Chrome/Chromium; WSL already has Node v24.19.0) | Deepest DevTools: DOM/a11y snapshot, screenshots, console, network req/res, JS `evaluate_script`, perf traces, Lighthouse, memory | Spawns outside terminal sandbox (host/LS process); needs URL guard on `navigate_page`/`new_page` and manual `mcp(chrome-devtools/*)` allow in CLI/UI or `mcp__chrome-devtools__*` in Claude | Low-medium: Node process per session + MCP tool schema tokens (lazy in Antigravity) | Strong cross-tool option if interactive MCP tools are wanted later |
| **3. `@playwright/mcp` (Microsoft official)** | High; Microsoft (Apache-2.0) | Full (Node.js `npx` + `--executable-path`) | Full: a11y snapshot, screenshots, console (`--console-level`), network requests, JS eval; lacks Lighthouse/perf trace | Same stdio host boundary as `chrome-devtools-mcp`; adds built-in `--allowed-origins` / `--blocked-origins` flags | Low-medium: same Node process + schema overhead | Good alternative to `chrome-devtools-mcp` if origin filtering or a11y-only snapshots are preferred |
| **4. Antigravity built-in `/browser` subagent** | Active (App v2.30+, IDE v2.6+, CLI); proprietary | N/A (host app) | Full in App (built-in webview); IDE/CLI delegates to `chrome-devtools-mcp` + Chrome v144+ (`chrome://inspect/#remote-debugging`, 60s click prompt) | Built-in `execute_url`/`download_url` allowlists and `browserJsExecutionPolicy`, but configured only in App/IDE UI or CLI `settings.json` | Zero config in App; high friction in IDE/WSL | **Not sufficient for WSL IDE**: official docs state IDE `/browser` works in **local workspaces only** (not Remote-SSH / WSL remote server windows) |
| **5. Claude in Chrome (`mcp__claude-in-chrome`)** | Official Anthropic extension; proprietary | Desktop OS only | Tab automation, console, network via native messaging host | Managed in Chrome extension UI; requires `/login` subscription | Zero when supported | **Rejected for WSL**: officially unsupported on WSL (`Claude in Chrome is not supported in WSL at this time`) |
| **6. `PreToolUse` `permissionOverrides` / `overwrite: {BypassSandbox: true}` for Chrome commands** | Antigravity hook feature (`agy` 1.5.16) | N/A | Delegates to shell Playwright | **Unsafe**: matching `google-chrome`/`playwright` in shell text lets chained commands or Python code escape sandbox; `overwrite` vs `request-review` precedence unconfirmed live | Low | **Rejected** on security grounds |

## Evidence

### 1. Antigravity built-in browser architecture, tools, and config scope
- **Surface split** (`https://antigravity.google/docs/ide/browser`, `~/.gemini/antigravity/builtin/skills/antigravity_guide/references/app.md`, `ide.md`, `cli.md`):
  - **Antigravity App (v2.30.0+, personal Google accounts)**: zero-setup built-in side-panel browser (`webview_browser`) with parallel tabs, live cursor, and pause-and-resume sign-in handoff.
  - **Antigravity IDE (v2.6.0+), VS Code extension (v1.9.0+), CLI (`agy`), Enterprise accounts**: no built-in side-panel browser; `/browser <task>` spawns **`chrome-devtools-mcp`** (embedded launcher in `agy` 1.5.16 uses `npx -y chrome-devtools-mcp@1.12.0`) and attaches via CDP to a local **Google Chrome v144+** instance with `chrome://inspect/#remote-debugging` enabled (requires clicking Chrome's "Allow" prompt within 60 seconds).
  - **WSL remote IDE limitation**: `antigravity.google/docs/ide/browser` explicitly states IDE `/browser` supports **local workspaces only** and is not supported over Remote-SSH, Dev Containers, or remote workspaces (observed live in this Antigravity IDE WSL session: `ANTIGRAVITY_VSCODE_HOST=1`, `ANTIGRAVITY_LS_VERSION=cli-2.35.0`, remote server under `~/.antigravity-ide-server/bin/2.8.0-...`).
- **Built-in subagent and tool names** (verified in `~/.gemini/bin/agy` `1.5.16` binary + `~/.gemini/antigravity/builtin/skills/agy-customizations/docs/hooks.md`):
  - Built-in subagent role: `browser` (invoked via `invoke_subagent` or `/browser`). Custom agents declaring `tools:` do not inherit unlisted tools (confirmed live 2026-11-25), so calling the built-in `browser` subagent requires `invoke_subagent` in `tools:`. Currently `orchestrator`, `qa`, and `rea` declare `invoke_subagent`; `frontend` does not.
  - Internal `CortexStep` browser tool names (derived by lowercasing `CortexStep*` per `hooks.md`: `"matcher": "browser_.*"`): `browser_subagent`, `open_browser_url`, `execute_browser_javascript`, `list_browser_pages`, `browser_get_dom`, `browser_list_network_requests`, `browser_get_network_request`, `browser_click_element`, `browser_press_key`, `browser_scroll`, `browser_resize_window`, `browser_drag_pixel_to_pixel`, `capture_browser_screenshot`.
  - Chrome DevTools MCP tool names present in `agy` 1.5.16: `mcp_chrome_devtools_new_page`, `mcp_chrome_devtools_navigate_page`, `mcp_chrome_devtools_list_pages`, `mcp_chrome_devtools_select_page`, `mcp_chrome_devtools_close_page`, `mcp_chrome_devtools_take_snapshot`, `mcp_chrome_devtools_take_screenshot`, `mcp_chrome_devtools_list_console_messages`, `mcp_chrome_devtools_get_console_message`, `mcp_chrome_devtools_list_network_requests`, `mcp_chrome_devtools_get_network_request`, `mcp_chrome_devtools_click_at`, `mcp_chrome_devtools_performance_start_trace`, `mcp_chrome_devtools_performance_stop_trace`, `mcp_chrome_devtools_performance_analyze_insight`, `mcp_chrome_devtools_lighthouse_audit`, `mcp_chrome_devtools_take_memory_snapshot`, `mcp_chrome_devtools_screencast_start`, `mcp_chrome_devtools_screencast_stop` (plus `evaluate_script`).
- **What `agents/*.md` front matter supports** (all relevant YAML struct tags extracted from `agy` 1.5.16):
  - `name`, `description`, `model`, `tools`, `enabledTools`, `disabledTools`, `mainAgent`, `subagent`, `hidden`, `commandExecutionPolicy` (`off` | `auto` | `eager` | `sandbox`), `agents`, `mcpServers`, `inheritMcp`, `inheritCustomizations`, `inheritScopes`, `skills`, `preloadSkills`, `rules`, `plugins`.
  - **No** `permissions`, `browserAllowlist`, `browserJsExecutionPolicy`, `browserChromePath`, `browserCdpPort`, or `sandboxAllowNetwork` keys exist in `agents/*.md`.
- **Antigravity unified permission rule grammar** (verified regex in `agy` 1.5.16):
  - `^(command|read_file|write_file|read_url|mcp|execute_url|download_url|unsandboxed)\s*\(.*\)$`
  - `execute_url(<domain>)` (matches hostnames/subdomains; isolates `localhost` by port; restricts sensitive Google domains) and `download_url(<domain>)` are configured in App/IDE **Settings > Browser > Browser Actuation Rules** or CLI `~/.gemini/antigravity-cli/settings.json` (`permissions.allow`/`ask`/`deny`).
  - `browserChromePath`, `browserUserProfilePath`, `browserCdpPort`, `browserJsExecutionPolicy`, `browserEnabled`, `browserAllowlist.txt`, `sandboxAllowNetwork`, and `enableTerminalSandbox` are App/IDE settings or CLI `settings.json` fields — **not** `~/.gemini/config/` customization files.
- **MCP config in Antigravity** (`~/.gemini/antigravity/builtin/skills/agy-customizations/docs/mcp_servers.md`, `plugins.md`):
  - Global `~/.gemini/config/mcp_config.json`, plugin `plugins/<name>/mcp_config.json`, or agent `mcpServers`. Stdio servers are spawned directly by the Language Server (`command`, `args`, `env`). Currently `install.sh` intentionally does not manage `mcp_config.json` ("never touches settings/permissions/MCP").

### 2. Live sandbox spike on WSL (`agy` 1.5.16 / LS `cli-2.35.0`, `commandExecutionPolicy: sandbox`)
Read-only checks executed inside `platform-std-rnd` (`commandExecutionPolicy: sandbox`; no files created or modified):

```text
$ ~/.gemini/bin/agy --version
1.5.16

$ which claude && claude --version
$HOME/.local/bin/claude
2.1.310 (Claude Code)

$ /usr/bin/google-chrome --version
bash: /usr/bin/google-chrome: No such file or directory

$ ls -la /usr/bin/google-chrome* /opt/
ls: cannot access '/opt/': No such file or directory
lrwxrwxrwx 1 nobody nogroup 31 ... /usr/bin/google-chrome -> /etc/alternatives/google-chrome
lrwxrwxrwx 1 nobody nogroup 32 ... /usr/bin/google-chrome-stable -> /opt/google/chrome/google-chrome

$ printf 'DISPLAY=%s\nWAYLAND_DISPLAY=%s\nXDG_RUNTIME_DIR=%s\n' "${DISPLAY:-<unset>}" "${WAYLAND_DISPLAY:-<unset>}" "${XDG_RUNTIME_DIR:-<unset>}"
DISPLAY=<unset>
WAYLAND_DISPLAY=wayland-0
XDG_RUNTIME_DIR=<unset>

$ ls -la /tmp/.X11-unix /run/user/1000 ~/.config/google-chrome ~/.cache/claude-chrome
/tmp/.X11-unix: empty fresh tmpfs (0 sockets)
ls: cannot access '/run/user/1000': No such file or directory
ls: cannot access '$HOME/.config/google-chrome': No such file or directory
drwx------ ... $HOME/.cache/claude-chrome   (accessible, mounted rw)

$ mount (relevant entries)
on / type tmpfs (ro)
on $HOME/.cache/ms-playwright type ext4 (ro)   # contains only .links; no bundled browser
on $HOME/.cache/uv type ext4 (rw)
on $HOME/.config type tmpfs (ro)               # masks ~/.config/google-chrome

$ python3 -c 'import socket; s=socket.socket(); s.bind(("127.0.0.1",0)); print(s.getsockname())'
('127.0.0.1', 37077)   # loopback bind works inside sandbox

$ unshare -Ur true
unshare: unshare failed: Function not implemented   # seccomp blocks CLONE_NEWUSER

$ uv --offline run --with playwright python -c 'import playwright; print(playwright.__file__)'
$HOME/.cache/uv/archive-v0/.../site-packages/playwright/__init__.py   # cached & importable offline
```

**Takeaway**: Inside `commandExecutionPolicy: sandbox`, loopback binding and cached Playwright Python imports work, and `$HOME/.cache/claude-chrome` is writable — **but** `/usr/bin/google-chrome` is completely unexecutable (broken symlink because `/opt` is unmounted), Chromium's user-namespace sandbox (`unshare`) is blocked by seccomp, WSLg X11 and Wayland sockets are hidden, `~/.config` is masked, and outbound network is blocked. Launching WSL Chrome via `run_command` therefore **requires** running outside the terminal sandbox (`commandExecutionPolicy: eager`, or `BypassSandbox: true` with user approval).

### 3. Claude Code (`2.1.310`)
- **Claude in Chrome (`mcp__claude-in-chrome`)**: Still officially unsupported on WSL (requires native messaging bridge to desktop Chrome; running `/chrome` or `claude --chrome` in WSL reports WSL unsupported).
- **Playwright via `Bash`**: `templates/user-settings.wsl.json` already has `"permissions": {"allow": ["Bash", "Edit", "Write", "WebFetch", "WebSearch"]}`, so `uv run --with playwright python` + `/usr/bin/google-chrome` runs without prompts.
- **Optional Browser MCP permissions**: Claude Code MCP permission syntax (`code.claude.com/docs`) uses `mcp__<server>__*` (or `mcp__<server>__<tool>`), e.g., `"mcp__chrome-devtools__*"` or `"mcp__playwright__*"` in `permissions.allow`.

### 4. Kiro CLI v3
- **Browser tooling** (`https://kiro.dev/docs/permissions/`, `https://kiro.dev/docs/custom-agents/configuration-reference/`): Kiro cloud sandboxes preinstall headless Chrome, Playwright MCP, `agent-browser` CLI, and Chrome DevTools MCP; local Kiro CLI v3 has no built-in browser tool tag (`tools:` tags are `read`, `write`, `shell`, `web`, `subagent`, `@mcp`, `@<server>`).
- **Permissions & local sandbox**:
  - Local command sandbox uses `bubblewrap` on Linux (`sandbox_network` + `fs_read`/`fs_write` rules govern sandboxed shell commands).
  - `sandbox_network` is **explicitly excluded** from the `all` meta-capability and must be allowed explicitly per host (e.g., `localhost`, `127.0.0.1`, or target domains).
  - **Stdio MCP servers** in Kiro run **outside** the local command sandbox by default (unless `mcpSandboxing` is opted in), and can be declared per-agent via `mcpServers:` in `~/.kiro/agents/<name>.md` alongside `tools: [..., "@<server>"]` and `permissions` `capability: mcp`.

### 5. Guard hook tool names and URL argument keys
- **Antigravity built-in browser tools** (confirmed in `agy` 1.5.16 protobufs):
  - `open_browser_url`: `GetUrl` → arg key `Url` / `url`.
  - `browser_subagent`: `GetTask` → free-text task prompt (no dedicated file path key; URLs appear inside `Task`).
  - `browser_get_dom`, `browser_list_network_requests`, `browser_get_network_request`, `execute_browser_javascript`: operate on `PageId`.
- **Browser MCP tools**:
  - `chrome-devtools-mcp`: `navigate_page` (`url`), `new_page` (`url`); Antigravity eager tool names `mcp_chrome_devtools_navigate_page`, `mcp_chrome_devtools_new_page`, or lazy `call_mcp_tool` (`ServerName`, `ToolName`, `Arguments` containing `url`).
  - `@playwright/mcp`: `browser_navigate` (`url`); eager `mcp_playwright_browser_navigate` or lazy `call_mcp_tool`.
- **URL guard logic**: Check URL keys (`url`, `targeturl`, `starturl`, `openurl`, case-insensitive; plus `Arguments` on `call_mcp_tool`, handling both `dict` and JSON-string values and failing closed on malformed JSON). For any `file://` URL, parse with `urllib.parse.urlparse`, decode with `urllib.parse.unquote`, normalize with `posixpath.normpath`, and include non-empty `netloc` (e.g. `file://mnt/c/...` -> `/mnt/c/...`) before passing to `guard_rules.Call(paths=...)` so `file:///mnt/...`, `file://mnt/...`, and `file://.../.substitute` are denied by the shared rules in `core/scripts/guard_rules.py`.

### Sources
- https://antigravity.google/docs/ide/browser (and `.md` mirror)
- https://antigravity.google/docs/subagents
- https://antigravity.google/docs/permissions
- https://antigravity.google/docs/sandbox
- https://antigravity.google/docs/hooks
- https://antigravity.google/docs/settings
- https://antigravity.google/docs/mcp
- https://antigravity.google/docs/cli/reference
- Local Antigravity offline docs: `$HOME/.gemini/antigravity/builtin/skills/agy-customizations/docs/{hooks.md,mcp_servers.md,plugins.md}` and `$HOME/.gemini/antigravity/builtin/skills/antigravity_guide/{SKILL.md,references/{app.md,cli.md,ide.md}}`
- Local binary inspection: `$HOME/.gemini/bin/agy` (`1.5.16`, LS `cli-2.35.0`)
- https://github.com/ChromeDevTools/chrome-devtools-mcp (`chrome-devtools-mcp` flags & tools)
- https://github.com/microsoft/playwright-mcp (`@playwright/mcp` flags & tools)
- https://code.claude.com/docs (Claude Code MCP permission syntax & Claude in Chrome WSL limitation)
- https://kiro.dev/docs/permissions/ and https://kiro.dev/docs/custom-agents/configuration-reference/

## Risks and open questions
- **Unconfirmed live (user check required)**:
  1. **Antigravity `commandExecutionPolicy: eager` on WSL IDE**: Confirm on a live run of `qa`/`rea`/`frontend` with `commandExecutionPolicy: eager` that `run_command` executes outside the sandbox with `/opt/google/chrome/google-chrome`, `DISPLAY` / `WAYLAND_DISPLAY` + `/tmp/.X11-unix` / `$XDG_RUNTIME_DIR` intact so headed WSLg Chrome opens visibly without prompting, and that `PreToolUse` `deny` still holds under `eager`.
  2. **Antigravity stdio MCP environment on WSL**: If an optional Browser MCP (`chrome-devtools-mcp` or `@playwright/mcp`) is ever added, confirm whether the Antigravity Language Server inherits WSLg `DISPLAY` and `XDG_RUNTIME_DIR`/`WAYLAND_DISPLAY` when spawning stdio MCP servers in a remote WSL IDE window (otherwise headed mode falls back to headless unless `env` sets `DISPLAY=:0` / `WAYLAND_DISPLAY=wayland-0` / `XDG_RUNTIME_DIR=/mnt/wslg/runtime-dir`). Note: `/mnt/wslg/` is a WSLg path under `/mnt/`, which `guard_rules.py` blocks in agent tool calls — never pass `/mnt/wslg/` through agent commands; check whether `$XDG_RUNTIME_DIR` is already inherited cleanly by the host process outside the sandbox.
  3. **Antigravity `hooks.json` lazy MCP tool name**: Whether `PreToolUse` sees `call_mcp_tool` or `mcp_<server>_<tool>` for lazy MCP tools remains unconfirmed live (match both).
  4. **Kiro CLI v3 local sandbox on WSL**: Not installed locally; whether Kiro's `fs_read` accepts `**` globs (`/opt/google/chrome/**`) and whether Kiro's `bubblewrap` local sandbox mounts `/opt` and WSLg sockets is unconfirmed until tested on a real Kiro CLI v3 install.
- **Security trade-off**: Putting `qa`, `rea`, and `frontend` on `commandExecutionPolicy: eager` removes the Linux namespace sandbox for those roles (they remain gated by `PreToolUse` `antigravity_guard.py` for `/mnt/`, `.substitute`, git push/MR rules, cluster mutations, Windows executables, and board commands). Keep `backend`, `infra`, and `rnd` on `sandbox` so code/IaC work stays isolated.
- **What would change the recommendation**: If Antigravity adds a `sandboxMounts` or `allowHostBrowser` option to `agents/*.md` (or extends `/browser` to remote WSL IDE workspaces), `qa`/`rea`/`frontend` could return to `sandbox` (for browser work; `qa` still needs Docker unsandboxed). If interactive live-tab inspection in chat becomes frequent, adding `chrome-devtools-mcp` (or `@playwright/mcp`) becomes worth the extra MCP dependency.
