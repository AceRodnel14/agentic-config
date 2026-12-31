---
trigger: model_decision
description: "Creating or updating containerized Go/React web apps, Postgres or MongoDB stores, /healthz, /readyz, or dockerdesc.md"
---

# New applications

Baseline for every app we create. New apps are Go: backend only, or backend plus a
React + TypeScript (Vite) UI embedded in the binary. Start from agentic-config templates:
- `templates/app/`: Go backend (`cmd/app`, `internal/server` with health, `/api/info`,
  tests), `Dockerfile`, `docker-compose.yml`, `.env.example`,
  `.dockerignore`, `.gitignore`, `.gitlab-ci.yml`, `manual_cicd_lint.sh` (CI lint/test jobs run
  locally, gitlab-ci.md "Local CI lint"), README with a self-hosting guide, `dockerdesc.md`.
- `templates/app-web/`: overlay for backend + frontend; copy it over `app/` (replaces
  `Dockerfile` and `.gitlab-ci.yml`, adds `cmd/app/web.go` and `web/`). Includes the theme
  (`default` by default, reading same-origin `/.well-known/theme.json` so a reverse proxy can set
  a domain-wide mode while `light`/`dark`/`auto` pin that app locally; every app sets its own
  paired `{ light, dark }` `#rrggbb` hex palette `DEFAULT_PALETTE`, synced with `styles.css` and
  WCAG AA-checked by `theme.test.ts`), an "Appearance" item in the upper-right menu with the mode
  picker, curated hex swatches and a custom `#RRGGBB` picker (saved per browser), shared UI
  components and ESLint.
- `templates/app-accounts/`: optional overlay for users: first-run admin setup with a master key
  shown once, register/login/sessions in Postgres, change password, admin user reset, the
  `reset-password` CLI, per-user encryption (Argon2id-wrapped data key + master-key escrow) and
  compose with `postgres:18.6-alpine3.24`. It replaces the base server/config/main, compose,
  `.env.example`, `README.md` and `dockerdesc.md`; drop the README's backup-all parts when
  app-backup-all isn't used. `templates/app-accounts-web/` adds its UI (needs app-web)
  and saves the theme per user (Appearance in the user dropdown).
- `templates/app-backup-all/`: optional, needs app-accounts: `POST /api/backup-all` (master key,
  IP allowlist on the TCP peer, off by default, AES zip). It only adds files.

Copy order: `app`, `app-web`, `app-accounts`, `app-accounts-web`, `app-backup-all`. Overlays ship
no go.mod, so after copying add their pinned deps, then `go mod tidy`:
- app-accounts: `go get github.com/jackc/pgx/v5@v5.11.0 golang.org/x/crypto@v0.58.0 golang.org/x/term@v0.47.0`
- app-backup-all: `go get github.com/yeka/zip@v0.0.0-20231116150916-03d6312748a9` (no release since 2023, kept
  because certifire uses it), and set `backupName` in `backupall.go` to the repo name.

Users and backup-all are per-app choices: the reviewer judges from the request whether the new
app needs users, and separately whether it needs backup-all. When the user didn't say, ask them.

Starting a new app: copy the folder(s), rename `go.mod.tmpl` to `go.mod`, replace the
`example.com/app` module path everywhere, then `<repo-name>`, `<year>` (LICENSE) and
`<github-space>` (`AceRodnel14`) placeholders, and `<model>` in the README's AI note; run `go test ./...` (web: `npm --prefix web install`,
`npm --prefix web run build` first). agentic-config's `tests/test_app_template.py`
keeps every combination compiling. Web UIs show `<repo-name> v<version>` in a muted footer below
a divider at the bottom of the upper-right user or `Menu` dropdown (see frontend.md).

## Database
- Postgres + pgx (`postgres:18.6-alpine3.24` in compose) is the default database. An app without
  state needs none.
- Runtime image stays distroless; use alpine only when the app runs a CLI tool (say why in the Dockerfile).

### MongoDB (only when the user asks for it or the app already uses it)
- Mongo is then the app's single required store (no storage switch). Go: `go.mongodb.org/mongo-driver/v2`
  (never v1, no ODM). The v2 line supports MongoDB server 4.4 and newer (4.2 is deprecated): ask which
  server version the user runs.
- Config is one `MONGO_URI` (credentials inside, `?authSource=admin` when the user lives in `admin`): never
  committed or logged; `.env.example` leaves it empty with a placeholder comment. The database name is the
  URI path; data written by mongoose with no path lives in `test`, so default to `test` there. Log the db
  name, never the URI.
- `mongo.Connect` (no blocking), then ping and retry with backoff in the background; never exit on a missing
  or empty `MONGO_URI`: `/healthz` 200, `/readyz` (2s ping) and the API 503 until Mongo answers. Set
  `ServerSelectionTimeout` and `ConnectTimeout` (about 5s), a context timeout on every operation, and
  disconnect on `SIGTERM`.
- Existing data is read in place: keep the collection, field names and `ObjectID` `_id`s (hex strings in the
  API); set `createdAt`/`updatedAt` in code. Create indexes idempotently in the background after the first
  connect, with the same name and options as any existing one. A new index whose build fails on existing
  data (e.g. a case-insensitive unique index, collation `{locale: "en", strength: 2}`, over values that
  collide by case) is logged as an ERROR naming the colliding values and the fix; the app keeps serving on
  the old index and `/readyz` is unaffected. Queries that should use such an index pass the same collation.
  Never drop an index from code without the user's yes.
- `mongo.IsDuplicateKeyError` maps to 409; flips (toggle) are one atomic `FindOneAndUpdate` with a pipeline
  update, not read-modify-write.
- Tests that need Mongo run only when `TEST_MONGO_URI` is set (skip otherwise), on a random throwaway
  database dropped afterwards; the rest use an in-memory fake of the store interface.
- Compose: when the user already runs MongoDB, `docker-compose.yml` runs the app alone. A bundled server is
  optional (ask first): `mongo:<major>.<minor>-<suite>` (e.g. `mongo:8.0-noble`), a named volume on
  `/data/db`, no published port, healthcheck commented out, and `${MONGO_INITDB_ROOT_PASSWORD:?set MONGO_INITDB_ROOT_PASSWORD}`
  (the same exception as `POSTGRES_PASSWORD`; CI's compose check supplies only a dummy `POSTGRES_PASSWORD`, so
  put it in a file CI doesn't check, or change gitlab-actions first).
- Hardware: MongoDB 5+ needs AVX (x86_64) or ARMv8.2-A (arm64), so not a Raspberry Pi 4 or older, and Linux
  kernels 6.19-7.0.13 crash it. README states this; such hosts use a remote MongoDB.
- Background and sources: `research/mongodb-apps.md` in agentic-config.

## Always containerized
- Ships as a multi-arch image (see containers.md) built from the repo's `Dockerfile`.
- `docker-compose.yml` at the root runs the app plus only what it actually needs (core.md
  "Keep it simple") with named volumes; `docker compose up --build` must work from a fresh clone
  (apps with Postgres: after creating `.env` with `POSTGRES_PASSWORD`).
  Its healthcheck block stays commented out. No proxy (Traefik) override: app + proxy is a separate topic.
- Images are published to Docker Hub as `eacer/<repo-name>`. `latest` is the default tag
  (latest stable); `vX.Y` and `vX.Y.Z` pin a release; `main` and `main-<...>` follow the default branch.
- Compose's default image is `eacer/<repo-name>:latest` with
  `build: .`; `.env` is optional (`required: false`) and variables use `${VAR:-}`, not `${VAR:?}`,
  so CI's `docker compose config` passes without a `.env`. The exception is `POSTGRES_PASSWORD`:
  every compose file of the app (and `dockerdesc.md`) uses `${POSTGRES_PASSWORD:?set POSTGRES_PASSWORD}`,
  so compose stops with a clear message instead of starting a database that refuses a blank password.
  CI's compose check supplies a dummy value (gitlab-actions `.docker_validate_compose_file`); never
  put a real one in `.gitlab-ci.yml`.

## Plain HTTP behind a reverse proxy
- The app serves plain HTTP on `0.0.0.0:${PORT}` (default `8080`) and never terminates
  TLS: HTTPS, if wanted, is a reverse proxy in front of it, set up outside the app repo.
- It doesn't read `X-Forwarded-*` headers: absolute URLs come from `BASE_URL`, and cookies
  are `Secure` when `BASE_URL` starts with `https://`.
- `/healthz` (liveness, no dependencies) and `/readyz` (dependencies reachable).
  The image's `HEALTHCHECK` calls the health endpoint (Go: `app healthcheck`
  subcommand, since distroless has no curl), and CI's test build waits for it.
- Config only from environment variables, each documented in `.env.example` and the
  README. Logs to stdout. Graceful shutdown on `SIGTERM`. Persistent data under `/data`.
- `.env.example` lists every variable with sensible defaults; secrets (passwords, keys, tokens) are left
  empty and commented as required. The README Quick start (and `dockerdesc.md`) says prominently to
  create `.env` from `.env.example` and fill in the secrets before the first start.
- The app must start with only `.env.example` defaults so the CI smoke run can start it:
  with an empty or unreachable `DATABASE_URL`, `/healthz` answers 200, `/readyz` 503, and the
  app retries with backoff. Otherwise set `SMOKE_RUN_ARGS` or `SMOKE_RUN=false`.

## README: self-hosting guide
Every app README has a **Self-hosting** section: requirements, `.env` setup, `docker
compose pull && docker compose up -d`, the variables table, where
data lives and how to back it up, upgrading (image tag `latest` by default, `vX.Y`/`vX.Y.Z` to pin), and
the health endpoints. No real hostnames, IPs or accounts: use `app.example.com`.

## dockerdesc.md: Docker Hub description
Every repo that builds a container image has `dockerdesc.md` at the root, written to
paste into Docker Hub as the repository's full description:
- The first line is always
  `> Source code, full documentation and issues: https://github.com/AceRodnel14/<repo-name>`.
  The GitHub repo has the same name as the GitLab one, under the user `AceRodnel14`.
- Then a short description, a quick-start compose snippet, the main variables, the
  port, the `/data` volume, and the tags (`latest` by default, `vX.Y`, `vX.Y.Z`) and architectures (`linux/amd64`, `linux/arm64`).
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
