# subnet-scanner
_Last checkpoint: 2026-12-31_

## Session summary

Self-hosted Go and React subnet scanner. The browser remembers the last scan and the server
uses unprivileged ICMP. Start in cmd/app/, internal/scanner/, internal/server/, and web/.
Run ./manual_cicd_lint.sh. Use a disposable Compose instance to test the scanner, including
the Linux ping-group configuration. The API uses /api/scan and accepts IPv4 subnets of /24
or narrower.

## Purpose
Small self-hosted web app: ping every host of an IPv4 subnet (/24 or narrower) and show
online/offline in a grid (max 25 columns) with a summary count. Stateless; the last scan
lives in the browser's localStorage.

## Stack and layout
Built from agentic-config `templates/app` + `templates/app-web` (no accounts, no backup-all).
- Go 1.26 (`go.mod` module `subnet-scanner`, `go 1.26.0`), `golang.org/x/net` v0.62.0 for ICMP.
- `cmd/app/main.go` (wiring, signal ctx as `BaseContext`, WriteTimeout 60s), `cmd/app/web.go`.
- `internal/server/` - `config.go` (PORT, BASE_URL, LOG_LEVEL, DEFAULT_SUBNET, ICON),
  `server.go` (routes; method-less 405 handlers + `/api/` 404 before the SPA catch-all).
- `internal/scanner/` - `cidr.go` (IPv4 only, `MaxPrefixLen = 24`, drops network/broadcast
  when >2 addresses), `scan.go` (`Pinger` interface, 50 concurrent, address order),
  `icmp.go` (udp4 ping socket per host, 3 probes x 1 s, `listenErr` maps EACCES/EPERM to
  `ErrNotPermitted`).
- `web/` - React + TS (Vite), paired teal hex palette (`DEFAULT_PALETTE`) + curated swatches / custom `#RRGGBB` picker + 4-way mode (`Default` via `/.well-known/theme.json`, `Light`, `Dark`, `Auto`); `src/api.ts`, `src/lastScan.ts`
  (localStorage key `subnet-scanner.last-scan`), `src/App.tsx`, `Menu` with version footer.
- Logo: "IP?" mark (white rounded square, green `#20885a` "IP", red `#dd413a` "?", SVG
  paths only, 24x24 viewBox) in `web/public/favicon.svg` and `web/src/components/Logo.tsx`;
  keep the two path sets identical.
- `manual_cicd_lint.sh` - runs the CI lint/test jobs locally in throwaway containers;
  update it (and its pinned gitlab-actions sha) whenever those CI templates change.

## How to build, test, run
```bash
go vet ./... && go test ./... && golangci-lint run ./...   # needs web/dist (build it or touch web/dist/.keep)
GOARCH=arm64 go build ./...
npm --prefix web ci && npm --prefix web run lint && npm --prefix web run typecheck && npm --prefix web test && npm --prefix web run build
./manual_cicd_lint.sh            # CI lint/test jobs locally
docker compose up --build -d     # http://localhost:8080
```
The `icmpPinger` test pings <address> and skips on permission denied.

## Deploy target
- Docker Hub image `<dockerhub-user>/subnet-scanner` (namespace from apps.md) only, multi-arch, distroless `:nonroot`.
- CI: `.gitlab-ci.yml` includes only gitlab-actions `templates/app.yml` (lint/tests on
  branches and MRs; image + GitHub sync on main and `vX.Y[.Z]` tags).

## Conventions
- API: `GET /api/info` (`base_url`, `default_subnet`, `has_icon`, `version`), `POST /api/scan`
  `{"subnet"}` -> `[{ip, alive}]`; 400 plain text (invalid/IPv6/wider than /24),
  405 wrong method, 503 ICMP not permitted, 500 other ping errors. No `/scan` alias.
- `GET /favicon.ico` serves the `ICON` file (readable by UID 65532), else 404; the UI
  swaps its icon link when `has_icon` is true.
- README is the self-hosting guide; `dockerdesc.md` is the Docker Hub text.

## Decisions and rationale
- Pure-Go ICMP with unprivileged udp4 ping sockets instead of shelling out to `ping`:
  distroless has no ping and nonroot can't use raw sockets even with NET_RAW
  (research/go-icmp-ping-distroless.md). Needs `net.ipv4.ping_group_range` covering
  GID 65532; compose sets `"0 2147483647"`.
- Scan limit /24, IPv4 only (user's choice); a /8 used to hang the old app.
- Compose kept template-minimal: only the sysctl, no cap_drop/read_only (user's choice).
- `.github/workflows/main.yml` (GitHub -> GitLab mirror) kept on purpose (user's choice),
  despite the one-way-sync standard; it skips `[SyncWithGitLab]` commits.
- Images on Docker Hub only (old CI also pushed to GitLab registry and GHCR).

## Current work

- Main is at `0.3.1`.
- Open MR `!5` (`ai/0.4.0`) replaces the hue slider with the paired teal hex palette, curated swatches + `#RRGGBB` picker, `Default` mode via `/.well-known/theme.json`, and the `subnet-scanner v0.4.0` footer in the Menu dropdown.

## Gotchas
- Docker Desktop (WSL/macOS/Windows) NATs containers, so LAN scans are inaccurate; test
  real subnets on a Linux host. Use TEST-NET `<network>` for dead-host tests (~3 s each).
- `network_mode: host` / `hostNetwork` reject net.* sysctls: set it on the host instead.
- Without the sysctl, scans return 503 with a hint (not "all offline"); in Kubernetes set
  `net.ipv4.ping_group_range` in the pod spec (README).
- The logo has fixed colours (no `currentColor`); its white square keeps it readable on the
  teal top bar, where plain green would vanish.
- Local `go test ./...` also lists a Go package inside `web/node_modules` (harmless).
- The git tag `latest` triggers no CI (only `vX.Y`/`vX.Y.Z`).
