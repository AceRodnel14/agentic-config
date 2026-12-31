---
trigger: model_decision
description: "GitLab CI pipelines, manual_cicd_lint.sh, GitHub mirrors, or infra repos with .substitute and .xyz.abc hosts"
---

# GitLab CI, GitHub mirrors and infra repos

## Shared CI repo (`gitlab-actions`)
GitLab is the source of truth. Pipelines come from the shared `gitlab-actions` project in
the same GitLab namespace; a repo's `.gitlab-ci.yml` only includes its templates and
lists the stages (the include replaces the stage list, so declare all of them):
```yaml
include:
  - project: '$CI_PROJECT_NAMESPACE/gitlab-actions'
    file: 'templates/app.yml'
```
That is the whole file for a containerized app repo (`app.yml` declares its own stages
and `workflow:`, so include nothing else). Other repos combine single-purpose templates:
```yaml
include:
  - project: '$CI_PROJECT_NAMESPACE/gitlab-actions'
    file: 'templates/lint_all.yml'
  - project: '$CI_PROJECT_NAMESPACE/gitlab-actions'
    file: 'templates/build_container_images_dockerhub.yml'
  - project: '$CI_PROJECT_NAMESPACE/gitlab-actions'
    file: 'templates/sync_to_github.yml'
stages: [validate, build, sync, cleanup]
```
- All CI logic lives in `gitlab-actions`: `jobs/` holds hidden jobs (`.name`) that
  templates combine with `extends`; `templates/` holds what repos include. New jobs,
  linters or rules go there (via its own MR), never as one-off jobs in a repo.
- Images: `build_container_images_dockerhub` is the default (multi-arch to Docker Hub).
  `_all`, `_no_gitlab` (GitLab registry, GHCR) are kept for future use; `*_amd64` only
  for amd64-only images. Root `Dockerfile` builds `<ns>/<repo>`; any root
  `Dockerfile.<suffix>` builds `<ns>/<repo>-<suffix>` (lowercased, e.g. `Dockerfile.web`
  → `<ns>/eq-visualizer-web`), supporting all-in-one, multi-container, or both together.
  Build stages: `docker build --check` (every root Dockerfile), `docker compose config`,
  `test_build` smoke run (every root Dockerfile), buildx push, and optional `dockerdesc.md` /
  `dockerdesc.<suffix>.md` descriptions. MR Trivy scanning (`mr_container_scan.yml`) also
  discovers and scans all root `Dockerfile` and `Dockerfile.*` images.
- Lint: `lint_all` for app repos, `lint_infra` (no secret scan) for infra repos. Jobs
  run on MR pipelines and the default branch, each only if matching files exist:
  ruff + pytest, golangci-lint + go test, npm lint/typecheck/test/build, hadolint,
  shellcheck, yamllint, kubeconform (infra), OpenTofu fmt/validate, gitleaks, Claude
  plugin validate. Knobs: `RUFF_FORMAT`, `GO_PREPARE`, `HADOLINT_THRESHOLD`,
  `KUBECONFORM_IGNORE`. Make code pass them locally before pushing.
- If the repo lacks the applicable lint template, recommend it and say what would
  fail today. Ask before adding the template.
- Local CI lint: every app repo has an executable `manual_cicd_lint.sh` at its root (from
  `templates/app/`). It runs the lint/test jobs `templates/app.yml` includes, plus
  `docker build --check` and `docker compose config`, each in a throwaway container with the
  exact CI image and script, on the files a CI checkout would see (`git ls-files -co
  --exclude-standard`, uncommitted work included), reading the repo's `.gitlab-ci.yml` knobs.
  Files are piped in, never mounted, and nothing is cached; the docker build/compose checks
  use the host docker on a temporary copy, removed on exit. It leaves nothing behind. `--list`, `--only`, `--skip`;
  exit 1 when a job fails. Run it before every push to an MR; a failure is fixed, never
  skipped. Its header names the gitlab-actions commit it mirrors: a change to gitlab-actions
  `jobs/lint.yml` or `templates/app.yml` comes with an update of the template here, and each
  repo's copy is refreshed the next time that repo is worked on.
- gitleaks loads a repo `.gitleaks.toml` (extend defaults, allowlist paths); without
  one it skips only `.substitute`. `lint_infra` scans only when the repo has that file,
  allowlisting its GitLab-only paths (`secrets/`, `ssl/`, ...). Never allowlist all
  dotfiles: `.env`-style files are where leaks happen.
- `app.yml` flow: pushes to branches (not `ai/*`, not ones with an open MR) and MR
  pipelines run lint + tests (`LINT_ON_BRANCHES=true`); MRs targeting the default branch
  automatically include lint/Code Quality reports (`mr_code_quality.yml`), advisory Trivy
  container vulnerability scans (`mr_container_scan.yml`), and PostgreSQL scan metrics
  publishing (`mr_scan_metrics.yml`; set `CODE_QUALITY_ESLINT_DIR` for ESLint Code Quality).
  The default branch and release
  tags skip lint (`LINT_ON_DEFAULT_BRANCH=false`) and run `docker build --check`,
  `docker compose config`, `test_build` (native build, start the container, wait for
  its `HEALTHCHECK`; knobs `SMOKE_RUN=false`, `SMOKE_RUN_ARGS`, `SMOKE_TIMEOUT`), then
  the Docker Hub push, GitHub sync and cleanup. No branch images, no branch mirroring.
- Separate-template flow: `lint_all.yml` runs lint/tests on the MR and default branch and
  automatically includes MR lint reports (`mr_lint_reports.yml`) and scan metrics publishing
  (`mr_scan_metrics.yml`); repos that combine `lint_all.yml` with a standalone container
  build template can also include `mr_container_scan.yml`. After merge, the default
  branch runs lint again, then build/push (Docker Hub) and the GitHub sync.
- A repo with only build/sync templates gets MR pipelines with 0 jobs, which GitLab
  shows as failed "yaml invalid". Including a lint template fixes it. An include of a
  template that isn't on gitlab-actions `main` yet fails the same way until it merges.
- Declare `stages:` in the repo's own file whenever it includes more than one
  template: the last included `stages:` otherwise replaces the others.
- Sync: `sync_to_github`, `sync_to_github_remove_sensitive` (stages sync, cleanup).
- Branch pipelines tag images `<branch>` (plus `<branch>-<yymmddHHMMSS>` on Docker Hub
  and GHCR); tags `vX.Y` or `vX.Y.Z` push that tag. Compose files and docs use `latest`
  by default; the default branch is to push `latest`, `main` and `main-<yymmddHHMMSS>`
  (planned gitlab-actions change, not there yet).
- Run rules (`jobs/conditions.run.yml`): never for `[SyncWithGitHub` commits (prevents
  a GitLab↔GitHub loop) or `ai/` branches; otherwise any branch and the
  release tags `vX.Y`, `vX.Y.Z` (e.g. `v0.1`, `v0.1.0`). Other tags run nothing;
  use only these when tagging a release.
  Build and sync jobs therefore don't run for AI work until it is merged; the lint
  templates (`jobs/conditions.merge_request.yml`) cover the MR.
- Runner tags: `docker` (container jobs, set an `image:`) and `shell` (host Docker:
  builds, `docker system prune` cleanup).
- CI variables live in GitLab, never in the repo: `GITHUB_USERNAME`, `GITHUB_EMAIL`,
  `GITHUB_TOKEN`, `GITHUB_SPACE`, `DOCKERHUB_USER`, `DOCKERHUB_TOKEN`.

## GitHub mirrors
All repos are private GitLab projects; GitLab is where work happens. GitHub holds a
backup copy only: never open MRs, issues or changes there. Every repo is mirrored to `github.com/$GITHUB_SPACE/<project>` by the sync job: clone
both sides, `rsync --checksum --delete` GitLab over GitHub (minus `.git`), commit
`[SyncWithGitLab <sha>] <subject>`, push the same branch. The GitHub repo must exist
first. GitHub copies are public clones: nothing sensitive may reach them.
Sync is one-way: GitLab is the source of truth, GitHub only a backup; nothing syncs
back. GitHub commits differ from GitLab's, so a tag is never pushed as-is: the job tags
the GitHub commit synced from the tagged commit (else a detached commit with its files)
and pushes `refs/tags/<tag>`; GitLab commits never reach GitHub.

## Infra repos (sensitive data stays in GitLab)
Repos that configure real infrastructure (manifests, IaC, host configs) use
`sync_to_github_remove_sensitive`. GitLab keeps the real values; the mirror gets a
scrubbed copy. Files involved, all at the repo root:
- `.gitignore` (used in GitLab): ignore dotfiles except `.gitignore`, `.gitlab-ci.yml`,
  `.substitute`, `.substitute.sh`.
- `gitignore` (no dot; becomes `.gitignore` on the GitHub side): ignores dotfiles (so
  `.substitute` never leaves GitLab) plus sensitive paths such as `secrets/`, `ssl/`
  and generated configs.
- `.substitute`: the real→fake mapping. **Only the user writes it.**
- `.substitute.sh`: POSIX sh, run by the sync job in the GitHub working copy after the
  rsync; for each mapping it `sed`-replaces the real value in every text file.

### `.substitute` is off-limits to AI agents
Never read, print, copy, save or set its values: not in code, context files, memory,
MR descriptions or chat. The guard denies touching the file by name; it can't see
recursive searches, so exclude it from them (`grep -r --exclude=.substitute`, `rg -g '!.substitute'`). When a change introduces
something sensitive (password, token, IP, hostname, path), tell the user which kind of
value needs a mapping, and leave the file to them, or put the file under a path
`gitignore` excludes.

### Sensitive values in a change (agents)
- Passwords, tokens, keys: prefer a Secret under a GitLab-only path (`secrets/`, listed in
  `gitignore`) referenced with `secretKeyRef`/`secretRef`. If the repo's pattern for that
  app is an inline value, keep it, and tell the user which kind of value needs a mapping.
- Internal hosts use `<app>.xyz.abc` (already mapped). New IPs, usernames, emails or
  external hostnames: name the kind for the user, never the value.
- Never put real values in reports, MR descriptions, commit messages or chat.

### Mirror preview (check what GitHub would get, without seeing any mapping)
Run in a fresh scratch folder, the script's output discarded (it echoes every mapping):
```bash
S=<scratch>/mirror-preview; mkdir "$S"
git -C <repo> archive HEAD | tar -x -C "$S"   # or rsync -a --exclude=.git <repo>/ "$S"/ for uncommitted work
cd "$S" && git init -q && mv -f gitignore .gitignore && ./.substitute.sh >/dev/null 2>&1
git add -A && git ls-files | wc -l
git grep -l -I -E '\.xyz.abc\b'               # plus each new value the change added
```
- Report file names and counts only, never matching lines. Any hit = a missing mapping
  or a file that belongs under an ignored path: tell the user.
- Check that no dotfile other than `.gitignore`/`.gitlab-ci.yml` and nothing under
  `secrets/` or `ssl/` is in `git ls-files`.
- Delete the preview folder when done (it holds real values).

### Guide for the user (creating or extending `.substitute`)
Based on how `.substitute.sh` parses it:
- One mapping per line: `<real value>:<replacement>`. Split on the **first** `:`, so
  the real value can't contain `:` (the replacement can). The real value also can't
  contain `/` (it's the unescaped `sed` delimiter).
- Lines starting with `#` and empty lines are skipped.
- Mappings run top to bottom over the result of the previous ones: put specific values
  (passwords, full hostnames, full IPs) before broad ones (subnet prefixes, the
  internal domain suffix), or a broad match will break the specific one.
- Replacements must not look real and must not contain an earlier real value.
- Copy `.substitute.sh` and the two ignore files from an existing infra repo, add
  `.substitute`, and include `templates/sync_to_github_remove_sensitive.yml`.
- Test before pushing: copy the repo without `.git` to a scratch folder, run
  `./.substitute.sh` there, then grep the copy for anything real.
- `.substitute.sh` echoes each `real -> replacement` pair, so values appear in the
  (private) GitLab job log.

## Internal domain
Internal services use the `.xyz.abc` suffix (resolvable only by the user's own DNS),
e.g. `<app>.xyz.abc`. Use it for hosts and ingress rules; it is replaced on mirrors.
