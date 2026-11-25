---
trigger: glob
globs: "**/*.py, **/pyproject.toml, **/uv.lock"
---

# Python standards

- Manage projects and dependencies with `uv` (`pyproject.toml` + `uv.lock`).
  Single-file scripts may use inline script metadata and `uv run`.
- Lint and format with `ruff` (`uv run ruff check .` and `uv run ruff format --check .`).
- Type hints on public functions; `argparse` for CLIs; `logging`, not `print`, for diagnostics.
- Scripts must be safe to re-run (idempotent) and exit non-zero on failure, so cron,
  systemd timers and CI can rely on them.
- Tests with `pytest` under `tests/`; at least a smoke test per script or module.
- Keep `tests/` and dev dependencies out of images: copy only the package and
  install with `uv sync --no-dev --frozen`.
