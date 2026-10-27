# <repo-name>

TODO: one paragraph on what the app does.

## Self-hosting

### Requirements
- Docker with the Compose plugin, on `linux/amd64` or `linux/arm64`.
- Optional: a reverse proxy for HTTPS (Traefik example below). The app itself only
  serves plain HTTP on port `8080`.

### Quick start
```bash
mkdir <repo-name> && cd <repo-name>
curl -fsSLO https://raw.githubusercontent.com/<github-space>/<repo-name>/main/docker-compose.yml
curl -fsSL -o .env https://raw.githubusercontent.com/<github-space>/<repo-name>/main/.env.example
docker compose pull
docker compose up -d
```
Open `http://<host>:8080`. Check health with `curl -f http://<host>:8080/healthz`.

### Behind Traefik (HTTPS)
Traefik terminates TLS and forwards plain HTTP to the app. With Traefik already running
on a shared Docker network (default `proxy`) and a certificate resolver configured:
1. Download `docker-compose.traefik.yml` next to `docker-compose.yml`.
2. In `.env` set `APP_HOST=app.example.com`, `BASE_URL=https://app.example.com`,
   `APP_BIND=127.0.0.1`, and if needed `TRAEFIK_NETWORK`, `TRAEFIK_ENTRYPOINT`,
   `TRAEFIK_CERTRESOLVER`.
3. `docker compose -f docker-compose.yml -f docker-compose.traefik.yml up -d`

Any other proxy works too: forward to `http://<host>:8080` and pass the
`X-Forwarded-Proto`, `X-Forwarded-For` and `X-Forwarded-Host` headers; add the proxy's
address to `TRUSTED_PROXIES`.

### Configuration
| Variable | Default | Description |
| :- | :- | :- |
| `PORT` | `8080` | HTTP listen port inside the container |
| `BASE_URL` | `http://localhost:8080` | Public URL users see (through the proxy) |
| `TRUSTED_PROXIES` | `172.16.0.0/12` | CIDRs whose `X-Forwarded-*` headers are trusted |
| `LOG_LEVEL` | `info` | `debug`, `info`, `warn`, `error` |
| `IMAGE` | `<dockerhub-user>/<repo-name>:latest` | Image (and tag) Compose runs |
| `APP_BIND` / `APP_PORT` | `0.0.0.0` / `8080` | Host address and port to publish on |

### Data and backups
Data lives in the `app-data` volume (`/data` in the container). Back it up with:
```bash
docker run --rm -v <repo-name>_app-data:/data -v "$PWD":/backup alpine tar czf /backup/app-data.tgz -C /data .
```

### Upgrading
Images are tagged `latest`, `vX.Y` and `vX.Y.Z`. Pin `IMAGE` to `vX.Y` for patch
updates only, then `docker compose pull && docker compose up -d`.

### Health endpoints
- `/healthz`: the process is up (liveness).
- `/readyz`: dependencies are reachable (readiness).

## Development
```bash
cp .env.example .env
docker compose up --build   # the whole app, as self-hosters run it
go test ./...
go run ./cmd/app            # backend on :8080
```
With the web UI (`web/`): `npm --prefix web install`, then `npm --prefix web run dev`
(UI on :5173, API proxied to :8080) next to `go run ./cmd/app`; `npm --prefix web test`.
`go run`/`go test` need `web/dist`: run `npm --prefix web run build` once, or create
an empty `web/dist/.keep`.
CI (gitlab-actions `templates/app.yml`): lint and tests on branches and merge requests;
on the default branch and release tags a test build with a smoke run, the multi-arch
image push to Docker Hub and the GitHub sync.

---
_Developed with assistance from Claude (<model>)._
