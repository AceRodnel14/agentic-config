# jira-workloginator
_Last checkpoint: 2026-11-02_

## Purpose
Small web app that shows the hours someone logged in Jira Cloud, one week at a time: a
Monday-to-Sunday bar chart (hover splits a day into per-ticket segments), a console-style fetch
log, and a day-by-day worklog list. The worklog author can differ from the API user (the API email
and token only authenticate). Times shown in a chosen IANA timezone.

## Stack and layout
- Go 1.26, stdlib HTTP; React + Vite UI in `web/`, built into `web/dist` and embedded (`cmd/app/web.go`).
- `cmd/app/`: `main.go` (server, `healthcheck` subcommand :32/:104, background `pg.Connect` :55).
- `internal/server/` (routes, auth, limiter, handlers; `/readyz` server.go:81), `internal/jira/`
  (client + paged worklog fetch), `internal/settings/`, `internal/store/` (`json.go`, `postgres.go`).
- Two compose files: `docker-compose.yml` (json storage, `/data` volume) and
  `docker-compose.db.yml` (app + `postgres:18.6-alpine3.24`, `STORAGE=postgres`).

## How to build, test, run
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
- Settings (site, emails, API token, timezone) stored plain text in `/data/config.json` or
  Postgres; the token is returned to the browser masked, so `LOGIN_PASS` must be set when shared.
- Only `https://*.atlassian.net` sites accepted, so the server can't be used to call arbitrary hosts.
- JSON storage default (no DB needed); Postgres optional via the second compose file.

## Current work
- MR !4 (`ai/1.0.0`, replaces the closed !3): major release 1.0.0: minor-pinned images, `.env`
  rules, MIT LICENSE, docs say `latest`, version in the binary (`var version` in cmd/app/main.go,
  Dockerfile `ARG VERSION` -> `-X main.version`, logged on "listening"), new CHANGELOG.
  Also the POSTGRES_PASSWORD guard (`f74689b`). Regression 2026-11-01 in Docker (unit + web tests,
  both storage modes, login, fetch against a stub Jira incl. paging and errors, Playwright UI): clean.
  Merge after gitlab-actions !7 and the gitlab-actions change that pushes `latest`; then tag
  `v1.0` / `v1.0.0`.
- Released so far: tag `v0.1` only.

## Gotchas
- `STORAGE=json` needs a writable `/data` (path fixed); on a dev machine use compose instead of `go run`.
- `docker compose config` on the db file fails without `POSTGRES_PASSWORD` (guard; expected) and
  warns about blank `POSTGRES_USER`/`POSTGRES_DB`.
- Jira's own `errorMessages` are passed to the UI (truncated to 300 chars) by design.
- `-race` can't run in the alpine Go image (no cgo).
- Debian 12 distroless is LTS-only; `static-debian13` exists (not switched yet).
