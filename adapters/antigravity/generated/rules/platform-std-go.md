---
trigger: glob
globs: "**/*.go, **/go.mod, **/go.sum"
---

# Go standards

- Layout depends on the app; for services default to `cmd/<app>/main.go` + `internal/`.
- Prefer the standard library (`net/http`, `log/slog`, `context`) and the repo's existing
  patterns over new dependencies. Pick routers/DB libraries per project and note why.
- Config from environment variables; document each one in the README and `.env.example`.
- Handle `SIGTERM` for graceful shutdown; expose `/healthz` (liveness) and `/readyz` (readiness).
- Tests: `go test ./...` must pass; add table-driven unit tests or an HTTP smoke test
  for every change. `go vet ./...` clean. `_test.go` files never reach the binary.
- Build static binaries (`CGO_ENABLED=0`) unless a dependency needs cgo; say so if it does.
- Cross-compile check: `GOARCH=arm64 go build ./...` must succeed.
- Dev databases: run them in Docker via the repo's `docker-compose.yml`, never against
  shared or production data.
