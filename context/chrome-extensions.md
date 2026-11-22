# chrome-extensions
_Last checkpoint: 2026-11-22_

## Purpose
Personal Chrome Manifest V3 extensions, loaded unpacked in Chromium browsers (Chrome, Brave, Edge, Chromium) on
Windows and Linux. No store publishing.

- `media-downloader/`: one-click original-resolution downloads from Instagram, X, YouTube posts, Reddit (incl.
  RedGifs links), RedNote, Naver Blog and Naver Entertain; also sorts every other download into `<domain>/` folders;
  optional exiftool helper writes the post date into files. Fork/rewrite of IMDownloader 4.0.3.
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
  `smoke-test.md` (checklist per site, rows like R1–R10, X1–X12, Y1–Y11, N…, NB…).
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
  Parser unit tests (Node 20+): `node --test media-downloader/tools/tests/*.test.js` (the bare directory form fails on
  Node 24; tests set `process.env.TZ` per case, so they pass in any zone).
  Smoke runner unit tests: `PYTHONDONTWRITEBYTECODE=1 uv run --with pytest --with playwright==<pin> pytest -p no:cacheprovider media-downloader/tools/smoke`.
  exiftool helper tests (pytest 9 is installed system-wide via apt `python3-pytest` since 2026-11-21, so `python3 -m pytest`
  works too): `PYTHONDONTWRITEBYTECODE=1 EXIFTOOL_DIR=<exiftool dir> EXIFTOOL_TEST_MP4=<small .mp4> python3 -m pytest -p no:cacheprovider media-downloader/tools/tests/test_exiftool_helper.py`.
- Links for interactive checks: the user fills `test-links.csv` in the main checkout's root (id, site, what, url,
  notes; git-ignored locally via `.git/info/exclude`, never committed). Read it before asking for specific pages.
- Exiftool helper for the test profile: `native/install.sh --profile-dir ~/.mediadownloader-chrome-profile`
  (re-run after the folder moves; see Gotchas for worktrees).

## Deploy target
None: unpacked extensions on the user's browsers. Windows users may load a copy of the folder; see
`media-downloader/README.md` "Updating an installed version".

## Conventions
- Upstream is GitLab (`git@gitlab.com:<gitlab-user>/chrome-extensions.git`, SSH); GitHub is a mirror fed by the GitLab
  sync. MRs from an `ai/` branch in a separate worktree, so the user's checkout stays untouched.
- Folder names are kebab-case (renamed 2026-10); manifest names unchanged (`mediadownloader`, `download-organizer`,
  `Passman`).
- Bump `media-downloader/manifest.json` on behaviour changes (minor for new features, patch for fixes; now 0.3.2 on !7).
  No CHANGELOG: release notes are bullets under media-downloader README "After any update".
- `ruff.toml` targets py37 (exiftool helper); `[per-file-target-version]` sets py311 for `media-downloader/tools/smoke/*.py`.
- Docs sweep: adding a site or browser updates the root README (table + section), media-downloader README,
  smoke-test "Before you start"/"When something fails", context.md "Common to all websites", the options.html
  folder hint and the `VARIABLES` text in `shared/settings.js`; plus a diagnose script and smoke cases per site.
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
- "Prefer description YYMMDD date" (0.3.0, setting `preferDescriptionDate`, default off): exactly one valid YYMMDD
  in the description → that date 08:00 UTC for `takenAt` and `createdDate` of every file of the post; zero or more
  than one (even the same date repeated) → real publish time. URLs stripped first; letters/digits adjacent block a
  match, `#`/`[`/`_` don't. Description = IG caption (parent post), Reddit title (original for crossposts), X
  `note_tweet` or `full_text`. Instagram, Reddit and X only: YouTube and any site added later keep the real publish
  time unless the user decides otherwise. Parser `MDSettings.descriptionDate`/`postTime` in `shared/settings.js`;
  each site computes `takenAt` once so filename and EXIF agree.
- Settings live in `chrome.storage.sync`, merged over `DEFAULTS` in `MDSettings.load()`; they survive updates with no
  migration code. New keys must also go into the explicit `MDSettings.save({...})` object in `options.js`.
- Smoke runner: toast classified by text first (`shared/report.js`), colour as fallback; amber = PASS with note.
  Files are kept and listed, never deleted.
- Exiftool dates are local time with an offset, chosen for Immich (it keeps the offset for display and day grouping;
  zoneless dates count as UTC). See research/immich-media-timestamps-exiftool.md.
- Filename `createdDate` = `MDSettings.formatDate` (`shared/settings.js`): local time + offset, `2026-11-08T134711+0800`,
  seconds truncated (0.3.1, user's choice; before: UTC `….000Z`), same as the helper's `local_stamp()`. Old files keep
  `Z` names, so name order isn't strictly chronological across versions or DST/zone changes.
- RedNote (`sites/rednote.js`): `username` = the rednote ID (never the 24-hex id or nickname); one `/explore/<id>`
  fetch per click, no prefetch/retry; originals via a ranged GET on `ci.xiaohongshu.com`, 1080 px fallback.
  See research/rednote-media-downloader.md.
- Naver: every `*.naver.com` site uses the website token `naver` (`websiteName`), each Naver site gets its own
  SITES id, `sites/<id>.js` and host folder. Shared Naver helpers move to a file only when a second Naver site exists.
- Naver Blog (`sites/naver-blog.js`, also m.blog): one button per photo, one file per click, `postfiles.pstatic.net`
  `?type=w3840`, `all_frames: true` (desktop post is in `#mainFrame`), always `_<n>`, photos only.
  See research/naver-blog-media-downloader.md.
- Naver Entertain (`sites/naver-entertain.js`, m.entertain only): `<user>` = press `hname`, date `serviceDatetime`
  (KST, never `modifyDatetime`), image URL without query; fotorama viewer waits until footer and image agree.
  See research/naver-entertain-media-downloader.md.
- X (0.3.2): X serves an old React/Redux app (`responsive-web`, `data-testid` markup, `main.*.js`) or a new one
  (`x-web`, Tailwind, `data-engagement-action`, no page data reachable), even to the same account between loads.
  Both are supported side by side, never keyed on Tailwind classes: `barKind` / `idFromArticle` in `sites/x.js`
  (new-UI id from the reply control `/compose/post?in_reply_to=<id>` or `/status/<id>/analytics`; a quoted post's plain
  link is never taken). New UI: one `TweetResultByRestId` API lookup per click (built-in queryId `DOC` in `sites/x.js`,
  `BUILT_IN` in `tools/diagnose-x.js`). `diagnose-x.js` reports which UI and downgrades old-UI-only rows in the new one.
  Details: media-downloader/context.md "Two web apps".

## Current work
- 0.3.1 merged (!6). Compatibility check 2026-11-21 on 0.3.1: YouTube, Reddit, RedGifs, Reddit YYMMDD title date,
  Instagram tile + diagnose, X media tiles PASS; X post buttons FAILed (new X web app).
- MR !7 (`ai/0.3.2-x-new-ui`, worktree `chrome-extensions-wt-0.3.2`, 0.3.2), awaiting the user's merge: X post buttons
  in both X web apps, queryId updated to the one X reported (user's OK), diagnose-x per UI. Reviewed; QA PASS in the
  new UI. Untested: old UI after the queryId change (feature list not compared), repost, quote-only post, GIF, new-UI
  `unlike` value (assumed). User declined a regression test. Next: more Naver sites in a new MR.
- Follow-ups (open):
  - RedNote post tiles: "RedNote asks for a security check" (captcha); post downloads and exiftool on RedNote files
    untested. Profile picture works.
  - Naver Entertain viewer: footer press name = `hname` verified for one outlet only; the "slide is still loading"
    refusal is unit-tested only (throttled live test waited correctly); the `/photo/viewer?albumId=` page is
    unsupported (ask the user how they reach the viewer).
  - Future improvements (Naver): GIFs, stickers, videos, old SmartEditor 2 blog posts.
  - Smoke `x-nasa-post` (index 0 is a large video, over the 60 s timeout) and `x-nasa-tile` (X re-renders the grid
    between pointerdown and mousedown) fail on 0.3.1 and 0.3.2 alike: runner timing, fix in `cases.toml`/`smoke.py`.
    Until then a full smoke run exits 1.
  - Not yet tried for lack of links: Instagram story/highlight/carousel-with-video/YYMMDD caption, RedNote posts,
    Naver Blog and Naver Entertain pages, Reddit gif-video/crosspost/gallery clicks (see `test-links.csv`).
  - `~/Image-ExifTool-13.59/exiftool` is not executable; tests ran it via `perl`.
  - Low: `tools/diagnose-reddit.js` lookup helper could validate the id and catch non-JSON.
  - User's agentic-config main checkout has untracked draft research notes; delete them after !42/!43 merge.
- Accepted: the smoke runner attaches to the only candidate tab when no tab was opened at the prompt; logged-out
  testing is not needed (user's call).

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
- Instagram grid tiles: an overlay blocks clicks until the tile is hovered (runner hovers the parent first); the
  progress toast is "Downloading…" with no count.
- The smoke runner reloads the extension at start: tabs opened before it fail with "Extension context invalidated";
  open or reload pages at its prompt. `cases.toml` allows one diagnose case per site.
- RedNote: opening a post from the grid uses RedNote's in-app loader and never shows the captcha; the captcha only
  appears on the post's own `/explore/<id>` page. Heavy research browsing triggers it.
- Restarting the test Chrome from a tool shell: launch it with `setsid nohup … &`, or it exits with the shell.
- The test profile's exiftool helper is registered to the main checkout: if that checkout is behind origin/main, test
  downloads get the old helper's dates (e.g. UTC wall-clock before 0.3.0). Pull main, or to test a worktree's helper
  re-register it with `native/install.sh --profile-dir …` (user's OK) and switch it back afterwards.
- X downloads in the new web app can take minutes on large videos; wait 2+ min for the final toast, and keep the tab
  open until it shows (closing it mid-batch left truncated `.crdownload` files).
- Filename and file dates use the browser's and the helper's own zones; a WSL Chrome with another `TZ` would disagree.
