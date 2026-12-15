---
description: Prepare the version and changelog, then deliver authorized changes in this agentic-config repo through a GitLab MR.
---

Not for context-only changes (`context/<repo>.md`): those ship as `ai/context-<repo>`
MRs through the platform-std:context-checkpoint skill, with no CHANGELOG entry or version bump.

## Pick the version
1. `git fetch origin --prune`.
2. Released version = the highest `## X.Y.Z` heading in `git show origin/main:CHANGELOG.md`.
   If main has no CHANGELOG yet, treat `0.1.0` as released.
3. Choose the bump per `core/standards/delivery.md`:
   - **CI/CD-only changes:** keep the current version and plugin metadata. Use a
     descriptive `ai/<topic>` branch and record the change under the current
     version in `CHANGELOG.md`.
   - **Patch** (`X.Y.(Z+1)`): default for bug fixes, tweaks, refactors, docs, or maintenance.
   - **Minor** (`X.(Y+1).0`): when the MR adds new features or capabilities.
   - **Major** (`(X+1).0.0`): only when the user explicitly requests a major version update/upgrade.
4. For a versioned MR, check whether `origin/ai/<candidate>` (or the older
   `origin/wip/<candidate>`) exists:
   - already merged into main (`git merge-base --is-ancestor origin/<that branch> origin/main`,
     or main's CHANGELOG already has `## <candidate>`): bump the patch again and repeat;
   - not merged: reuse that branch and version (promoting patch to minor if new features were added, and updating its open MR).

## Record it
- Add concise, non-technical bullets to `CHANGELOG.md`. Use the current
  heading for CI/CD-only changes. Create or extend the proposed version heading
  for a versioned MR.
- For versioned changes, set `version` in every changed plugin's
  `.claude-plugin/plugin.json` to `<version>`. For
  platform-std that is `adapters/claude/source/platform-std/.claude-plugin/plugin.json`
  (the generated copy follows); the mods' manifests are in `adapters/claude/<mod>/`.
- Run `python3 build.py`, commit the generated trees with the change, and check
  `python3 build.py --check` is clean.
- Run `claude plugin validate .` (or `npx -y @anthropic-ai/claude-code plugin validate .`)
  and fix errors.

## Ship it
- Use `ai/<version>` for a versioned MR or `ai/<topic>` for a CI/CD-only MR.
  Create it from `origin/main` or continue the existing MR branch.
- Commit messages start with `AI-ed: `.
- Push and open/update the MR:
  `git push -u origin ai/<branch> -o merge_request.create -o merge_request.target=main -o merge_request.title="AI-ed: <summary>" -o merge_request.description="<html>"`
  Prefix the summary with the version for a versioned MR.
- `<html>` is one line (push options can't contain newlines):
  `<h3>Summary</h3><ul><li>…one per CHANGELOG line…</li></ul><h3>Changed files</h3><ul><li><code>M path</code></li>…</ul>`
  built from this MR's changelog bullets and `git diff --name-status origin/main...HEAD`.
  Re-send it on every push so the MR stays current.
- The Summary ends with `<p>AI-assisted change (ai/ branch, AI-ed: title).</p>`.
- Report the MR URL from the push output. Never merge; the user merges.
- After the MR URL, give the user the post-merge commands in ONE bash block (core.md):
  `git -C <repo> switch main`, `git -C <repo> pull --ff-only`, then by install:
  - Claude Code, directory marketplace (a local clone, the usual setup): nothing more;
    plugins are read from the folder. Say to restart sessions or run `/reload-plugins`.
  - Claude Code, git-sourced marketplace: `claude plugin marketplace update agentic-config`, then
    `claude plugin update <plugin>@agentic-config` per plugin whose version changed (none changed:
    say so, omit those lines); then restart.
  - Kiro, Antigravity, or Codex installed: `<repo>/install.sh kiro`, `<repo>/install.sh antigravity`, `<repo>/install.sh codex`.
  `<repo>` is this checkout. The user runs them after merging; never run them yourself.
