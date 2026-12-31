# passman
_Last checkpoint: 2026-12-31_

## Session summary

Self-hosted password manager with a Go backend, Svelte UI, PostgreSQL, and a companion
browser extension in chrome-extensions. Backend entry points are main.go, vault.go, auth.go,
share.go, and backup.go. Run ./manual_cicd_lint.sh. Verify ownership, revocation, and
backup/restore behavior when touching sharing or vault data.

## Purpose
Small self-hosted password manager (replacing Nextcloud Passwords): nested folders, click-to-copy,
passphrase generator, password health shields, custom fields, read-only password sharing (from 1.2.0),
JSON / AES-zip backup and restore, per-account appearance (light/dark/auto + accent hue). Restore takes
a picked or drag-and-dropped `.json` / `.zip` backup (`web/src/pages/Backup.svelte`; other files show
an error, a file dropped elsewhere on the page is ignored). Installable as an app (PWA) from 1.1.0.
Never contacts the internet at runtime.

## Stack and layout
- Go 1.26 (flat `package main` at the root: `main.go`, `server.go`, `db.go`, `auth.go`, `vault.go`,
  `share.go`, `match.go`, `backup.go`, `export.go`, `admin.go`, `theme.go`, `crypto.go`, `resetcli.go`,
  `ipallow.go`, ...), pgx v5, golang.org/x/crypto, yeka/zip.
- Svelte 5 + Vite UI in `web/` (built into `web/dist`, embedded; sharing dialog in
  `web/src/components/ShareDialog.svelte`). Theme: `web/src/lib/themeVars.js` (paired ocean-blue
  hex `DEFAULT_PALETTE` + `paletteFromHex` AA fitting), `web/src/app.css` defaults kept in sync by
  `web/scripts/check-theme.mjs`; `web/public/theme-init.js` resolves cached `default`/domain mode
  before first paint; `web/public/.well-known/theme.json` provides the domain default.
- PWA (1.1.0): `web/public/manifest.json` + `icon-192.png`, `icon-512.png` (transparent),
  `icon-maskable-512.png`, `apple-touch-icon.png` (white bg); head tags in `web/index.html`.
- Postgres 18 (`postgres:18.6-alpine3.24` in compose); tables created at startup.

## How to build, test, run
- CI lint locally: `./manual_cicd_lint.sh` (gitlab-ci.md "Local CI lint"; mirrors gitlab-actions `81e7cd1`)
  runs every CI lint/test job plus `docker build --check` and `docker compose config` in throwaway
  containers; `--list`, `--only`, `--skip`. Run before every push; QA runs it first.
- Run: `cp .env.example .env`, set `POSTGRES_PASSWORD` (letters/digits; empty in the example;
  compose stops with `set POSTGRES_PASSWORD` when blank or unset), `docker compose up -d`. First visit: admin setup, master key shown once.
- Test in Docker, not host builds (user decision): Go in `golang:1.26-alpine3.24`, web in
  `node:22.23-alpine3.24`, golangci-lint image `v2.12.0` (v2.6.2 fails on Go 1.26; CI uses v2.15.0).
  QA ran the stack on an `internal: true` network to prove no runtime egress.
- Go: needs `web/dist` (build the web or `mkdir -p web/dist && touch web/dist/index.html`);
  `go vet ./...`, `go test .`, `golangci-lint run .`, `GOARCH=arm64 CGO_ENABLED=0 go build ./...`.
- Web: `npm --prefix web ci`, `run lint` (ESLint flat config), `run typecheck` (svelte-check),
  `test` (theme sync + AA for every hue 0-359 light/dark, save scheduler), `run build`.
- Reset a password: `docker compose exec app reset-password <master key>`.

## Deploy target
Docker / Compose (app + Postgres), multi-arch amd64/arm64, apps.md image `<hub-user>/passman`
(default tag `latest`; `vX.Y` / `vX.Y.Z` to pin). Plain HTTP :8080 (`LISTEN_ADDR`), reverse proxy
for HTTPS with `SECURE_COOKIE=true`. The user's deployment sits behind Traefik (TLS ends there,
HTTPS only, no auth layer in front); the user keeps `SECURE_COOKIE` at its default. GitLab repo on gitlab.com mirrored to the GitHub user from
apps.md; CI = gitlab-actions `templates/app.yml` (smoke run on from 1.0.0).

## Conventions
- Compose: `${POSTGRES_PASSWORD:?set POSTGRES_PASSWORD}` (apps.md exception); other vars `${VAR:-}`.
- Startup log: `passman <version> listening on <addr> (sessions last <ttl>)` (`main.go:178`).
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
- 1.1.0 PWA (research note `research/pwa-installable-app.md`): manifest only, no service worker
  (no offline caching of vault data; Chrome/Edge install without one). Named `manifest.json`
  because Go's mime table has no `.webmanifest` type and nosniff is set; no CSP/Go change needed.
  Static theme colours (light `#f1f6f9`, dark `#0f161a`), not following the in-app toggle or hue.
  Icons generated once from `favicon.svg` with `rsvg-convert`/`magick -strip`, committed; no npm
  PWA plugin.
- 1.2.0 read-only password sharing:
  - Per-user X25519 sharing keypairs (`users.share_pub`, `users.share_priv` sealed with user DEK),
    created at signup and lazily on next login for pre-1.2.0 accounts (users must log in once
    before receiving shares).
  - Unshared passwords stay encrypted with the owner's DEK (`passwords.wrapped_key` NULL). Shared
    passwords use a per-item key `IK` wrapped under the owner's DEK on `passwords` and wrapped to
    each recipient's `share_pub` (`shareSeal`/`shareOpen`, domain-separated from escrow) in
    `password_shares`. Owner updates re-encrypt the single `passwords.data` row under `IK`;
    revoking a recipient rotates `IK` (or reverts to owner DEK if no recipients remain); deleting
    the owner password cascades to `password_shares`.
  - Recipients get pure read-only links (`PUT /api/passwords/{id}` returns 403). New shares start
    `placed = false` and are lazily placed into a root-level `"Shared with me"` folder (auto-created
    if missing) on the recipient's next vault load. Recipients can move shared items (requiring login
    password via `reauth`, same as owned items), favourite them, or remove their link. Sharing
    requires the owner's login password (`reauth`); revoking is one click.
  - Backwards compatibility: `/api/sites` and `/api/fill/{id}` include shared passwords with
    unchanged JSON shapes (`chrome-extensions/passman` works as-is). Exports (`/api/backup`,
    `/api/export`, `/api/backup-all`) materialize shared entries with latest values plus an optional
    `"shared": {"owner","sourceId"}` extension ignored by external v3 JSON tools (`esp32-deck-3.5-hid`
    and `lcd-dongle-hid-web` whitelist keys via `ArduinoJson` `passwordFilter()`). Restoring a
    recipient's backup preserves active links and skips missing shares with a grouped `reshare`
    notice asking the original owner(s) to reshare.

## Current work

- Main is at `1.3.1` (includes admin custom SVG app icon and security updates).
- Open MR `!11` (`ai/1.4.0`) replaces the hue slider with the paired ocean-blue hex palette, curated swatches + `#RRGGBB` picker, `Default` mode via `/.well-known/theme.json`, and additive `users.theme_color` column (new users default to `default`; existing user dropdown version footer preserved).

## Gotchas
- `POSTGRES_PASSWORD` is fixed once the `pg-data` volume exists; compose refuses a blank one.
- `-race` can't run in the alpine Go image (no cgo).
- `go test ./...` and plain `golangci-lint run` locally walk `web/node_modules` (flatted's Go file); use `.` / `./*.go`.
- `context.DeadlineExceeded` maps to 503, so a timed-out slow query also answers 503.
- Node 22 reaches end of life April 2027 (build stage only).
- spaHandler answers any missing file with index.html (200), so a missing `manifest.json` shows as a
  JSON parse error, not a 404.
- PWA install needs HTTPS (or `localhost`); not offered on `http://<host>:8080`. iOS home-screen app
  has its own storage (log in again). Firefox desktop has no install.
