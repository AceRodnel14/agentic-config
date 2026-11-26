# chrome-extensions
_Last checkpoint: 2026-11-25_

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
  Before every push: `./manual_cicd_lint.sh` (added in !9, copy of agentic-config `templates/app/`; runs the lint jobs in
  containers; lint_node skips, there is no package.json, so JS is covered by `node --check` + unit tests).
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
  exiftool helper tests: `PYTHONDONTWRITEBYTECODE=1 EXIFTOOL_DIR=<exiftool dir> EXIFTOOL_TEST_MP4=<small .mp4> python3 -m pytest -p no:cacheprovider media-downloader/tools/tests/test_exiftool_helper.py`.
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
- Bump `media-downloader/manifest.json` on behaviour changes (minor for new features, patch for fixes; now 0.4.0 on !10).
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
- RedNote (0.3.3, `sites/rednote.js` + MAIN-world `sites/rednote-page.js`): `username` = the rednote ID (never the
  24-hex id or nickname). No note fetch, no API (user's call; `/explore/<id>` redirects since 2026-11): the tile button
  clicks `a.cover` (overlay stays open) and reads `noteDetailMap[<id>]` via a CustomEvent bridge until `time` is set
  (10 s timeout), validated as untrusted. Originals on `ci.xiaohongshu.com/<fileId>`, type from magic bytes, 1080 px
  WebP fallback; one busy lock, no retry (transient NETWORK_FAILED accepted). Details: media-downloader/context.md.
- RedNote per-slide buttons (0.4.0, `sites/rednote.js`): opened multi-photo posts (`imageList.length > 1`, not video or
  single-photo notes) get `data-md-kind="slide"` on every `#noteContainer .media-container .swiper.note-slider > .swiper-wrapper > .swiper-slide`
  (incl. `.swiper-slide-duplicate` loop copies, replacing listener-less cloned buttons via `WeakSet`). Slide index comes
  from `data-swiper-slide-index` (never DOM position); missing/out-of-range/mismatched counts refuse with
  "Photo lookup failed: …". Filename `_<n>` uses the flattened steps index (`stepsOf` / `slideSteps`, shared with `filesOf`
  so live-photo clips shift later slides' numbers), matching the batch; a live-photo slide saves photo + clip.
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
- 0.3.2 merged (!7, X post buttons in both X web apps). Untested there: old UI after the queryId change, repost,
  quote-only post, GIF, new-UI `unlike` value (assumed).
- 0.3.3 merged (!9, RedNote profile downloads read the opened note).
- MR !10 (`ai/0.4.0-rednote-slide-buttons`, worktree `chrome-extensions-rednote-slides`, 0.4.0), awaiting the user's merge:
  per-slide download buttons on RedNote multi-photo post carousels (see Decisions). Reviewed (0 findings);
  `./manual_cicd_lint.sh` passed; live-tested in WSL Chrome on a 7-photo post (slide 2 `_1` + 7-photo batch + busy lock)
  and video post (0 slide buttons). User declined a regression test. Next: more Naver sites in a new MR.
- MR !11 (`ai/0.3.4-ig-x-smoke`, worktree `chrome-extensions-ig-x-fix`, 0.3.4), awaiting the user's merge:
  updated Instagram `PolarisProfilePageContentQuery` (`29609640381972919`), `PolarisStoriesV3HighlightsPageQuery`
  (`29095961123359686`), and `PROFILE_FLAGS` (`__relay_internal__pv__PolarisDSA16EntrypointEnabledrelayprovider: false`)
  in `sites/instagram.js` and `tools/diagnose.js`; updated `tools/smoke/` (`smoke.py` DOM `el.click()` for X `post` and
  `tile`, `x-nasa-post` timeout 180 s). Reviewed (0 findings); `./manual_cicd_lint.sh` passed; unattended smoke suite
  passed (`5/5`, exit 0). User declined a regression test.
- Follow-ups (open):
  - RedNote: live photos (N11) and single-photo notes untested live; captcha path not seen live. Also on narrow viewports
    RedNote hides `#noteContainer > .author` (so the `note` button is hidden in DOM). Load the extension from the main
    checkout again after !10 merges.
  - Naver Entertain viewer: footer press name = `hname` verified for one outlet only; the "slide is still loading"
    refusal is unit-tested only (throttled live test waited correctly); the `/photo/viewer?albumId=` page is
    unsupported (ask the user how they reach the viewer).
  - Future improvements (Naver): GIFs, stickers, videos, old SmartEditor 2 blog posts.
  - Live-tested on 2026-11-25 from `test-links.csv`: Instagram story/highlight/carousel-with-video/YYMMDD caption
    (with `preferDescriptionDate` off), Naver Blog desktop/mobile, Naver Entertain article, Reddit crosspost/gallery
    all passed. Still untried: `preferDescriptionDate` enabled on `ig-yymmdd`, Naver Entertain `/photo/article/` and
    viewer, Reddit `gif-video`/`redgifs`, RedNote (skipped).
  - `~/Image-ExifTool-13.59/exiftool` is not executable; tests ran it via `perl`.
  - Low: `tools/diagnose-reddit.js` lookup helper could validate the id and catch non-JSON.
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
- RedNote: opening many notes fast (~100 in minutes) triggers the captcha: keep live tests to a handful of notes. A reload
  directly on `/discovery/item/<id>` shows no buttons (no profile context): test from the profile.
- Restarting the test Chrome from a tool shell: launch it with `setsid nohup … &`, or it exits with the shell.
- The test profile's exiftool helper is registered to the main checkout: if that checkout is behind origin/main, test
  downloads get the old helper's dates (e.g. UTC wall-clock before 0.3.0). Pull main, or to test a worktree's helper
  re-register it with `native/install.sh --profile-dir …` (user's OK) and switch it back afterwards.
- X downloads in the new web app can take minutes on large videos; wait 2+ min for the final toast, and keep the tab
  open until it shows (closing it mid-batch left truncated `.crdownload` files).
- Filename and file dates use the browser's and the helper's own zones; a WSL Chrome with another `TZ` would disagree.
