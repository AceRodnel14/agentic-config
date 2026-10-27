> Source code, full documentation and issues: https://github.com/AceRodnel14/<repo-name>

# <repo-name>

TODO: one paragraph on what the app does (same as the README).

## Quick start
```yaml
services:
  app:
    image: <dockerhub-user>/<repo-name>:latest
    restart: unless-stopped
    ports: ["8080:8080"]
    env_file: .env
    volumes: ["app-data:/data"]
volumes:
  app-data:
```
`docker compose up -d`, then open `http://<host>:8080`. HTTPS goes through a reverse
proxy such as Traefik (see the GitHub README).

## Configuration
| Variable | Default | Description |
| :- | :- | :- |
| `PORT` | `8080` | HTTP port inside the container |
| `BASE_URL` | `http://localhost:8080` | Public URL as users see it |
| `TRUSTED_PROXIES` | `172.16.0.0/12` | Proxies whose `X-Forwarded-*` headers are trusted |
| `LOG_LEVEL` | `info` | Log level |

Data lives in `/data`. Health: `/healthz` (liveness), `/readyz` (readiness).

## Tags
`latest`, `vX.Y`, `vX.Y.Z`. Platforms: `linux/amd64`, `linux/arm64`.
