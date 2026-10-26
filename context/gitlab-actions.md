# gitlab-actions
_Last checkpoint: 2026-10-25_

## Purpose
Shared GitLab CI library included by the user's other repos (`include: project:`).
How to consume it, the run rules and the GitHub-mirror / sensitive-sync behaviour are
in `plugins/platform-std/standards/gitlab-ci.md`; this file only holds repo specifics.

## Layout
- `jobs/conditions.run.yml`: `.dont_run_when_github_sync[_and_tagged]` rule sets
  (currently identical): skip `[SyncWithGitHub` commits and `ai/` branches; run on any
  other branch and on `latest` / `vX.Y` / `vX.Y.Z` tags (nothing else).
- `jobs/docker.yml`: `.docker_validate_build`, `.docker_validate_compose_file`,
  `.docker_login_{gitlab,dockerhub,ghcr}` (set `IMAGE_NAME` and `TAGS`),
  `.docker_build_container` (buildx amd64+arm64, push), `..._amd64_only`, `.docker_cleanup`.
- `jobs/sync.github.yml`, `jobs/sync.github.remove.sensitive.yml`: alpine + git + rsync.
- `templates/app.yml` (all-in-one for app repos) with `jobs/conditions.app.yml`
  (`.app_on_release`) and `jobs/smoke.yml` (`.docker_smoke_test`); lint rules share one
  `&lint_when` anchor in `jobs/lint.yml` with `LINT_ON_BRANCHES` / `LINT_ON_DEFAULT_BRANCH`.
- `jobs/conditions.merge_request.yml` (`.never_on_github_sync`, `.run_on_merge_request`)
  and `jobs/lint.yml` (`.lint_*`, `.test_*`), used by `templates/lint_{all,infra}.yml`.
- Older files use CRLF line endings; new ones LF. Don't mix within a file.
- `templates/*.yml`: what repos include; each re-includes the `jobs/` it needs.
- Its own `.gitlab-ci.yml` includes `templates/sync_to_github.yml` (it is mirrored too).

## Consumers seen
- App repos (Go + Dockerfile): `sync_to_github` + `build_container_images_dockerhub`.
- `kubernetes-manifests`: `sync_to_github_remove_sensitive` only.
- `agentic-config`: `lint_all` + `sync_to_github`.

## Decisions
- Docker Hub is the usual image target; GitLab registry / GHCR templates are kept for
  future reference (user, 2026-10-25).
- `ai/` branches skip build/sync jobs (merged 2026-10); AI work is built and mirrored
  only after the user merges. Lint templates run on MR pipelines instead (MR !2).
- Release tags are only `latest`, `vX.Y`, `vX.Y.Z` (user, 2026-10-26).
- GitHub is a one-way backup of GitLab; nothing syncs back (user, 2026-10-26).
- Tag pipelines create the tag on the matching GitHub commit and push `refs/tags/<tag>`;
  GitLab commits are never pushed (MR !4, 2026-10-26). Before it, a tag became a GitHub
  branch or wasn't synced at all. Sync rsync uses `--checksum` (same-size edits were
  skipped).
- App repos: lint + basic tests on branch pushes and MRs; default branch and release
  tags only test-build (smoke run), push the image and sync to GitHub (user, 2026-10-26;
  `app.yml`, branch `ai/app-pipeline`). Existing templates unchanged, so current repos
  keep their behaviour until moved to `app.yml`.

## Lint adoption notes (from local runs, 2026-10-25)
User decision: don't add lint to these repos now; recommend it when working in them.
- passman: needs `GO_PREPARE: mkdir -p web/dist && touch web/dist/.keep` (go:embed of
  the Vite build); golangci-lint finds 15 issues (errcheck, staticcheck); hadolint passes.
- docuscrypt: golangci-lint finds 2 errcheck issues.
- kubernetes-manifests (`lint_infra`): kubeconform all valid; yamllint flags duplicate
  keys in `checkmate/checkmate.yml` (missing `---`; fix in kubernetes-manifests MR !1).
  Use `lint_infra`, never `lint_all`; its secret scan needs a `.gitleaks.toml`
  allowlisting `secrets/`, `ssl/` and the other GitLab-only paths.

## Improvement candidates (not done; MR only if the user agrees)
- The two rule sets in `conditions.run.yml` are identical; merge or differentiate.
- `.docker_build_container` runs one full buildx per tag; pass every `-t` to a single build.
- `alpine:latest` in sync jobs is unpinned.
- `.docker_login_gitlab` computes `DATE` but never uses it.
- `.substitute.sh` (in infra repos) echoes every real value into the job log; print
  only a count or the replacement side.
