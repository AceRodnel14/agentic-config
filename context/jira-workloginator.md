# jira-workloginator
_Last checkpoint: 2026-12-31_

## Session summary

Web app for reviewing Jira Cloud worklogs for one author or a group. The Go service is under
cmd/app/ and internal/, and the embedded frontend is under web/. Run ./manual_cicd_lint.sh.
When changing reporting, verify daily and weekly grouping, expected hours, per-author non-
working days, and the compact print view.

## Purpose
Small web app that shows the hours logged in Jira Cloud. `/` (one author): a fetch progress page
with the log, then (since 1.1.0) a Per day / Per week switch: Per day (default) = line chart of
hours per day over the whole range; Per week = Monday-to-Sunday bar chart (hover splits a day into coloured per-ticket
segments, a small date + day-total popup, and the day list scrolls to that day with matching
colours), the fetch log below, and a day list (one line per ticket per day: `hours KEY title`).
`/multiple` (up to 50 authors, Menu link): progress page, then one collapsible section per author
with an always-visible hours bar (worked vs Mon-Fri x 8 h; green, amber <50%, red excess drawn over
the green bar >100%), a per-month line chart with Prev/Next (expanded), a task column following the
last expanded author and month, expand/collapse all, sort by %, Export PDF (`window.print()`); 1.1.0 adds a per-author non-working days field and
Export PDF (compact) (header, hours vs expected, bar; no charts).
The worklog author can differ from the API user (the API email and token only authenticate).
Times shown in a chosen IANA timezone.

## Stack and layout
- Go 1.26, stdlib HTTP; React + Vite UI in `web/`, built into `web/dist` and embedded (`cmd/app/web.go`).
- `cmd/app/`: `main.go` (server, `healthcheck` subcommand :32/:104, background `pg.Connect` :55).
- `internal/server/` (routes server.go:80-94, auth, limiter, handlers; `POST /api/worklogs` and
  `POST /api/worklogs/multi`; `/multiple` served by the `spa()` fallback), `internal/jira/`
  (client with 429/503 retry + `onRetry` hook, `fetch.go` one pipeline for both endpoints),
  `internal/settings/` (`Users`, `NormaliseUsers`, `MaxUsers = 50`), `internal/store/` (`json.go`, `postgres.go`).
- Web: `App.tsx` routes on `window.location.pathname` (no router); `Workspace.tsx` (/),
  `MultiWorkspace.tsx` + `MultiDashboard.tsx` + `lib/multi.ts` (/multiple), `Transition.tsx`
  (progress page), `ChipInput.tsx` (user list), `WeekChart.tsx`, (1.1.0) `DayChart.tsx` (line chart shared by / and
  /multiple), `ChartViewToggle.tsx`, `DayList.tsx`, `Console.tsx`.
- Two compose files: `docker-compose.yml` (json storage, `/data` volume) and
  `docker-compose.db.yml` (app + `postgres:18.6-alpine3.24`, `STORAGE=postgres`).

## How to build, test, run
- CI lint locally: `./manual_cicd_lint.sh` (gitlab-ci.md "Local CI lint"; mirrors gitlab-actions `81e7cd1`)
  runs every CI lint/test job plus `docker build --check` and `docker compose config` in throwaway
  containers; `--list`, `--only`, `--skip`. Run before every push; QA runs it first.
- Run: `cp .env.example .env` (set `BASE_URL`, and `LOGIN_PASS` when others can reach it),
  `docker compose up -d` (or `-f docker-compose.db.yml`, then `POSTGRES_PASSWORD` is required).
- Test in Docker, not host builds (user decision): Go in `golang:1.26-alpine3.24`, web in
  `node:24.22-alpine3.24`, UI via the Playwright image; never call real Jira (QA uses a TLS stub on
  network aliases for `*.atlassian.net` with a throwaway CA via `SSL_CERT_FILE`).
- Dev: `docker compose up --build`; `go test ./...`; `go run ./cmd/app` (:8080). Go needs
  `web/dist` (`npm --prefix web run build` or empty `web/dist/.keep`).
- Web: `npm --prefix web install`, `npm --prefix web run dev` (:5173 proxied to :8080), `npm --prefix web test`.
- Postgres store test runs only with `TEST_DATABASE_URL`.
- Lint/checks: `golangci-lint run`, `go vet`, `GOARCH=arm64 CGO_ENABLED=0 go build ./...`,
  `hadolint Dockerfile`, `docker build --check .`, `docker compose config -q` (no `.env`), and
  `POSTGRES_PASSWORD=x POSTGRES_USER=u POSTGRES_DB=d docker compose -f docker-compose.db.yml config -q`.

## Deploy target
Docker / Compose, multi-arch amd64/arm64, apps.md image `<hub-user>/jira-workloginator`
(default tag `latest`; `vX.Y` / `vX.Y.Z` to pin). Plain HTTP :8080 behind an optional reverse
proxy (`BASE_URL` = public URL). GitLab repo on gitlab.com mirrored to the GitHub user from apps.md;
CI = gitlab-actions `templates/app.yml`.

## Conventions
- `docker-compose.db.yml` uses `${POSTGRES_PASSWORD:?set POSTGRES_PASSWORD}` (apps.md exception);
  CI's compose check reads only `docker-compose.yml`.
- Env config: `PORT`, `BASE_URL`, `LOG_LEVEL`, `LOGIN_PASS`, `STORAGE` (`json`|`postgres`),
  `DATABASE_URL`; compose knobs `IMAGE`, `APP_BIND`, `APP_PORT`, `POSTGRES_*` (db file only).
- Runtime distroless `static-debian12:nonroot` (rolling tag); build stages pinned
  `node:24.22-alpine3.24`, `golang:1.26-alpine3.24` (containers.md minor pinning).
- `/healthz` liveness, `/readyz` 503 until Postgres responds (with `STORAGE=postgres`).
- README ends with the AI note (Claude Opus 5.5, Claude Sonnet 5.5). MIT `LICENSE`; `CHANGELOG.md`;
  version bumped in main.go `var version` and Dockerfile `ARG VERSION` together.

## Decisions and rationale
- Default colour navy (user, 2026-11-02) so the logo's #2684FF arrows / #0052CC clock stand out:
  paired cobalt hex `DEFAULT_PALETTE` (`web/src/theme.ts`) with curated swatches + `#RRGGBB` picker,
  4-way mode (`Default` via `/.well-known/theme.json`, `Light`, `Dark`, `Auto`), and custom SVG app icon;
  `--accent-text` and `--accent-hover` keep WCAG AA in both themes (`theme.test.ts` syncs `styles.css`).
- /multiple has no "Same as user"; its API email is its own required field (prefill: stored api_email,
  else the `/` author when same_as_user). Saving keeps same_as_user true only when it was true, the
  `/` author is set and equals the API email (`lib/multi.ts` `multiSettingsToSave`): `Validate()`
  rejects same_as_user with an empty user and overwrites api_email with user.
- Settings (site, author, `users` list, API email, API token, timezone; never the date range) are one
  JSON document in `/data/config.json` or one Postgres jsonb row (no schema change for `users`).
  Stored plain text; `GET /api/settings` returns the token IN FULL (the form only hides it behind a
  reveal button), so `LOGIN_PASS` must be set when shared.
- /multiple fetch (user asked for it instead of per-user calls): each email resolved once, ONE
  paginated search `worklogAuthor in (...)` + widened worklogDate range, each issue's worklogs fetched
  once and split by author. Cap 50 users: the JQL stays in a GET URL, worst case ~7 KB (<8 KB;
  `TestSearchURLStaysUnder8KB`). Raising it means switching to `POST /rest/api/3/search/jql`.
- Stream (NDJSON): `author` (omitempty) on user/issue/error/done; shared log/issues/retry lines have
  none; multi ends with `all_done`. Unresolved email -> that author's error section, others go on;
  401/403, search or other lookup failure -> run-level fatal, no `all_done`. Single endpoint output
  unchanged apart from retry lines (golden test). Retries 3x, Retry-After, 30 s cap; UI shows amber "Retry:".
- Expected hours = (Mon-Fri workdays - non-working days) x work hours; weekend hours count (overtime).
  (1.1.0) `work_hours` setting: 1..12 whole hours, default 8, 0/missing = 8 (`internal/settings`
  Validate + GET normalise); drives the reference line on every chart and /multiple expected hours;
  applies on the next fetch (value submitted with the fetch, no live update). Non-working days:
  /multiple only, whole-day count per author, page state (not saved, reset on fetch), shown as text in
  both PDF exports (`expectedText` in `lib/multi.ts`). No specific dates by design for now.
- Per week opens on the week containing today when today is in the range, else the first week
  (`initialMonday` in `lib/dates.ts`, local date via `localToday`).
- Web tests: no jsdom (user decision 2026-11-06): `renderToStaticMarkup` + pure-function tests;
  click/hover/typing wiring is checked by QA in Playwright.
- Only `https://*.atlassian.net` sites accepted, so the server can't be used to call arbitrary hosts.
- JSON storage default (no DB needed); Postgres optional via the second compose file.

## Current work

- Main is at `1.2.1` (includes custom SVG icon and security updates).
- Open MR `!9` (`ai/1.3.0`) replaces the hue slider with the paired cobalt hex palette, curated swatches + `#RRGGBB` picker, `Default` mode via `/.well-known/theme.json`, and `jira-workloginator v1.3.0` in the Menu dropdown.

## Gotchas
- `STORAGE=json` needs a writable `/data` (path fixed); on a dev machine use compose instead of `go run`.
- `docker compose config` on the db file fails without `POSTGRES_PASSWORD` (guard; expected) and
  warns about blank `POSTGRES_USER`/`POSTGRES_DB`.
- Jira's own `errorMessages` are passed to the UI (truncated to 300 chars) by design.
- `-race` can't run in the alpine Go image (no cgo).
- Debian 12 distroless is LTS-only; `static-debian13` exists (not switched yet).
- QA builds tag the local `<hub-user>/jira-workloginator:latest` from the working tree; `docker compose pull` restores it.
- The Fetch transition only leaves for the dashboard after `done`/`all_done`; a run-level fatal stays
  on the progress page with Back.
