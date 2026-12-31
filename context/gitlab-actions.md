# gitlab-actions
_Last checkpoint: 2026-12-31_

## Session summary

Shared GitLab pipeline library. jobs/ defines reusable jobs and templates/ supplies consumer
entry points. Check jobs, rules, stages, and nested includes together. Consumer projects opt
into Code Quality, Trivy image reports, and PostgreSQL metrics independently. Preserve
GitLab as the source of truth for one-way mirrors and use the sensitive-sync template where
required.

## Purpose
Shared GitLab CI library included by the user's other repos (`include: project:`).
How to consume it, the run rules and the GitHub-mirror / sensitive-sync behaviour are
in `core/standards/gitlab-ci.md`; this file only holds repo specifics.

## Stack and layout
- `jobs/conditions.run.yml`: `.dont_run_when_github_sync[_and_tagged]` rule sets
  (currently identical): skip `[SyncWithGitHub` commits and `ai/` branches; run on any
  other branch and on `latest` / `vX.Y` / `vX.Y.Z` tags (nothing else).
- `jobs/docker.yml`: `.docker_validate_build` (`docker build --check -f "$df" .` for root `Dockerfile` and every root `Dockerfile.*`), `.docker_validate_compose_file`,
  `.docker_login_{gitlab,dockerhub,ghcr}` (set `IMAGE_NAME` and `TAGS`),
  `.docker_build_container` (buildx amd64+arm64, single multi-tag push per Dockerfile), `..._amd64_only`, `.dockerhub_description` (`dockerdesc.md` + optional `dockerdesc.<suffix>.md`), `.docker_cleanup`.
- `jobs/mr_container_scan.yml`: triggers on `Dockerfile` or `Dockerfile.*`, scans every discovered root image with Trivy, and merges findings into `.ci-reports/container/trivy.json` and `trivy.html`.
- `jobs/sync.github.yml`, `jobs/sync.github.remove.sensitive.yml`: alpine + git + rsync.
- `templates/app.yml` (all-in-one for app repos) with `jobs/conditions.app.yml`
  (`.app_on_release`) and `jobs/smoke.yml` (`.docker_smoke_test`); lint rules share one
  `&lint_when` anchor in `jobs/lint.yml` with `LINT_ON_BRANCHES` / `LINT_ON_DEFAULT_BRANCH`.
- `jobs/conditions.merge_request.yml` (`.never_on_github_sync`, `.run_on_merge_request`)
  and `jobs/lint.yml` (`.lint_*`, `.test_*`), used by `templates/lint_{all,infra}.yml`.
- Older files use CRLF line endings; new ones LF. Don't mix within a file.
- `templates/*.yml`: what repos include; each re-includes the `jobs/` it needs.
- Its own `.gitlab-ci.yml` includes `templates/sync_to_github.yml` (it is mirrored too).

### Consumers
- App repos with a root Dockerfile generally use `templates/app.yml`.
- Kubernetes Manifests uses the sensitive-sync template on main. Its local CI adds `templates/lint_infra.yml`.
- Agentic Config uses `templates/lint_all.yml` and the sensitive-sync template.
- Reporting entry points are `templates/mr_lint_reports.yml`, `templates/mr_code_quality.yml`,
  `templates/mr_container_scan.yml`, and `templates/mr_scan_metrics.yml`. Reindex is the pilot.

## How to build, test, run

- Validate changed YAML and job scripts locally. Use the GitLab CI Lint API when the token allows it.
- Check consumer includes from the consumer's project. For an MR job, verify its pipeline source and target rules as well as the YAML.

## Deploy target

- GitLab serves reusable templates to consumers. This repository also mirrors to GitHub.

## Conventions

- Hidden job definitions live in jobs/. Templates assemble them into named jobs.
- Keep PostgreSQL result ingestion advisory and document database schema prerequisites in Guides.

## Decisions and rationale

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

## Current work

- Main is at `0.7.0` (bundled MR reports, Code Quality, Trivy container scan, and PostgreSQL scan metrics in `app.yml` and `lint_all.yml`).
- Open MR `!16` (`ai/0.8.0`) adds automatic multi-container `Dockerfile.<suffix>` → `<ns>/<repo>-<suffix>` discovery across validation, smoke testing, image publishing, MR Trivy scanning, and Docker Hub descriptions (`dockerdesc.<suffix>.md`).

## Gotchas

- The two rule sets in `conditions.run.yml` are identical.
- `alpine:latest` in sync jobs is unpinned.
- `.docker_login_gitlab` computes `DATE` but never uses it.
- Infra mirror logs can include private replacement mappings. Keep those logs private.
