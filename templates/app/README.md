# <repo-name>

TODO: one paragraph on what the app does.

## Self-hosting

### Requirements
- Docker with the Compose plugin, on `linux/amd64` or `linux/arm64`.
- Optional: a reverse proxy in front for HTTPS. The app itself only serves plain HTTP
  on port `8080`; set `BASE_URL` to the public URL.

### Quick start
> **Create `.env` from `.env.example` and fill it in before the first start** (at least
> `BASE_URL`; any secrets are empty in the example and must be set).

```bash
mkdir <repo-name> && cd <repo-name>
curl -fsSLO https://raw.githubusercontent.com/<github-space>/<repo-name>/main/docker-compose.yml
curl -fsSL -o .env https://raw.githubusercontent.com/<github-space>/<repo-name>/main/.env.example
# edit .env now: at least BASE_URL
docker compose pull
docker compose up -d
```
Open `http://<host>:8080`. Check health with `curl -f http://<host>:8080/healthz`.

### Configuration
| Variable | Default | Description |
| :- | :- | :- |
| `PORT` | `8080` | HTTP listen port inside the container |
| `BASE_URL` | `http://localhost:8080` | Public URL users see (through the proxy) |
| `LOG_LEVEL` | `info` | `debug`, `info`, `warn`, `error` |
| `IMAGE` | `eacer/<repo-name>:latest` | Image (and tag) Compose runs or builds |
| `APP_BIND` / `APP_PORT` | `0.0.0.0` / `8080` | Host address and port to publish on |

### Data and backups
Data lives in the `app-data` volume (`/data` in the container). Back it up with:
```bash
docker run --rm -v <repo-name>_app-data:/data -v "$PWD":/backup alpine tar czf /backup/app-data.tgz -C /data .
```

### Upgrading
`latest` is the latest stable image and what Compose uses by default. Release tags
`vX.Y` and `vX.Y.Z` are pushed when a release is tagged: pin `IMAGE` to `vX.Y` for patch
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
./manual_cicd_lint.sh       # the CI lint/test jobs, locally in throwaway containers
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
