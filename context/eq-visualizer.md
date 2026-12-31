# eq-visualizer
_Last checkpoint: 2026-12-31_

## Session summary

Philippine earthquake monitoring and multi-regime tectonic heatmap web app powered by DOST-PHIVOLCS data. The Go service and isolated scraper worker live under `cmd/app/`, `cmd/scraper/`, and `internal/`, with an embedded React + TypeScript (Vite) UI under `web/` and bundled Philippine EEZ, coastline, trench, fault, and volcano datasets in `web/src/data/phGeo.json` and `internal/tectonics/data.json`. Run `./manual_cicd_lint.sh` before every push. Public map viewing needs no login, while retention rotation and PHIVOLCS URL imports are protected by an optional shared password (`LOGIN_PASS`). Database retention defaults to 1 year (`365` days) with `M >= 5.5` mainshock anchor preservation across cutoffs, and the UI caps display queries to a 1-month (`31` inclusive days) `From`–`To` window.

## Purpose
Monitors Philippine earthquakes from `https://earthquake.phivolcs.dost.gov.ph/` and visually separates four seismic regimes that a naive count heatmap blends together:
- **Devastating mainshocks:** Gutenberg–Richter radiated energy ($E = 10^{1.5M+4.8}$ J), PEIS intensity badges, and shockwave rings (`M >= 6.0`, `Expecting Damage: YES`, or `PEIS >= VI`).
- **Aftershock sequences:** Hybrid classification combining explicit PHIVOLCS finalized bulletin remarks (`"This is an aftershock of..."`) with Gardner–Knopoff space-time declustering, dashed sequence zones, and Omori decay metrics.
- **Chronic plate & trench movements:** Declustered subsea and crustal recurrence baseline along Philippine EEZ subduction trenches (Philippine, East Luzon, Manila, Negros, Sulu, Cotabato) and GEM active faults, paired with slab depth stratification (`0–300+ km`).
- **Volcano-tectonic swarms:** Events tagged `VOLCANO-TECTONIC` or shallow micro-swarms under active PHIVOLCS volcano cones.

## Stack and layout
- Go 1.26 (`pgx/v5`, `golang.org/x/net/html`, `golang.org/x/text/encoding/charmap`), stdlib HTTP; React 19 + TypeScript `~6.0` (Vite 8) embedded via `web/embed.go` (`cmd/app/web.go`).
- `cmd/app/main.go`: web server (`serve`, default), `scrape` subcommand (all-in-one deployment mode), `healthcheck`, `scraper-healthcheck`, `var version`.
- `cmd/scraper/main.go`: dedicated frontend-free scraper and retention worker binary (`Dockerfile.scraper`), no listening ports, heartbeat file healthcheck.
- `internal/tectonics/`: `tectonics.go` (embedded `data.json` trenches/faults/volcanoes, energy, Gardner–Knopoff windowing, regime classification, sequence summaries).
- `internal/scraper/`: `parser.go` (streaming UTF-8 table parser, backslash URL normalization, Windows-1252 individual bulletin parser, single-bulletin import), `client.go` (embedded `certs/globalsign_r46_ov_2025.pem` intermediate CA, forced-gzip handling, `ETag`/`Last-Modified`, strict PHIVOLCS-origin URL validator), `worker.go` (5-min live poll, incremental writes, URL import queue, selective `M >= 4.6`/`5.2` detail enrichment).
- `internal/store/`: `store.go` (`Store` interface, retention cutoff, 31-day `DashboardFilter`, `AssembleDashboard`), `postgres.go` (`pgxpool`, idempotent schema migration, incremental new/revised diffing), `memory.go` (in-memory fake for tests).
- `internal/server/`: `config.go`, `auth.go` (`LOGIN_PASS` 12h HMAC-signed `HttpOnly` cookie, constant-time SHA-256 compare), `limiter.go` (10 failures / 15 min per client IP), `http.go` (strict CSP `style-src 'self'`, `sameOrigin`, 64 KiB body cap), `server.go` (`/healthz`, `/readyz`, `/api/info`, `/api/login`, `/api/logout`, `/api/dashboard`, `/api/settings/retention`, `/api/imports`, `/api/scrape/trigger`).
- `web/src/`: `theme.ts` (paired cyan hex `DEFAULT_PALETTE` + curated swatches / `#RRGGBB` picker + 4-way mode with `Default` via `/.well-known/theme.json`), `api.ts`, `lib/format.ts` (Mercator projection, 31-day range clamping), `components/Menu.tsx` (with `eq-visualizer v...` footer), `components/SeismicMap.tsx` (4-mode offscreen Gaussian KDE `<canvas>` heatmap + sawtooth subduction trenches + PH EEZ + faults + inspector), `components/TimelineChart.tsx` (daily stacked SVG regime histogram + slab depth profile), `components/AdminModal.tsx` (`LOGIN_PASS` unlock, retention configurator, generic PHIVOLCS URL importer).

## How to build, test, run
- Local CI lint (all jobs in throwaway containers): `./manual_cicd_lint.sh` (mirrors `gitlab-actions` `0f63618`, checking `Dockerfile`, `Dockerfile.scraper`, and `Dockerfile.web`).
- Go checks: `mkdir -p web/dist && touch web/dist/.keep && go vet ./... && go test ./cmd/... ./internal/... && GOARCH=arm64 CGO_ENABLED=0 go build ./cmd/... ./internal/...`.
- Frontend checks: `npm --prefix web ci && npm --prefix web run lint && npm --prefix web run typecheck && npm --prefix web test && npm --prefix web run build`.
- Local Compose stack: `cp .env.example .env` (set `POSTGRES_PASSWORD`, `BASE_URL`, and `LOGIN_PASS`), `docker compose up --build -d` (web on `:8080`, isolated `scraper` + `postgres:18.6-alpine3.24` with no published ports).
- Separate Dockerfile checks: `docker build --check -f Dockerfile.web . && docker build --check -f Dockerfile.scraper .`.

## Deploy target
- Docker / Compose and Kubernetes, multi-arch `linux/amd64` and `linux/arm64`, distroless `gcr.io/distroless/static-debian12:nonroot`.
- Three Dockerfiles: root `Dockerfile` (all-in-one image built/smoke-tested/pushed by GitLab CI `templates/app.yml` to `<dockerhub-user>/eq-visualizer:latest`, running web by default and scraper via `args: ["scrape"]`), `Dockerfile.web` (web only), and `Dockerfile.scraper` (frontend-free scraper only).
- Plain HTTP `:8080` behind an optional reverse proxy (e.g. Traefik in Kubernetes); scraper runs as a separate internal deployment without Ingress or published ports.
- GitLab (`gitlab.com`) source of truth mirrored one-way to the GitHub user from apps.md; `.gitlab-ci.yml` includes `templates/app.yml` with `GO_PREPARE` and `CODE_QUALITY_ESLINT_DIR: web`.

## Conventions
- No user accounts: public map dashboard + optional shared `LOGIN_PASS` cookie auth for mutating settings/imports (same pattern as `jira-workloginator` / `watchlist`).
- Retention defaults to `rolling_days = 365` (1 year) with `preserve_mainshock_anchors = true`; modes: `rolling_days`, `current_year`, `current_month`, `since_date`, `unlimited`.
- Display API (`GET /api/dashboard`) enforces `MaxDisplayDays = 31` (`from`/`to` YYYY-MM-DD in `Asia/Manila`).
- Strict CSP (`style-src 'self'`): zero React inline `style={{...}}` attributes; map uses `<canvas>`, charts use pure `<svg>` presentation attributes.
- Frontend tests use `renderToStaticMarkup` and pure-function Vitest tests (no jsdom).
- Version kept in sync across `cmd/app/main.go`, `Dockerfile`, `Dockerfile.web`, and `CHANGELOG.md`; MIT `LICENSE`; `dockerdesc.md`; README ends with the AI credit line.

## Decisions and rationale
- **Bundled static geospatial data (`152.7 KB` web / `32.9 KB` Go) + custom `<canvas>` KDE engine** over MapLibre GL JS: avoids external tile CDNs, relaxed CSP (`blob:` workers / inline styles), and ~1.1 MB bundle bloat while supporting true 3-channel regime-separated KDE heatmaps and sawtooth subduction trench symbols offline.
- **Embedded GlobalSign GCC R46 OV TLS CA 2025 PEM**: PHIVOLCS nginx omits its intermediate CA; bundling the official intermediate lets strict TLS verification succeed without `InsecureSkipVerify` (optional `PHIVOLCS_EXTRA_CA_FILE` / `PHIVOLCS_TLS_INSECURE` escape hatches retained).
- **Incremental new/revised-only upserts + graceful empty rollover**: PHIVOLCS resets `main.html` at the start of each calendar month; zero-row polls succeed cleanly without deleting prior retained months, and repeat polls skip unchanged rows.
- **Generic PHIVOLCS URL import (`POST /api/imports`)**: accepts any validated `earthquake.phivolcs.dost.gov.ph` monthly table or individual bulletin URL (no hardcoded historical event presets in production UI/config).
- **Cross-cutoff `M >= 5.5` mainshock anchors**: preserves tiny parent anchor rows across retention boundaries so spillover aftershocks at month/year rollovers stay classified as aftershocks instead of plate background.

## Current work
- Main is at `0.1.0` (MR `!1` merged).
- Open MR `!2` (`ai/0.2.0`) adds the paired cyan hex palette, curated swatches + `#RRGGBB` picker, `Default` mode via `/.well-known/theme.json`, `eq-visualizer v0.2.0` in the Menu dropdown, and multi-Dockerfile `manual_cicd_lint.sh`.

## Gotchas
- PHIVOLCS WAF blocks bare `curl/*` User-Agents and `HEAD` requests (`HTTP 403`, signature `110000003`); always use `GET` with an app User-Agent.
- PHIVOLCS serves UTF-8 on monthly tables (`main.html`, `EQLatest-Monthly/...`) with Windows backslash `href` paths, but Windows-1252 (`cp1252`) on individual bulletin pages, and forces `Content-Encoding: gzip` even without `Accept-Encoding`.
- `go test ./...` at the repo root descends into a stray Go package inside `web/node_modules/flatted`; prefer `go test ./cmd/... ./internal/...` when `web/node_modules` is present (CI and `manual_cicd_lint.sh` exclude `node_modules`).
- `docker-compose.yml` requires `POSTGRES_PASSWORD` (no default; CI supplies a placeholder).
- Login lockout (10 failures / 15 min) is keyed on `RemoteAddr` (`X-Forwarded-*` is not trusted), so clients behind a reverse proxy share one bucket.
