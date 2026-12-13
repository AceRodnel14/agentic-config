# python-scripts
_Last checkpoint: 2026-12-01_

## Session summary
Collection of standalone Python 3.11+ automation utilities managed with `uv` (`pyproject.toml` + `uv.lock`) and self-contained `# /// script` entry points. Packages cover file organization (`file_organizer/`), Immich album folders (`immich_tools/`), Jira worklog export/viewer (`jira_worklog_export/`), Textual file listers (`list_files/`), media EXIF/metadata updaters (`media_metadata/`), Uptime Kuma monitor export (`uptime_kuma_export/`), and Playwright-based Instagram auto-downloaders (`chrome_extension_media_downloader/`, fronted by the `ig_auto.py` Textual TUI). Run `./manual_cicd_lint.sh` before pushing (`ruff check`, `ruff format --check`, `pytest` 59 tests, `shellcheck`, `yamllint`, `gitleaks`). All `.env`, `*.log`, `*_summary.txt`, and `.state/` checkpoint files under `chrome_extension_media_downloader/` are git-ignored; never commit webhook URLs or local configs.

## Purpose
Archive and active workspace of personal Python automation scripts (CLI tools, Textual TUIs, and visible-Chrome Playwright helpers for the `media-downloader` Chrome extension).

## Stack and layout
- Python `>=3.11`, managed by `uv` (`pyproject.toml`, `uv.lock`, dependency groups `jira`, `kuma`, `textual`, `dev`).
- `chrome_extension_media_downloader/`: standalone `# /// script` Playwright (`playwright==1.64.1`) & Textual (`textual>=1,<2`) automation scripts:
  - `ig_auto.py` — Textual TUI launcher (empty default URL with `https://instagram.com` fallback, URL detection, profile action picker, Verbose 50/50 split vs Silent live summary view, Copy Log/Summary to Clipboard buttons, saved-checkpoint banner + `--fresh` option, `p` Pause after row via `SIGUSR1`, `s` Stop via `SIGINT`).
  - `ig_stories_auto.py` — home/profile/direct stories auto-downloader with idempotent Pause/Play SVG control clicks (fallback `Space`/JS) and active center slide `(time[datetime], media_src)` fingerprint tracking so slides advance even when the URL stays `/stories/<user>/`.
  - `ig_posts_auto.py` — profile grid row-by-row downloader (3–5+ columns, batch-boundary scroll fill, 5–30s per-post + 5–10m per-row delays, `SIGUSR1` pause after current row, per-profile shortcode checkpoints under `.state/`, cumulative resume summaries tagging `[NEW]` and `[RETRY]`).
  - `ig_reels_auto.py` — profile `/reels/` row-by-row downloader (auto-appends `/reels/` to profile URLs, same delays and pause/resume checkpointing as `ig_posts_auto.py`).
  - `ig_highlights_auto.py` — discovers all profile highlights via carousel pagination or runs a single `/stories/highlights/<id>/` URL.
  - `.env.sample`, `README.md`.
- `file_organizer/`, `immich_tools/`, `jira_worklog_export/`, `list_files/`, `media_metadata/` (`v1/`, `v2/`), `uptime_kuma_export/`.
- `tests/`: offline `pytest` suite (`59` tests covering `chrome_extension_media_downloader`, entry points, organizers, Immich, interfaces, Jira, media).
- `.gitlab-ci.yml`: includes `$CI_PROJECT_NAMESPACE/gitlab-actions` `templates/lint_all.yml` and `templates/sync_to_github.yml`; `manual_cicd_lint.sh` mirrors CI locally.

## How to build, test, run
- Full local CI: `./manual_cicd_lint.sh`
- Direct checks: `uv lock --check && uv run --locked ruff check . && uv run --locked ruff format --check . && uv run --locked pytest`
- Instagram TUI launcher: `uv run chrome_extension_media_downloader/ig_auto.py [--url https://www.instagram.com/<user>/]`
- Individual IG scripts: `uv run chrome_extension_media_downloader/ig_{stories,posts,reels,highlights}_auto.py --url <url> [--dry-run] [--fresh]`
- Graceful CLI pause (Posts/Reels): `pkill -USR1 -f ig_posts_auto.py` (or `ig_reels_auto.py`)
- Project scripts: `uv run --no-dev [--group jira|kuma|textual] python <pkg>/<script>.py --help`

## Deploy target
Local Linux / WSL workstation (visible Google Chrome over WSLg via CDP on `127.0.0.1:9222` with dedicated profile `~/.mediadownloader-chrome-profile`). Mirrored one-way from GitLab to GitHub via `sync_to_github.yml`.

## Conventions
- `uv` + `ruff` (default 88-char line length in `pyproject.toml`, `target-version = "py311"`) + `pytest`.
- Shared `.env` in `chrome_extension_media_downloader/` holds `URL`, `DISCORD_WEBHOOK_URL`, `CHROME_PROFILE_DIR`, and optional `EXTENSION_DIR`; CLI flags always take precedence over shell env and `.env`.
- All four `ig_*_auto.py` scripts verify that the Media Downloader extension is installed and `ENABLED` via `chrome://extensions` (`chrome.developerPrivate.getExtensionsInfo`) before navigating to Instagram.
- Every `ig_*_auto.py` script overwrites its `.log` file per run and atomically updates its plain-text `*_summary.txt` after every single download; Discord alerts fire on completion, pause, warnings, media-count mismatches, errors, stuck downloads, and login redirects.

## Decisions and rationale
- Playwright IG automation scripts live here (`chrome_extension_media_downloader/`) as standalone `# /// script` files so they run without installing Playwright into the main `uv.lock`.
- Visual Y-coordinate row grouping (`ROW_TOP_TOLERANCE_PX = 24`) with scroll-ahead when the last visible row is narrower than `max_cols_seen` handles 3–5+ column layouts and Instagram's 12-item lazy-load batch boundaries cleanly.
- Page-side `MutationObserver` on Media Downloader's fixed toast (`zIndex: 2147483000`) tracks sequence numbers and parses expected vs actual media counts (`Downloading N files…`, `Saved X of Y files.`, `Only X of Y files saved.`) to prevent consecutive-toast collisions and flag mismatches.
- Both `ig_stories_auto.py` and `ig_highlights_auto.py` use explicit visible `svg[aria-label="Pause"|"Play"]` clicks (with `Space`/JS fallbacks) and active-slide `(time[datetime], active_media_src)` fingerprints; `ig_stories_auto.py` filters out `0x0` background home-feed elements and side preview cards and refreshes the fingerprint while paused before resuming.
- Pause/resume in `ig_posts_auto.py` and `ig_reels_auto.py` persists per-profile shortcode sets (`completed_codes` for `ok`/`warning`, `failed_codes` for retriable errors) under `.state/` instead of row indices, so new posts shifting the grid are downloaded first (`[NEW]`), prior failures retry (`[RETRY]`), already-downloaded tiles are skipped with unbounded scroll-ahead while the page grows, and full completion clears the checkpoint.

## Current work
- Merged: `ai/modernize-python-scripts` (GitLab MR `!1`).
- Open MR: `ai/improve-ig-auto-scripts` (GitLab MR `!3`) — TUI clipboard copy buttons, empty default URL fallback, Media Downloader extension preflight check, `ig_stories_auto.py` pause/resume & slide-advance fix, and `ig_posts_auto.py`/`ig_reels_auto.py`/`ig_auto.py` pause/resume checkpointing.

## Gotchas
- Chrome drops extensions loaded via CDP `Extensions.loadUnpacked` on restart. Either install `media-downloader` once via `chrome://extensions` (Developer mode → Load unpacked) or set `EXTENSION_DIR` in `.env` so scripts reload it via CDP each run.
- Closing any Chrome window opened on `~/.mediadownloader-chrome-profile` *without* `--remote-debugging-port=9222` is required before scripts can launch CDP on that profile.
- When opening stories from Instagram Home, the background feed stays mounted with `0x0` `<time>` and `<video>` elements and the URL may stay `/stories/<user>/` without a story ID across slides; always filter by visible bounding box and center proximity.
- `ig_profile_*.log` / `ig_profile_*_summary.txt` leftovers from pre-rename runs are ignored by `chrome_extension_media_downloader/*.log` and `chrome_extension_media_downloader/*_summary.txt` in `.gitignore`, and pause checkpoints are ignored by `chrome_extension_media_downloader/.state/`.
