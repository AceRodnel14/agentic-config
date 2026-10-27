# New applications

Baseline for every app we create. New apps are Go: backend only, or backend plus a
React + TypeScript (Vite) UI embedded in the binary. Start from agentic-config templates:
- `templates/app/`: Go backend (`cmd/app`, `internal/server` with health, `/api/info`,
  trusted-proxy helpers and tests), `Dockerfile`, compose files, `.env.example`,
  `.dockerignore`, `.gitignore`, `.gitlab-ci.yml`, README with a self-hosting guide,
  `dockerdesc.md`.
- `templates/app-web/`: overlay for backend + frontend; copy it over `app/` (replaces
  `Dockerfile` and `.gitlab-ci.yml`, adds `cmd/app/web.go` and `web/`).

Starting a new app: copy the folder(s), rename `go.mod.tmpl` to `go.mod`, replace the
`example.com/app` module path everywhere, then `<repo-name>`, `<dockerhub-user>` and
`<github-space>` (`AceRodnel14`) placeholders, and `<model>` in the README's AI note; run `go test ./...` (web: `npm --prefix web install`,
`npm --prefix web run build` first). agentic-config's `tests/test_app_template.py`
keeps both variants compiling.

## Always containerized
- Ships as a multi-arch image (see containers.md) built from the repo's `Dockerfile`.
- `docker-compose.yml` at the root runs the app plus anything it needs (database,
  cache) with named volumes; `docker compose up --build` must work from a fresh clone.
- `docker-compose.traefik.yml` is an optional override that puts the app behind Traefik.

## Plain HTTP behind a reverse proxy
- The app serves plain HTTP on `0.0.0.0:${PORT}` (default `8080`). It never terminates
  TLS itself: a reverse proxy (Traefik by default) handles HTTPS and forwards HTTP.
- Behind the proxy: honour `X-Forwarded-Proto`/`-For`/`-Host` only from trusted proxies
  (`TRUSTED_PROXIES`, CIDRs); build absolute URLs from `BASE_URL`; mark cookies
  `Secure` when the original request was HTTPS.
- `/healthz` (liveness, no dependencies) and `/readyz` (dependencies reachable).
  The image's `HEALTHCHECK` calls the health endpoint (Go: `app healthcheck`
  subcommand, since distroless has no curl), and CI's test build waits for it.
- Config only from environment variables, each documented in `.env.example` and the
  README. Logs to stdout. Graceful shutdown on `SIGTERM`. Persistent data under `/data`.
- The app must start with only `.env.example` defaults (SQLite, demo mode or similar)
  so the CI smoke run can start it; otherwise set `SMOKE_RUN_ARGS` or `SMOKE_RUN=false`.

## README: self-hosting guide
Every app README has a **Self-hosting** section: requirements, `.env` setup, `docker
compose pull && docker compose up -d`, the Traefik variant, the variables table, where
data lives and how to back it up, upgrading (image tags `latest`/`vX.Y`/`vX.Y.Z`), and
the health endpoints. No real hostnames, IPs or accounts: use `app.example.com`.

## dockerdesc.md: Docker Hub description
Every repo that builds a container image has `dockerdesc.md` at the root, written to
paste into Docker Hub as the repository's full description:
- The first line is always
  `> Source code, full documentation and issues: https://github.com/AceRodnel14/<repo-name>`.
  The GitHub repo has the same name as the GitLab one, under the user `AceRodnel14`.
- Then a short description, a quick-start compose snippet, the main variables, the
  port, the `/data` volume, and the tags and architectures (`linux/amd64`, `linux/arm64`).
- It is a short version of the README. Keep the two in sync, and keep it well under
  Docker Hub's 25,000-character limit.
- No AI note (README only) and no real hostnames.
- Excluded from the image by `.dockerignore`.

## Pipeline
`.gitlab-ci.yml` includes only gitlab-actions `templates/app.yml` (details in
gitlab-ci.md):
- Pushes to branches (not `ai/*`) and merge requests: lint + tests.
- Default branch and release tags: Dockerfile/compose checks, test build with a smoke
  run, multi-arch image to Docker Hub, GitHub sync.
- At least basic tests from the first commit: unit tests plus an HTTP test of
  `/healthz` (Go `httptest`, pytest, or the frontend's test script).
