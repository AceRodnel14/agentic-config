---
trigger: model_decision
description: "Pushing branches to GitLab, bumping versions, updating CHANGELOG.md, creating or updating merge requests, or editing README credits"
---

# Git and merge request delivery

These apply to every AI-assisted change (anything an AI agent helps with), in every repository.
- Never commit or push to `main`/`master`. Every change goes on a branch and lands
  through a GitLab merge request. The user merges; never merge an MR yourself.
- Branch names start with `ai/` (e.g. `ai/healthcheck-endpoint`, `ai/0.1.3`).
  Shared CI skips `ai/` branch pipelines on purpose; MR pipelines still run.
- Every commit message starts with `AI-ed: ` (e.g. `AI-ed: add healthcheck endpoint`).
- Every MR title starts with `AI-ed: `. Open or update the MR with GitLab push options:
  `git push -u origin ai/<topic> -o merge_request.create -o merge_request.target=main -o merge_request.title="AI-ed: <title>"`
- The MR description always has a **Summary** (what changed and why, how it was tested),
  a **Changed files** list (`git diff --name-status origin/main...HEAD`), and says it
  is an AI-assisted change (`ai/` branch, `AI-ed: ` title).
  Push options can't carry newlines, so write it as one line of inline HTML
  (`<h3>`, `<ul><li>`, `<code>`), e.g. `-o merge_request.description="<h3>Summary</h3><ul><li>...</li></ul>"`.
  Every later push to the branch re-sends the updated title and description.

## Versioning and changelog
Applies whenever prompted to push to GitLab and create or update a merge request, in
every repository (except context-only MRs in `agentic-config`, which use `ai/context-*`
and skip versioning and changelog updates).
- **SemVer (`X.Y.Z`) bump rules:**
  - Determine the current released version from the highest `## X.Y.Z` heading in
    `origin/main:CHANGELOG.md` (else the repo's version manifest/file or latest git tag;
    if none exists, start from `0.1.0`).
  - **CI/CD-only changes keep the current version.** This covers changes limited
    to how the project is checked, built, published, deployed, or mirrored. Examples
    include pipeline configuration, merge request reports, and lint-only scripts
    or dependencies. Keep version metadata at the current version and add a
    concise, non-technical bullet under that version in `CHANGELOG.md`. If it
    has no heading yet, use the current version determined above.
  - An MR that also changes the delivered project or a feature of a shared tool
    follows the versioned rules below.
  - **Patch (`X.Y.(Z+1)`):** default for bug fixes, tweaks, refactors, docs, or
    maintenance changes to the project itself.
  - **Minor (`X.(Y+1).0`):** when the MR introduces new features or capabilities.
  - **Major (`(X+1).0.0`):** only when the user explicitly requests a major version
    update or upgrade.
  - When pushing additional commits to an already-open unmerged MR, keep that MR's
    version (promoting patch to minor if new features were added) and update its
    existing `CHANGELOG.md` entry rather than bumping again.
- **Changelog (`CHANGELOG.md`):**
  - Maintain one `## <version> - <YYYY-MM-DD>` section at the top of the root
    `CHANGELOG.md` per versioned MR. Record CI/CD-only changes as bullets under
    the current version heading.
  - Write concise, non-technical (user-facing) bullet points describing what changed
    for the user, avoiding internal code symbols or implementation trivia.
  - Keep the MR title (e.g. `AI-ed: <version> <summary>` or `AI-ed: <summary>` for
    no-bump CI/CD MRs) and MR Summary aligned with the changelog entry.
- **Version metadata:**
  - When the repo version changes, sync existing metadata that tracks it (e.g.
    `plugin.json`, `manifest.json`, `package.json`, `pyproject.toml`,
    `Dockerfile` `ARG VERSION`, `main.go` `var version`).
  - In multi-project repositories whose sub-projects have their own manifests (such as
    Chrome extension `manifest.json` files), maintain the repo-level version in the root
    `CHANGELOG.md` (naming the affected sub-project in each bullet) and also bump the
    changed sub-project's manifest version where applicable.

## Before pushing
Run the repository's `./manual_cicd_lint.sh` where present and fix any failures.
See {{AGY_HOME}}/rules/platform-std-gitlab-ci.md for the local CI procedure and sensitive data rules.

## Repository credits
The project's root `README.md` ends with `---` and an AI credit line. Use
`_Developed with assistance from AI (<model> in <tool>)._` and preserve existing entries
when adding a model or tool. Every repo has a root MIT `LICENSE` with
`Copyright (c) <year> Ace Rodnel Espanola`.
