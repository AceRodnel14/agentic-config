> Source code, full documentation and issues: https://github.com/AceRodnel14/<repo-name>

# <repo-name>

TODO: one paragraph on what the app does (same as the README).

## Quick start
```yaml
services:
  app:
    image: eacer/<repo-name>:latest
    restart: unless-stopped
    ports: ["8080:8080"]
    env_file: .env
    environment:
      DATABASE_URL: postgres://app:${POSTGRES_PASSWORD:?set POSTGRES_PASSWORD}@db:5432/app?sslmode=disable
    depends_on: [db]
  db:
    image: postgres:18.6-alpine3.24
    restart: unless-stopped
    environment:
      POSTGRES_USER: app
      POSTGRES_PASSWORD: ${POSTGRES_PASSWORD:?set POSTGRES_PASSWORD}
      POSTGRES_DB: app
    volumes: ["pg-data:/var/lib/postgresql"]
volumes:
  pg-data:
```
**Before the first start**, create `.env` and set `POSTGRES_PASSWORD` (required; letters and digits) and `BASE_URL`;
then `docker compose up -d`, then open
`http://<host>:8080`. The first visitor sets the admin password and gets the **master key
once**: store it safely. Reset a password with `docker compose exec app /app reset-password`.
For HTTPS, put a reverse proxy in front and set `BASE_URL` to the public URL.

## Configuration
| Variable | Default | Description |
| :- | :- | :- |
| `PORT` | `8080` | HTTP port inside the container |
| `BASE_URL` | `http://localhost:8080` | Public URL as users see it |
| `LOG_LEVEL` | `info` | Log level |
| `DATABASE_URL` | none | Postgres DSN; empty or unreachable: `/readyz` is 503 and the app retries |
| `BACKUP_ALL_ALLOWED_IPS` | empty (disabled) | Only with backup-all: direct callers allowed to `POST /api/backup-all` |

Data lives in Postgres (`pg-data`). Health: `/healthz` (liveness), `/readyz` (database).

## Tags
`latest` (default, latest stable), `vX.Y`, `vX.Y.Z` (releases). Platforms: `linux/amd64`, `linux/arm64`.
