# reindex
_Last checkpoint: 2026-12-15_

## Session summary

Self-hosted media archive catalog with a Go server, embedded React/Vite UI, and
PostgreSQL. Start in `cmd/app/`, `internal/server/`, `internal/store/`, and `web/`.
Run `./manual_cicd_lint.sh` and use a disposable Compose stack for database or
backup checks. Reindex is the pilot for the shared GitLab Code Quality, Trivy,
and PostgreSQL metrics jobs. The released version is 0.1.0.

## Purpose

Catalog media across storage drives, suggest archive paths, and track groups,
artists, dates, and potential duplicate entries.

## Stack and layout

- `cmd/app/` starts the application. `internal/server/` contains HTTP routes,
  authentication, configuration, and export handlers.
- `internal/store/` handles PostgreSQL and the versioned backup format.
- `web/` is the React/Vite frontend. Go embeds its production build.

## How to build, test, run

- Run `./manual_cicd_lint.sh` for lint, tests, and container configuration checks.
- For manual development, run `npm --prefix web ci` and
  `npm --prefix web run build` before `go test ./cmd/... ./internal/...`.
- Use `docker compose up --build` with a disposable project and PostgreSQL
  volume when exercising restore or migrations.

## Deploy target

- Self-hosted Docker or Compose on amd64 and arm64, with PostgreSQL for storage.
  The shared app pipeline builds and publishes runtime images after merge.

## Conventions

- Keep backup imports compatible with older exported data and apply restores atomically.
- Preserve the distinction between editable suggested paths and exact-location duplicate checks.
- Keep scan reports and uploads advisory as configured by the shared templates.

## Decisions and rationale

- `/healthz` reports process liveness. `/readyz` reflects PostgreSQL availability.
- Native GitLab Code Quality combines Go and ESLint reports. The optional
  `code_quality_baseline` pipeline input produces comparison data on the default branch.
- The CI metrics setup and dashboard live in the Guides repository.

## Current work

- MR !3 is open. Its successful pilot pipeline produced native Code Quality
  reports, a Trivy report, and PostgreSQL results.
- The local changelog records this CI-only update under the released 0.1.0 heading.

## Gotchas

- Go lint and tests need the embedded `web/dist` directory. CI creates a stub with
  `GO_PREPARE` when it runs without a frontend build.
- Backup schema versions and application release versions serve different purposes.
