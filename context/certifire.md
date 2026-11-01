# certifire
_Last checkpoint: 2026-11-01_

## Purpose
CertiFire: small self-hosted web app that creates self-signed SSL certificates for homelab apps.
Users pick a name, hosts (DNS, wildcards, IPv4/IPv6), RSA size and validity; the app runs the
`openssl` CLI and keeps `.crt`, `.key`, `.cnf` for download. Per-user accounts, one-click renewal,
Discord / Microsoft Teams (Workflows) webhook expiry reminders, admin + master key for password
reset, and an IP-restricted `POST /api/backup-all` for unattended full backups.

## Stack and layout
- Go 1.26 (`go.mod` `go 1.26.0`), pgx v5, golang.org/x/crypto, github.com/yeka/zip (AES zips only).
- React + TypeScript (Vite) UI in `web/`, built into `web/dist` and embedded (`web/embed.go`).
- PostgreSQL 18 (`postgres:18.6-alpine3.24` in compose); schema applied by the app at startup.
- `cmd/app/`: `main.go` (server), `reset.go` (`/app reset-password` CLI), `web.go`.
- `internal/server/`: HTTP (`server.go` routes/limiters/semaphores, `auth.go`, `certs.go`,
  `admin.go`, `webhooks.go`, `config.go`, `backupall.go`).
- `internal/store/` (DB access), `internal/crypto/` (key hierarchy, see header of `crypto.go`),
  `internal/certgen/` (cnf, validation, openssl), `internal/reminder/`, `internal/webhook/`.
- `qa/`: smoke suite (`run.sh`, `compose.qa.yml`, `helpers/cases_0[1-5]_*.sh`, `test-plan.md`).
- `design/`: `requirements.md`, `spec.md` (historical build brief), logo.

## How to build, test, run
- Run: `cp .env.example .env`, set `POSTGRES_PASSWORD` (letters/digits; empty in the example,
  Postgres 18 won't start without it) and `BASE_URL`, then `docker compose up -d --build`.
- Go: needs `web/dist` (`npm --prefix web run build` or empty `web/dist/.keep`).
  `go test ./internal/...` (DB tests need `TEST_DATABASE_URL`, else skipped silently; use a
  throwaway `postgres:18.6-alpine3.24` on 127.0.0.1). Lint: `golangci-lint run ./...`, `go vet`, gofmt.
- arm64 check: `GOARCH=arm64 CGO_ENABLED=0 go build ./...`.
- Web: `npm --prefix web install`, `npm --prefix web test`, `npm --prefix web run dev` (:5173 proxied to :8080).
- Smoke: `bash qa/run.sh` (throwaway compose stack `certifire-qa`, torn down with `down -v`;
  evidence in `qa/evidence-last/`, gitignored). `shellcheck -S warning qa/run.sh qa/helpers/*.sh` (CI runs it).
- Image checks: `hadolint Dockerfile`, `docker build --check .`, `docker compose config -q` (no `.env`).

## Deploy target
Docker / Compose (app + Postgres), multi-arch image amd64/arm64, published as the apps.md image
`<hub-user>/certifire`; compose default tag `latest`, pin with `vX.Y` / `vX.Y.Z`.
Plain HTTP :8080 behind an optional reverse proxy (`BASE_URL` = public URL; https makes cookies Secure).
GitLab repo `certifire` (gitlab.com), mirrored to the GitHub user from apps.md; CI includes
gitlab-actions `templates/app.yml` (lint/tests on MRs; build, smoke, Docker Hub push, GitHub sync on main/tags).

## Conventions
- Config only from env (`.env.example`, README env table between ENV-TABLE markers, `dockerdesc.md`).
  `.env.example` leaves secrets empty and marks them required; README Quick start says to fill `.env` first.
- `slog` JSON logs; never log keys, passwords, webhook URLs.
- Image: alpine + openssl (not distroless), non-root uid 10001, `/app healthcheck` HEALTHCHECK.
- Base images pinned to the minor incl. Alpine variant (`node:24.22-alpine3.24`,
  `golang:1.26-alpine3.24`, `alpine:3.24`); apk `openssl~=3.5` (containers.md).
- `/healthz` liveness (no DB), `/readyz` DB readiness; app starts without DB and retries.
- MIT `LICENSE`; `CHANGELOG.md`; version bumped in main.go `var version` and Dockerfile `ARG VERSION` together.

## Decisions and rationale
- Private keys encrypted with per-user DEK; DEK wrapped by login password (Argon2id) plus an
  escrow copy (X25519) opened by the master key (shown once at setup, never stored).
  Certs, cnf, hosts, expiry and webhook URLs stored plaintext so the reminder job runs unattended.
- Generated certs are CA-capable (`CA:TRUE, pathlen:0`) so browsers can trust them as a root.
- Registration open by design (trusted network expected). Sessions 12 h.
- Webhooks: Discord + Teams Workflows only, exact host/path allowlist, no redirects, retired
  `*.webhook.office.com` rejected (agentic-config research note `discord-teams-webhooks.md`).
- backup-all (modelled on passman's): off unless `BACKUP_ALL_ALLOWED_IPS` (IPs/CIDRs, direct TCP
  peer, v4-mapped unwrapped); any forwarding header, other IP or non-POST -> 404. Body
  `{masterKey, backupPassword>=16 runes}`. Throttle 5 failures/15 min per IP and global, one run
  at a time, limiters taken before Argon2. Output: AES-256 zip -> `certifire-all.zip` (plain) ->
  `<username>.zip` -> `<cert>.cnf/.crt/.key`; renewals share names, older ones `<name>_<cert-uuid>.*`,
  collisions checked case-insensitively (`fileBases`). Any decrypt failure -> 500, no partial backup.
- Default image tag `latest` (was briefly `main`); `design/spec.md:11` still says the Docker Hub
  user stays a placeholder: left as historical.

## Current work
- MR !4 (`ai/1.0.0`, replaces the closed !3): major release 1.0.0: `latest` default, minor-pinned
  images, `.env` rules, MIT LICENSE, version in the binary (`var version` in cmd/app/main.go,
  Dockerfile `ARG VERSION` -> `-X main.version`, logged on "listening"), new CHANGELOG.
  Merge only after the gitlab-actions change that pushes `latest` ships; then tag `v1.0` / `v1.0.0`.
- Released so far: tag `v0.1` only.
- Next: none planned.

## Gotchas
- `qa` case E5 (cases_02) tampers a cert so it can't decrypt; cases_05 deletes that row in the
  throwaway DB first, otherwise backup-all correctly returns 500.
- Recreating the app container clears in-memory throttles and drops its logs (cases_05 saves
  logs to `$OUT/bk_logs.txt` before each recreate).
- Docker Desktop: published-port traffic reaches the container from the Docker network gateway, so
  for backup-all bind on loopback (`APP_BIND=127.0.0.1`) and allow the Docker network.
- `go test ./...` locally also walks `web/node_modules`; use `./internal/...`.
- yeka/zip is unmaintained and zip-AES uses PBKDF2-SHA1 x1000 (hence the 16-char minimum).
- Compose smoke without `.env` needs `POSTGRES_PASSWORD=...` on the command line (blank is refused).
