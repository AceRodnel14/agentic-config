# guides
_Last checkpoint: 2026-12-31_

## Session summary

Documentation and configuration examples. The current CI metrics guide is under
`ci_metrics/` and covers GitLab report ingestion, PostgreSQL setup, and a Grafana
dashboard. Review `ci_metrics/README.md` with the numbered SQL scripts and
dashboard JSON. Validate configuration syntax locally and keep every connection
value a placeholder. The proposed pipeline uses shared GitLab lint and GitHub sync.

## Purpose

Document how to collect and browse lint and container scan results from GitLab
merge requests.

## Stack and layout

- `ci_metrics/` (README, SQL scripts, Grafana dashboard JSON, and CLI script for querying active vulnerabilities and code-check findings in list/Markdown/JSON formats).
- `opentofu_aws/` (AWS + OpenTofu setup guide covering CLI-only Admin IAM user / optional AWS SSO, GitLab HTTP state, AWS AI opt-out, and deploying `cold-storage`).

## How to build, test, run

- Run `python3 -m json.tool ci_metrics/ci-metrics-dashboard.json >/dev/null`.
- Use `yamllint -d relaxed .gitlab-ci.yml` for the CI config.
- Exercise SQL changes against disposable PostgreSQL before changing setup instructions.
  Check both a new install and an upgrade that already holds summary rows.

## Deploy target

- GitLab is the documentation source. The pending pipeline uses the shared
  one-way GitHub mirror.
- PostgreSQL and Grafana are operated separately from the documentation repo.

## Conventions

- Keep setup steps in dependency order, including role setup before schema installation.
- Use placeholders for database passwords, endpoints, and local paths.
- Distinguish summary retention from the 14-day lifetime of individual findings.

## Decisions and rationale

- GitLab uploads results through an ingest role. Grafana queries through a separate
  read-only role.
- Applying the findings migration before relying on drill-down preserves behavior
  for dashboards on installations that have collected summary counts.

## Current work

- Main is at `0.3.0` (CI metrics guide + CLI findings query script, and OpenTofu/AWS guide).

## Gotchas

- A working GitHub mirror requires a destination repository and GitLab sync credentials.
- Expired findings stop showing in the dashboard. Scheduled cleanup removes the stored rows.
