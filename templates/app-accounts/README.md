# <repo-name>

TODO: one paragraph on what the app does.

## Self-hosting

### Requirements
- Docker with the Compose plugin, on `linux/amd64` or `linux/arm64`.
- Optional: a reverse proxy in front for HTTPS. The app itself only serves plain HTTP
  on port `8080`; set `BASE_URL` to the public URL.
- PostgreSQL is part of the Compose stack (`postgres:18.6-alpine3.24`); no separate setup.

### Quick start
> **Create `.env` from `.env.example` and fill it in before the first start.** Secrets are
> empty in the example: set `POSTGRES_PASSWORD` (letters and digits; Compose refuses to start
> without it, and it is fixed once the volume exists) and `BASE_URL`.

```bash
mkdir <repo-name> && cd <repo-name>
curl -fsSLO https://raw.githubusercontent.com/<github-space>/<repo-name>/main/docker-compose.yml
curl -fsSL -o .env https://raw.githubusercontent.com/<github-space>/<repo-name>/main/.env.example
# edit .env now: set POSTGRES_PASSWORD and BASE_URL
docker compose pull
docker compose up -d
```
Open `http://<host>:8080`. Check health with `curl -f http://<host>:8080/healthz`.

### First run: admin account and master key
1. On a fresh database the page shows **Setup**. Choose a password for the `admin` user.
2. The app then shows the **master key once**. Store it somewhere safe (a password
   manager). It is never shown again and cannot be recovered.
3. Other people sign up with the **Register** tab. Registration is open: anyone who can
   reach the app can create an account, so keep it on a trusted network or behind your
   proxy's access control.

Complete setup right after deploying: whoever opens a fresh instance first becomes admin.

### Reset a password
The master key resets any user's password without losing their encrypted data: in the
admin **Users** page, or from the container:
```bash
docker compose exec app /app reset-password
```
It prompts (hidden input, never as an argument) for the master key, the username and the
new password. The user's other sessions are signed out.

### Configuration
| Variable | Default | Description |
| :- | :- | :- |
| `PORT` | `8080` | HTTP listen port inside the container |
| `BASE_URL` | `http://localhost:8080` | Public URL users see; cookies get `Secure` when it starts with `https://` |
| `LOG_LEVEL` | `info` | `debug`, `info`, `warn`, `error` |
| `DATABASE_URL` | built by Compose | Postgres DSN, e.g. `postgres://<user>:<password>@db:5432/<db>?sslmode=disable`. Empty or unreachable: the app still starts, `/healthz` is 200, `/readyz` is 503, and it retries with backoff |
| `BACKUP_ALL_ALLOWED_IPS` | empty (disabled) | Only with app-backup-all: comma-separated IPs or CIDRs allowed to call `POST /api/backup-all`, checked against the direct TCP peer. An invalid entry stops startup |

Compose-only variables (read by `docker-compose.yml`, not by the app):

| Variable | Default | Description |
| :- | :- | :- |
| `POSTGRES_USER` | `app` | Database user |
| `POSTGRES_PASSWORD` | empty (required) | Letters and digits only (it is embedded in `DATABASE_URL`). Set it before the first start: it is fixed once the volume exists |
| `POSTGRES_DB` | `app` | Database name |
| `IMAGE` | `eacer/<repo-name>:latest` | Image (and tag) Compose runs or builds |
| `APP_BIND` / `APP_PORT` | `0.0.0.0` / `8080` | Host address and port to publish on |

### Data and backups
All data lives in PostgreSQL, in the `pg-data` volume; the app container stores no files.
Back up the database (it holds the encrypted data, so keep the dump private):
```bash
docker compose exec db sh -c 'pg_dump -U "$POSTGRES_USER" "$POSTGRES_DB"' > <repo-name>-backup.sql
```
Restore into an empty database with
`docker compose exec -T db sh -c 'psql -U "$POSTGRES_USER" "$POSTGRES_DB"' < <repo-name>-backup.sql`.
Keep the master key separately: without it, lost passwords cannot be reset.

### Backup API (only with app-backup-all)
`POST /api/backup-all` returns every user's data for unattended backups. It is off unless
`BACKUP_ALL_ALLOWED_IPS` is set, ignores cookies and takes the master key in a JSON body:
```bash
curl -fsS -X POST http://<host>:8080/api/backup-all \
  -H 'Content-Type: application/json' \
  -d "{\"masterKey\":\"$MASTER_KEY\",\"backupPassword\":\"$BACKUP_PASSWORD\"}" \
  -o <repo-name>-backup-all.zip
```
- `backupPassword` must be at least 16 characters. The response is always an AES-256 zip
  holding `all.zip`, which holds one `<username>.zip` per user. Open it with `7z x`.
- Direct connections only: requests with `X-Forwarded-*`, `X-Real-Ip` or `Forwarded`
  headers, from other addresses or with another method get 404. Never put a proxy's
  address in the list. Failures are throttled (5 per 15 minutes, per IP and globally).
- Anyone with the master key and an allowed address can download every user's data, so
  keep the list tight or leave it unset.

### Security notes
- Each user's data is encrypted with a per-user key, wrapped by their login password
  (Argon2id) plus an escrow copy only the master key opens. The database alone can't
  decrypt it; a database dump plus the master key can.
- You stay signed in for 14 days from login (fixed, not extended by use) on a device you trust;
  logging out or a password change/reset ends it sooner. Sessions are stored in Postgres, so an
  app restart or upgrade doesn't sign anyone out.
- Brute-force protection: 5 failed password attempts within 5 minutes, for one username from
  one client address, lock that pair until the oldest failure is 5 minutes old (429 "Too many
  failed attempts", even for the right password). Login, change password and the admin
  master-key check share this lock, so wrong current passwords on the Account page also lock
  that user's login from the same address for a while. There is no overall per-IP limit:
  one address trying many usernames isn't slowed down. Attempts are counted before the slow
  password hashing, so parallel guesses can't slip past it. The address is the direct TCP
  peer: behind a reverse proxy every client shares the proxy's address.

### Upgrading
`latest` is the latest stable image and what Compose uses by default. Release tags
`vX.Y` and `vX.Y.Z` are pushed when a release is tagged: pin `IMAGE` to `vX.Y` for patch
updates only, then `docker compose pull && docker compose up -d`.

### Health endpoints
- `/healthz`: the process is up (liveness).
- `/readyz`: the database is reachable (readiness); 503 until it connects.

## Development
```bash
cp .env.example .env
docker compose up --build   # the whole app, as self-hosters run it
go test ./...               # store tests need TEST_DATABASE_URL, otherwise they skip
go run ./cmd/app            # backend on :8080 (set DATABASE_URL)
```
With the web UI (`web/`): `npm --prefix web install`, then `npm --prefix web run dev`
(UI on :5173, API proxied to :8080) next to `go run ./cmd/app`; `npm --prefix web test`.
`go run`/`go test` need `web/dist`: run `npm --prefix web run build` once, or create
an empty `web/dist/.keep`.
CI (gitlab-actions `templates/app.yml`): lint and tests on branches and merge requests;
on the default branch and release tags a test build with a smoke run, the multi-arch
image push to Docker Hub and the GitHub sync.

---
_Developed with assistance from AI (<model> in <tool>)._
