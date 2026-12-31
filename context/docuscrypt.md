# docuscrypt
_Last checkpoint: 2026-12-31_

## Session summary

Stateless web app for encrypting and decrypting modern Office documents and PDFs. The Go
entry point is main.go, with document handling under internal/ and web assets under app/.
Run ./manual_cicd_lint.sh or use Docker Compose for a smoke run. Test round trips for the
document formats affected by a change.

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
- CI lint locally: `./manual_cicd_lint.sh` (gitlab-ci.md "Local CI lint"; mirrors gitlab-actions `81e7cd1`)
  runs every CI lint/test job plus `docker build --check` and `docker compose config` in throwaway
  containers; `--list`, `--only`, `--skip`. Run before every push; QA runs it first.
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

- Main is at `3.1.1` (includes Appearance panel, browser-saved custom SVG icon, and security updates).
- Open MR `!7` (`ai/3.2.0`) serves `/.well-known/theme.json`, replaces the hue slider with the paired cyan hex palette + curated swatches + `#RRGGBB` picker + `Default` mode, and moves Appearance into an upper-right `Menu` dropdown with `docuscrypt v3.2.0` footer.

## Gotchas
- A `PORT` set in `.env` without a matching port mapping makes the app unreachable under compose.
- `.golangci.yml` (copied from the template) excludes `web`, which doesn't exist here: harmless.
- Debian 12 distroless is LTS-only; `static-debian13` exists (not switched yet).
- PDF passwords with a space, `€`, emoji or bidi-mixed text encrypt fine but can't be decrypted:
  pdfcpu (v0.16.0, R6) PRECIS-checks the password on decrypt only, and `pdfDecrypt` maps that error
  to HTTP 500. Known and documented as a limitation, not fixed (see Decisions).
- The extension check only enforces the family (Office vs PDF): an encrypted `.docx` renamed to
  `.xlsx` decrypts and downloads with the wrong extension. Low priority.
