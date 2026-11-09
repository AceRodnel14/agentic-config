# watchlist
_Last checkpoint: 2026-11-09_

## Purpose
Small web app that keeps a list of saved shows and whether they were watched. Entry fields:
title (unique, case ignored), link, location/description, cover image URL, watched flag,
createdAt/updatedAt. UI: add, edit, delete, toggle watched, sort (title/location/watched,
asc/desc, default newest first, case-insensitive), title search, All/Watched/Unwatched filter,
CSV export and import (old json2csv format accepted; result shows imported/skipped/invalid).
No users; one optional shared password (`LOGIN_PASS`).

## Stack and layout
- 3.0.0 rewrite (MR !1): Go 1.26 stdlib HTTP + React/TS (Vite) UI built to `web/dist` and
  embedded (`web/embed.go`, `cmd/app/web.go`). Replaced Node/Express + mongoose (2.x, `server.js`).
- `cmd/app/main.go`: server, `healthcheck` subcommand, `var version`.
- `internal/server/`: routes (`server.go`), watchlist handlers (`watchlist.go`), CSV (`csv.go`),
  auth/session/limiter from jira-workloginator, security headers (`http.go`).
- `internal/store/`: `store.go` (types, validation, `Store` interface used by the fake in tests),
  `mongo.go` (mongo-driver/v2 v2.10.0; the only backend).
- `web/src/`: `api.ts` (typed client), `components/Watchlist.tsx`, `ItemForm.tsx`, `ItemRow.tsx`,
  plus template parts (Appearance, Login, Menu, Logo, `theme.ts` with `DEFAULT_HUE` 215 from the logo).
- One `docker-compose.yml`: app only, MongoDB is external (user decision).

## How to build, test, run
- Run: `cp .env.example .env`, set `MONGO_URI` (and `LOGIN_PASS` when shared), `docker compose up -d`.
- Go tests: `go test ./cmd/... ./internal/...` (not `./...`: `web/node_modules` contains a stray Go
  package). Go needs `web/dist` (`npm --prefix web run build` or empty `web/dist/.keep`).
- Mongo store tests run only with `TEST_MONGO_URI`; test on `mongo:4.4` (the user's server version)
  in a throwaway container.
- Web: `npm --prefix web ci`, then `lint`, `typecheck`, `test`, `build`; dev `npm --prefix web run dev`
  (:5173 proxied to :8080). Component tests use `renderToStaticMarkup` (no jsdom, like the template).
- All CI jobs locally: `./manual_cicd_lint.sh`.

## Deploy target
Docker / Compose, multi-arch amd64/arm64, image `eacer/watchlist` (default `latest`; `vX.Y` /
`vX.Y.Z` to pin). Plain HTTP :8080 behind an optional reverse proxy. Connects to an existing
MongoDB 4.4 server via `MONGO_URI`. GitLab repo on gitlab.com mirrored to the GitHub user from
apps.md; CI = gitlab-actions `templates/app.yml` with `GO_PREPARE` creating `web/dist/.keep`.
Also deployed through the user's kubernetes-manifests repo: never read or touch that repo
unless the user explicitly asks.

## Conventions
- Env: `PORT` (8080), `BASE_URL`, `LOG_LEVEL`, `LOGIN_PASS`, `MONGO_URI`; compose knobs `IMAGE`,
  `APP_BIND`, `APP_PORT`. No volume, no `/data`: the app is stateless.
- Images: `node:24.22-alpine3.24`, `golang:1.26-alpine3.24`, `distroless/static-debian12:nonroot`.
- Version in `cmd/app/main.go var version` and Dockerfile `ARG VERSION` together; CHANGELOG.md;
  README ends with the AI note; `dockerdesc.md`; MIT LICENSE.
- MongoDB follows the apps.md "MongoDB" section (agentic-config MR !45).

## Decisions and rationale
- MongoDB only, no JSON/local file store: the user already runs MongoDB servers.
- Reads the 2.x data in place: collection `watches`, mongoose doc shape, db from the URI path
  (default `test`, as mongoose used). `__v` ignored on read and never written; timestamps set in code.
- Unique titles ignore case: new `title_ci` index (collation en, strength 2) next to the old
  `title_1`, which is never dropped (keeps rollback to 2.x safe). If `title_ci` can't build because of
  case clashes, the app logs an ERROR naming them and keeps serving with exact-match uniqueness.
  The same collation is used on every explicit sort (title, location, watched; not the default newest-first).
- App never exits when MongoDB is down or `MONGO_URI` is empty: `/readyz` and `/api` answer 503.
- Accepted 3.0.0 behaviour changes: port 3000 to 8080; 201/409/204/404/400 status codes; `id`
  instead of `_id`; link/image must be http(s); titles trimmed; import counts; import max 5 MiB
  and 10,000 rows (bigger file rejected whole). POST honours optional `watched`, like 2.x.
- No CSV formula escaping on export (round-trips unchanged).
- No migration script: a read-only mongosh pre-check for case clashes is in the README upgrade section.

## Current work
- MR !1 (`ai/3.0.0`): 3.0.0 rewrite, 2 commits (c9559cf, a72ccb0). Review clean; functional check
  passed (browser, mongo:4.4, 2.2 MB import on a read-only rootfs); full regression passed (amd64
  102/102 on mongo 4.4 and 8.0, arm64 under QEMU, rollback to 2.x on the same DB works). README has
  the read-only case-clash pre-check. Open: the user merges !1, then tags `v3.0` and `v3.0.0`.
- agentic-config MR !45: MongoDB standards (apps.md), waiting for the user to merge.

## Gotchas
- MongoDB 5+ needs AVX (x86_64) or ARMv8.2-A (arm64): no Raspberry Pi 4 or older for the database;
  Linux kernels 6.19 to 7.0.13 crash MongoDB.
- The driver's `x/` packages (`connstring`, `topology.ServerSelectionError`) are used: re-check on driver bumps.
- First load with MongoDB down shows a spinner ~5 s (server-selection timeout) before the 503 message.
- All rows render at once (no pagination); fine at a few thousand rows.
- The CSP allows external `http:`/`https:` images for covers; `style-src 'self'` blocks inline styles.
- Log out clears only that browser's session cookie (signed, 12 h); change `LOGIN_PASS` and restart
  to end every session.
- The login lock (10 failures, 15 min) is per client address: behind a reverse proxy all users share it.
