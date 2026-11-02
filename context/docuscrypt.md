# docuscrypt
_Last checkpoint: 2026-11-02_

## Purpose
DocusCrypt: small stateless web app that encrypts and decrypts password-protected documents:
modern Office files (`.docx`, `.xlsx`, `.pptx`, AES-256 Agile) and PDFs (AES-256 R6). Upload,
enter or generate a password, download the result. Legacy `.doc/.xls/.ppt` unsupported.

## Stack and layout
- Go 1.26 single static binary (v2 rewrite from Python v1), stdlib HTTP, UI embedded from `app/`
  (`templates/index.html`, `static/`; `static/favicon.svg` is the logo, tab favicon only).
- `main.go`: routes (`routes()`), `PORT` handling (`listenPort()`), `healthcheck` subcommand,
  graceful SIGTERM (20s drain). `main_test.go`: probes, PORT parsing, healthcheck,
  favicon (`TestFavicon`).
- `internal/docs/` (`docs.go` content sniffing + routing, `office.go` spine + mscfb, `pdf.go`
  pdfcpu), `internal/passwords/` (crypto/rand generator).

## How to build, test, run
- Run: `docker compose up -d` (no `.env` needed; optional for `APP_PORT`/`IMAGE`); open :8080.
- Test in Docker, not host builds (user decision 2026-11-01; the app ships on Docker/k8s).
- Dev: `docker compose up --build`; `go test ./...`; `go run .` (:8080, `PORT` to change).
- Checks: `go vet ./...`, `golangci-lint run` (template `.golangci.yml`), `GOARCH=arm64 CGO_ENABLED=0 go build ./...`,
  `hadolint Dockerfile`, `docker build --check .`, `docker compose config -q`.

## Deploy target
Docker / Compose, multi-arch amd64/arm64, apps.md image `<hub-user>/docuscrypt` (default tag
`latest`; `vX.Y` / `vX.Y.Z` to pin). Plain HTTP :8080, no TLS or login (trusted network; reverse
proxy for HTTPS). Planned: Kubernetes with the Traefik + KEDA scale-to-zero template, no PVC
(separate follow-up). GitLab repo on gitlab.com mirrored to the GitHub user from apps.md;
CI = gitlab-actions `templates/app.yml` (from 3.0.0; before: build + sync templates only).

## Conventions
- Env: `PORT` (default 8080, validated 1-65535, bad value exits 1); compose knobs `IMAGE`,
  `APP_BIND`, `APP_PORT`. Keep `PORT=8080` under compose (mapping targets container 8080).
- Runtime distroless `static-debian12:nonroot` (rolling tag), build `golang:1.26-alpine3.24`;
  `HEALTHCHECK CMD ["/docuscrypt","healthcheck"]`.
- `/healthz` liveness, `/readyz` readiness (no dependencies, same handler).
- MIT `LICENSE`; README ends with the AI note (names every model used: Opus 5.5, Sonnet 5.5); `CHANGELOG.md`; version bumped in main.go
  `var version` and Dockerfile `ARG VERSION` together.

## Decisions and rationale
- Logo = SVG favicon only (user scope 2026-11-02): no PNG/ICO fallback, apple-touch-icon,
  manifest or header logo without the user's yes; `/favicon.ico` 404s, harmless.
- Stateless: files processed in memory per request; temp spill of large uploads deleted after the
  response; no volume, nothing to back up; no `read_only` in compose because of that spill.
- Engine chosen by file contents (PDF header -> pdfcpu; ZIP/OLE -> spine), extension must agree.
- PDF: one password used as both open and permissions password. Office Agile integrity enforced.
- Port moved 8000 -> 8080 (user decision, 3.0.0) to match the other apps; README and dockerdesc
  tell upgraders to map `-p 8000:8080` / `APP_PORT=8000`.
- Passwords: only US-English keyboard letters, digits and symbols, no spaces, for all file types
  (user decision 2026-11-01; target is a basic machine without extra fonts). Docs-only limitation
  (README Usage guide step 3, CHANGELOG 3.0.0, dockerdesc); no validation in code or UI yet, and
  adding one is a feature that needs the user's yes. The generator (A-Za-z0-9 + `!@#$%^&*()-_=+`)
  always stays inside the set.

## Current work
- MR !2 (`ai/3.0.0`, replaces the closed !1): major release 3.0.0: compose, Self-hosting README,
  dockerdesc.md, `.env.example`, PORT/readyz/healthcheck, app.yml CI, `.golangci.yml`, pinning,
  version in the binary (`var version` in main.go, Dockerfile `ARG VERSION` -> `-X main.version`),
  new CHANGELOG. QA passed (PDF + docx round trips). Regression 2026-11-01 (pdf, docx, xlsx
  samples; pptx untested): all round trips, wrong-password, tamper and mismatch cases pass.
  `a815f45` adds the password-character limitation docs. `f3a62b2` adds the logo: SVG favicon
  (glitch "slice shift" document, blue `#0065D9` with red/cyan split), linked from `index.html`,
  `TestFavicon`, CHANGELOG 3.0.0 line; `53a648b` README AI note adds Sonnet 5.5. Reviewed, QA
  functional check passed; user declined a regression run for it.
  Merge after the gitlab-actions change that pushes `latest` (no Postgres, so gitlab-actions !7
  doesn't gate it); then tag `v3.0` / `v3.0.0`.
- Tags so far: `v1`, `v1.20260916`, `v2`, `v2.0`, `v2.20261003` (old date-based scheme, ends with
  3.0.0; Docker Hub also has `main`, `main-<ts>`).

## Gotchas
- A `PORT` set in `.env` without a matching port mapping makes the app unreachable under compose.
- `.golangci.yml` (copied from the template) excludes `web`, which doesn't exist here: harmless.
- Debian 12 distroless is LTS-only; `static-debian13` exists (not switched yet).
- PDF passwords with a space, `€`, emoji or bidi-mixed text encrypt fine but can't be decrypted:
  pdfcpu (v0.16.0, R6) PRECIS-checks the password on decrypt only, and `pdfDecrypt` maps that error
  to HTTP 500. Known and documented as a limitation, not fixed (see Decisions).
- The extension check only enforces the family (Office vs PDF): an encrypted `.docx` renamed to
  `.xlsx` decrypts and downloads with the wrong extension. Low priority.
