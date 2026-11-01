# passman
_Last checkpoint: 2026-11-01_

## Purpose
Small self-hosted password manager (replacing Nextcloud Passwords): nested folders, click-to-copy,
passphrase generator, password health shields, custom fields, JSON / AES-zip backup and restore,
per-account appearance (light/dark/auto + accent hue). Never contacts the internet at runtime.

## Stack and layout
- Go 1.26 (flat `package main` at the root: `main.go`, `server.go`, `db.go`, `auth.go`, `vault.go`,
  `backup.go`, `export.go`, `admin.go`, `theme.go`, `crypto.go`, `resetcli.go`, `ipallow.go`, ...),
  pgx v5, golang.org/x/crypto, yeka/zip.
- Svelte 5 + Vite UI in `web/` (built into `web/dist`, embedded). Theme: `web/src/lib/themeVars.js`
  (`DEFAULT_HUE` 201, `fitWhite`/`fitOn` contrast fitting), `web/src/app.css` defaults kept in sync
  by `web/scripts/check-theme.mjs`; `web/public/theme-init.js` sets the theme before first paint.
- Postgres 18 (`postgres:18.6-alpine3.24` in compose); tables created at startup.

## How to build, test, run
- Run: `cp .env.example .env`, set `POSTGRES_PASSWORD` (letters/digits; empty in the example,
  required), `docker compose up -d`. First visit: admin setup, master key shown once.
- Go: needs `web/dist` (build the web or `mkdir -p web/dist && touch web/dist/index.html`);
  `go vet ./...`, `go test .`, `golangci-lint run .`, `GOARCH=arm64 CGO_ENABLED=0 go build ./...`.
- Web: `npm --prefix web ci`, `run lint` (ESLint flat config), `run typecheck` (svelte-check),
  `test` (theme sync + AA for every hue 0-359 light/dark, save scheduler), `run build`.
- Reset a password: `docker compose exec app reset-password <master key>`.

## Deploy target
Docker / Compose (app + Postgres), multi-arch amd64/arm64, apps.md image `<hub-user>/passman`
(default tag `latest`; `vX.Y` / `vX.Y.Z` to pin). Plain HTTP :8080 (`LISTEN_ADDR`), reverse proxy
for HTTPS with `SECURE_COOKIE=true`. GitLab repo on gitlab.com mirrored to the GitHub user from
apps.md; CI = gitlab-actions `templates/app.yml` (smoke run on from 1.0.0).

## Conventions
- Version branches `ai/X.Y.Z`; version in `main.go`, Dockerfile `ARG VERSION`, `CHANGELOG.md`.
- Env: `DATABASE_URL`, `LISTEN_ADDR`, `SESSION_MAX_AGE`, `SECURE_COOKIE`, `BACKUP_ALL_ALLOWED_IPS`;
  compose `POSTGRES_*`, `IMAGE`, `APP_BIND`, `APP_PORT`.
- Runtime `alpine:3.24` (needs `psql`: `postgresql18-client~=18`; ca-certificates/tzdata unpinned),
  build `node:22.23-alpine3.24`, `golang:1.26-alpine3.24` (containers.md minor pinning).
- White text on accent fills and `--accent` text meet WCAG AA (4.5:1) at every hue; tests enforce it.
- MIT `LICENSE`; README note that it was written with AI assistance.

## Decisions and rationale
- Per-user encryption with master-key escrow for admin resets (master key shown once, not stored).
- backup-all: IP-allowlisted direct callers only (`BACKUP_ALL_ALLOWED_IPS`), certifire copied it.
- Light is the default theme for new accounts; existing accounts keep their stored `auto`.
- 1.0.0: server starts before the DB, connects with backoff (1s doubling to 30s); `/readyz` 503
  until ready; every `/api/*` returns 503 JSON + `Retry-After: 5` while the DB is unavailable
  (startup gate `requireDB` and runtime mapping `serverError`/`dbUnavailable` in `server.go`);
  the UI retries the initial `/api/state` on 503; graceful SIGTERM; `reset-password` CLI stays fail-fast.

## Current work
- MR !5 (`ai/1.0.0`, replaces the closed !3, which already held the former !4): major release
  1.0.0 (was going to be 0.2.2): compose, app.yml CI, docs, light default theme, AA link colour,
  minor-pinned images, empty secrets in `.env.example`, MIT LICENSE, DB retry, `/readyz`, 503
  handling, graceful shutdown. QA passed.
  Merge only after the gitlab-actions change that pushes `latest` ships; then tag `v1.0` / `v1.0.0`.
- Released so far: tags `v0.1`, `v0.2` (code 0.2.1).
- Open (not planned): npm audit advisories in dev-only tooling (eslint/minimatch, deepmerge);
  if the DB drops while the page is in use, later actions show an error until reload.

## Gotchas
- Postgres 18 refuses a blank `POSTGRES_PASSWORD`; set it before the first start (fixed once the volume exists).
- `go test ./...` and plain `golangci-lint run` locally walk `web/node_modules` (flatted's Go file); use `.` / `./*.go`.
- `context.DeadlineExceeded` maps to 503, so a timed-out slow query also answers 503.
- Node 22 reaches end of life April 2027 (build stage only).
