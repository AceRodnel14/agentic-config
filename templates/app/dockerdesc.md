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
    volumes: ["app-data:/data"]
volumes:
  app-data:
```
Create `.env` from the variables below and edit it (at least `BASE_URL`) before the first
start, then `docker compose up -d` and open `http://<host>:8080`. For HTTPS, put a reverse
proxy in front and set `BASE_URL` to the public URL.

## Configuration
| Variable | Default | Description |
| :- | :- | :- |
| `PORT` | `8080` | HTTP port inside the container |
| `BASE_URL` | `http://localhost:8080` | Public URL as users see it |
| `LOG_LEVEL` | `info` | Log level |

Data lives in `/data`. Health: `/healthz` (liveness), `/readyz` (readiness).

## Tags
`latest` (default, latest stable), `vX.Y`, `vX.Y.Z` (releases). Platforms: `linux/amd64`, `linux/arm64`.
