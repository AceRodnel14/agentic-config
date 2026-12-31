# certifire
_Last checkpoint: 2026-12-31_

## Session summary

Self-hosted certificate manager with a Go API, embedded web UI, PostgreSQL, and OpenSSL.
Start in cmd/app/, internal/, web/, and k8s_cron/ for expiry reminders. Run
./manual_cicd_lint.sh for shared checks or docker compose up --build for a local stack. Keep
database migrations additive and check certificate, renewal, reminder, and backup behavior
when changing those paths.

## Purpose
CertiFire: small self-hosted web app that creates self-signed SSL certificates for homelab apps.
Users pick a name, hosts (DNS, wildcards, IPv4/IPv6), RSA size and validity; the app runs the
`openssl` CLI and keeps `.crt`, `.key`, `.cnf` for download. Per-user accounts, one-click renewal,
Discord (supported) / Microsoft Teams Workflows (best-effort) webhook expiry reminders, admin +
master key for password reset, and an IP-restricted `POST /api/backup-all` for unattended full backups.

## Stack and layout
- Go 1.26 (`go.mod` `go 1.26.0`), pgx v5, golang.org/x/crypto, github.com/yeka/zip (AES zips only).
- React + TypeScript (Vite) UI in `web/`, built into `web/dist` and embedded (`web/embed.go`).
- PostgreSQL 18 (`postgres:18.6-alpine3.24` in compose); schema applied by the app at startup
  under an advisory lock (`internal/store/store.go` `Open`).
- `cmd/app/`: `main.go` (server; imports `time/tzdata`), `reset.go` (`/app reset-password`),
  `remind.go` (`/app remind`: one reminder check, then exit), `web.go`.
- `internal/server/`: HTTP (`server.go` routes/limiters/semaphores, `auth.go`, `certs.go`,
  `admin.go`, `webhooks.go`, `config.go`, `backupall.go`).
- `internal/reminder/`: `config.go` (`LoadConfig(getenv)` for REMINDER_*), `reminder.go`
  (`Mark`, `Compose`, pure `due`/`nextWake`, `Run`, `Tick` returning a `Report`).
- `internal/store/` (DB access; `ReminderCandidates(ctx, now, windowDays)`), `internal/crypto/`
  (key hierarchy, header of `crypto.go`), `internal/certgen/`, `internal/webhook/`.
- `k8s_cron/`: reference CronJob (`cronjob.yaml`) + `README.md` for `remind` (excluded from the image).
- `qa/`: smoke suite (`run.sh`, `compose.qa.yml`, `helpers/cases_0[1-6]_*.sh`, `helpers/fwd.py`,
  `test-plan.md` with F1..F24).
- `design/`: `requirements.md`, `spec.md` (build brief, kept current for 1.0.0), logo.

## How to build, test, run
- CI lint locally: `./manual_cicd_lint.sh` (gitlab-ci.md "Local CI lint"; mirrors gitlab-actions `81e7cd1`)
  runs every CI lint/test job plus `docker build --check` and `docker compose config` in throwaway
  containers; `--list`, `--only`, `--skip`. Run before every push; QA runs it first.
- Run: `cp .env.example .env`, set `POSTGRES_PASSWORD` (letters/digits; empty in the example;
  compose stops with `set POSTGRES_PASSWORD` when blank or unset) and `BASE_URL`, then
  `docker compose up -d --build`.
- Test in Docker, not host builds (user decision; spec section 12): Go in `golang:1.26-alpine3.24`
  (`apk add openssl` inside the test container for the cert tests), web in `node:24.22-alpine3.24`.
- Go: needs `web/dist` (`npm --prefix web run build` or empty `web/dist/.keep`).
  `go test ./internal/... ./cmd/...` (DB tests need `TEST_DATABASE_URL`, else skipped; use a
  throwaway `postgres:18.6-alpine3.24`). Lint: `golangci-lint` (image `v2.12.0` works with Go 1.26;
  CI uses v2.15.0), `go vet`, gofmt. arm64: `GOARCH=arm64 CGO_ENABLED=0 go build ./...`.
- Web: `npm --prefix web ci`, `npm --prefix web test` (58 tests), `npm --prefix web run dev`.
- Smoke: `TMPDIR=<scratch> bash qa/run.sh` (compose project `certifire-qa`, `down -v` on exit;
  throwaway `POSTGRES_PASSWORD` via `openssl rand -hex 24`; results only in the temp run folder,
  `KEEP=1` keeps it; exit 0 only when no case fails). Last run: 562 pass / 0 fail.
  `shellcheck -S warning qa/run.sh qa/helpers/*.sh` (CI runs it).
- Reminder check by hand: `docker compose run --rm app remind`.
- Image checks: `hadolint Dockerfile`, `docker build --check .`,
  `POSTGRES_PASSWORD=x docker compose config -q`.

## Deploy target
Docker / Compose (app + Postgres), multi-arch image amd64/arm64, published as the apps.md image
`<hub-user>/certifire`; compose default tag `latest`, pin with `vX.Y` / `vX.Y.Z`.
Plain HTTP :8080 behind an optional reverse proxy (`BASE_URL` = public URL; https makes cookies Secure).
Planned: Kubernetes behind KEDA scale-to-zero (production manifests go to kubernetes-manifests;
`k8s_cron/` is only a reference). GitLab repo `certifire` (gitlab.com), mirrored to the GitHub user
from apps.md; CI includes gitlab-actions `templates/app.yml`.

## Conventions
- Config only from env (`.env.example`, README env table between ENV-TABLE markers, `dockerdesc.md`).
  `.env.example` leaves secrets empty and marks them required.
- Compose: `${POSTGRES_PASSWORD:?set POSTGRES_PASSWORD}` (apps.md exception; gitlab-actions'
  compose check supplies a dummy); other vars `${VAR:-}`.
- `slog` JSON logs; never log keys, passwords, webhook URLs.
- Image: alpine + openssl (not distroless), non-root uid 10001, `/app healthcheck` HEALTHCHECK.
- Base images pinned to the minor incl. Alpine variant (`node:24.22-alpine3.24`,
  `golang:1.26-alpine3.24`, `alpine:3.24`); apk `openssl~=3.5`.
- `/healthz` liveness (no DB), `/readyz` DB readiness; app starts without DB and retries.
- Schema changes (spec section 3): new columns only as appended `ALTER TABLE ... ADD COLUMN IF NOT
  EXISTS` with a DEFAULT or NULL; non-additive changes need numbered run-once steps (none yet).
- MIT `LICENSE`; `CHANGELOG.md`; version bumped in main.go `var version` and Dockerfile `ARG VERSION`.

## Decisions and rationale
- Private keys encrypted with per-user DEK; DEK wrapped by login password (Argon2id) plus an
  escrow copy (X25519) opened by the master key (shown once at setup, never stored).
  Certs, cnf, hosts, expiry and webhook URLs stored plaintext so the reminder job runs unattended.
- Generated certs are CA-capable (`CA:TRUE, pathlen:0`) so browsers can trust them as a root.
- Registration open by design (trusted network expected). Sessions 14 days, fixed from login.
- Webhooks: Discord + Teams Workflows only, exact host/path allowlist, no redirects, retired
  `*.webhook.office.com` rejected (research note `discord-teams-webhooks.md`). Discord is the
  supported/tested path for now; Teams stays in code as best-effort (user decision 2026-11-02).
- Reminders (user decisions 2026-11-02):
  - By calendar date in `REMINDER_TZ` (default UTC; set to the user's zone), at `REMINDER_STEPS`
    (default 7,5,3,1,0; 0 = the expiry day), then one message per day after the expiry date until
    renewed or deleted. Dedupe in `reminders_sent` (marks `7`..`0`, `expired:<date in TZ>`).
  - `REMINDER_LOCAL_CRON=true` (24/7 Docker): in-app ticks at startup, hourly and at
    `REMINDER_TIME` (`nextWake`); a day's sends only from `REMINDER_TIME` on; same-day catch-up and
    retry; no backfill across days.
  - `REMINDER_LOCAL_CRON=false` (KEDA): no in-app ticks; a k8s CronJob runs `/app remind` (chosen over
    an HTTP endpoint: wakes nothing, exposes nothing). `remind` ignores REMINDER_TIME; exit 0 done
    (incl. broken webhook), 1 on config/DB error or any delayed send (Job retries), 2 usage.
  - Message dates shown in REMINDER_TZ; the UI countdown keeps 24 h units (can differ by one day).
- backup-all (modelled on passman's): off unless `BACKUP_ALL_ALLOWED_IPS` (IPs/CIDRs, direct TCP
  peer); any forwarding header, other IP or non-POST -> 404. Body `{masterKey, backupPassword>=16
  runes}`. Throttle 5 failures/15 min per IP and global, one run at a time. Output: AES-256 zip ->
  `certifire-all.zip` -> `<username>.zip` -> `<cert>.cnf/.crt/.key`. Any decrypt failure -> 500.
- Upgrades from `v0.1` need no migration: the schema is unchanged since the first commit and
  Postgres stays on major 18; keep the existing `POSTGRES_PASSWORD` (fixed once the volume exists).

## Current work

- Main is at `1.1.1` (includes admin custom SVG app icon and security updates).
- Open MR `!8` (`ai/1.2.0`) replaces the hue slider with the paired flame-orange hex palette, curated swatches + `#RRGGBB` picker, `Default` mode via `/.well-known/theme.json`, additive `users.theme_color` column (new users default to `default`), and an upper-right user dropdown with `certifire v1.2.0` footer.

## Gotchas
- QA stack runs on an `internal: true` network; a `gw` relay (`qa/helpers/fwd.py`) is the only way
  in from the host. Never stop the webhook stub in a case: `discord.com` would resolve to the real
  host (happened once, fake data, fixed by pinning to <address>).
- `qa` case E5 (cases_02) tampers a cert so it can't decrypt; cases_05 deletes that row first,
  otherwise backup-all correctly returns 500.
- Recreating the app container clears in-memory throttles and drops its logs.
- Docker Desktop: published-port traffic reaches the container from the Docker network gateway, so
  for backup-all bind on loopback (`APP_BIND=<address>`) and allow the Docker network.
- `go test ./...` also walks `web/node_modules`; use `./internal/... ./cmd/...`.
- `-race` can't run in the alpine Go image (no cgo).
- yeka/zip is unmaintained and zip-AES uses PBKDF2-SHA1 x1000 (hence the 16-char minimum).
- On the 1.0.0 upgrade day, an already-expired cert may get one extra or one missing daily reminder
  when `REMINDER_TZ` isn't UTC (old marks used UTC dates).
