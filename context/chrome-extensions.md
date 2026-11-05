# chrome-extensions
_Last checkpoint: 2026-11-05_

## Purpose
Personal Chrome Manifest V3 extensions, loaded unpacked in Chromium browsers (Chrome, Brave, Edge, Chromium) on
Windows and Linux. No store publishing.

- `media-downloader/`: one-click original-resolution downloads from Instagram, X, YouTube posts and Reddit
  (incl. RedGifs links); also sorts every other download into `<domain>/` folders; optional exiftool helper writes the
  post date into files. Fork/rewrite of IMDownloader 4.0.3.
- `download-organizer/`: only the per-domain folder sorting. Never run it together with media-downloader.
- `passman/`: autofill from the user's self-hosted passman password manager (reuses its web session).

## Stack and layout
- Plain JS, no build step, no bundler. Each extension folder holds its own `manifest.json`.
- media-downloader: `background.js` (downloads, batch report, folder sorting, native messaging), `sites/<site>.js`
  (isolated-world content script) + `sites/<site>-page.js` (MAIN world, reads site data), `shared/settings.js`,
  `shared/report.js` (toast text), `options.*`, `tools/diagnose*.js` (paste-in console health checks),
  `tools/smoke/` (automated smoke runner: `smoke.py`, cases in `cases.toml`, `test_smoke.py`; logs git-ignored),
  `native/` (exiftool helper: `mediadownloader_exiftool.py`, `install.sh` / `install.bat`).
- media-downloader docs: `README.md` (install/update), `context.md` (how each site works + troubleshooting per site),
  `smoke-test.md` (checklist per site, rows like R1–R10, X1–X12, Y1–Y11).
- media-downloader has a fixed ID `cedeopcefllcjmmkopihgkkngehmfmmk` (manifest `key`); download-organizer and passman
  have none (ID depends on the folder path).

## How to build, test, run
- Load: `chrome://extensions` → Developer mode → Load unpacked → the extension folder. Reload the extension and open
  tabs after code changes.
- Lint/CI: `.gitlab-ci.yml` includes gitlab-actions `lint_all` (gitleaks with `.gitleaks.toml`, ruff with
  `ruff.toml`, shellcheck) plus the GitHub sync template. Locally: `node --check <file>.js`,
  `python3 -m json.tool manifest.json`, `uvx ruff check .`, `shellcheck -S warning media-downloader/native/install.sh`.
- Live test in WSL (Linux Chrome, visible via WSLg), dedicated profile already logged in to the sites:
  `google-chrome --user-data-dir=$HOME/.mediadownloader-chrome-profile --remote-debugging-port=9222 --remote-debugging-address=127.0.0.1 --enable-unsafe-extension-debugging --no-first-run --no-default-browser-check`
  - Use `127.0.0.1:9222`, not `localhost`. Check `ps` first; another session may own it.
  - Load/refresh via CDP `Extensions.loadUnpacked {path}` (the service worker keeps old code until re-loaded).
  - Drive with `uv run --with playwright python` + `connect_over_cdp`; buttons are `.md-download-btn[data-md-kind]`
    (Reddit: always `post`); the toast is the `div` with `z-index: 2147483000`.
  - When a test needs a specific page or post (e.g. a RedGifs link post, a profile with highlights), don't hunt for
    it: ask the user to open it in the test Chrome, then attach to that tab (`/json/list`) and never close it.
    Generic pages (YouTube @MrBeast/posts, X home, a public X profile) can be opened by the agent.
  - Downloads land in `~/Downloads/<site>/`. Agents can't delete outside the repo, so ask the user to remove test files.
- Automated smoke test (from `media-downloader/`): `uv run tools/smoke/smoke.py [--interactive] [--only <site|case-id>,…]`.
  Starts/attaches the test Chrome, `Extensions.loadUnpacked`, per case: click button, read toast, diff
  `~/Downloads/<site>/`, run the site's diagnose on `diagnose = true` cases. Writes `tools/smoke/logs/<ts>/`
  (`run.log`, `results.jsonl` for AI troubleshooting, screenshots). Exit 0 pass / 1 FAIL / 2 setup.
  `cases.toml` holds public pages only (user's choice, no local cases file); specific posts are `interactive = true`
  and wait for Enter. Unattended set: `--only youtube-posts,reddit-pics,x-nasa-post,x-nasa-tile,instagram-nasa-tile`.
  Unit tests: `PYTHONDONTWRITEBYTECODE=1 uv run --with pytest --with playwright==<pin> pytest -p no:cacheprovider media-downloader/tools/smoke`.
- Exiftool helper for the test profile: `native/install.sh --profile-dir ~/.mediadownloader-chrome-profile`
  (re-run after the folder moves).

## Deploy target
None: unpacked extensions on the user's browsers. Windows users may load a copy of the folder; see
`media-downloader/README.md` "Updating an installed version".

## Conventions
- Upstream is GitLab (`git@gitlab.com:<gitlab-user>/chrome-extensions.git`, SSH); GitHub is a mirror fed by the GitLab
  sync. MRs from an `ai/` branch in a separate worktree, so the user's checkout stays untouched.
- Folder names are kebab-case (renamed 2026-10); manifest names unchanged (`mediadownloader`, `download-organizer`,
  `Passman`).
- Bump `media-downloader/manifest.json` version on behaviour changes (0.2.3 after the Instagram story fix). No CHANGELOG.
- `ruff.toml` targets py37 (exiftool helper); `[per-file-target-version]` sets py311 for `media-downloader/tools/smoke/*.py`.
- Docs sweep: adding a site or browser updates the root README (table + section), media-downloader README,
  smoke-test "Before you start"/"When something fails", and context.md "Common to all websites".
- Every time an extension is added or updated, end the final summary to the user with install and update
  instructions for it: Load unpacked from which folder, reload the extension and open tabs, settings to re-enter,
  helpers to (re)install (e.g. exiftool `native/install.sh`), and any migration step (moved folder, new ID).
- Errors name the failing call ("Post lookup failed: …"); extra detail only in Diagnose mode via `diag()`.

## Decisions and rationale
- Downloads go through `chrome.downloads` (not `<a download>`): no per-site multi-download prompt, real errors.
- Reddit post data comes from `/comments/<id>.json?raw_json=1&limit=1` (`[0].data.children[0].data`). Since 2026-10
  `/by_id/<id>.json` and `/api/info.json` return 403 even logged in. Videos use the player's `packaged-media-json`
  (plain v.redd.it files have no sound).
- RedGifs lookups go through the background worker (`api.redgifs.com` host permission).
- Instagram stories/highlights: if the slide on screen can't be identified, save the whole set rather than a wrong slide.
- Instagram GraphQL goes to `/api/graphql` with the page's `fb_dtsg` token (DTSGInitialData), like Instagram's web app;
  `/graphql/query` now returns HTML (fixed 2026-11, 0.2.3).
- Smoke runner: toast classified by text first (`shared/report.js`), colour as fallback; amber = PASS with note.
  Files are kept and listed, never deleted.

## Current work
- MR !4 (`ai/smoke-test-runner`): automated smoke runner, awaiting the user's merge. Live: all unattended cases PASS;
  interactive cases (Instagram story/highlight/carousel, Reddit RedGifs) not yet run against real posts.
- Open: X diagnose FAIL "queryId TweetResultByRestId CHANGED" (X uses a new queryId); `sites/x.js` needs an update,
  user to decide. Until then a full smoke run exits 1.
- Open (low): `tools/diagnose-reddit.js` lookup helper could validate the id and catch non-JSON.
  Logged-out testing is not needed (user's call).

## Gotchas
- Playwright `connect_over_cdp` redirects downloads to `/tmp/playwright-artifacts-*`; reset with CDP
  `Browser.setDownloadBehavior {behavior: "default"}` or "Saved" files seem to vanish.
- Background tabs don't lazy-load images: badges on avatars/banners appear only once the tab is active.
- Instagram story opened by URL shows a "View story" screen; clicking the button before it plays saves the whole set.
- Without Developer mode Chrome disables the unpacked extension after a reload ("unsupportedDeveloperExtension").
- Reddit gif-as-video mp4s often can't be dated by exiftool ("sidx box"); amber toast is expected.
- Removing an extension deletes its settings; media-downloader keeps its ID across folders, the others don't.
- `tools/smoke/` lives inside the extension folder: Chrome refuses Load unpacked if any file/folder starts with `_`
  (e.g. `__pycache__`). Keep `smoke.py` single-file, run pytest with `PYTHONDONTWRITEBYTECODE=1 -p no:cacheprovider`.
- Instagram grid tiles: an overlay intercepts clicks until the tile is hovered (runner hovers the parent first).
- Instagram's progress toast is "Downloading…" with no count.
