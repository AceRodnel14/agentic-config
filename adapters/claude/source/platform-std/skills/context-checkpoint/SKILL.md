---
description: Save a flattened snapshot of the current project's context (purpose, architecture, conventions, decisions, current work) to the central agentic-config repo as a GitLab MR, so new sessions start from it. Use only after the user agrees to save it - when offered at the context threshold - or when they ask to save or flatten project context.
---

Project context lives in agentic-config at `context/<repo-name>.md`. SessionStart
loads its summary and a pointer to the full note. `<repo-name>` is the basename of
`git rev-parse --show-toplevel`.
`R` is `${user_config.context_repo_path}` written as an absolute path (expand `~`
yourself; the guard reads paths literally). If `R` doesn't exist, say so and stop.

## Who does what
The main session writes, checks and ships the draft when the user approves or requests
the save. Confirm which repos are included if the request covers several. If the user
requests delegation, pass the repo names and draft paths to the reviewer for the
public-safety check and authorized MR delivery. One save is one MR.

## Draft
Start from the current file, `git -C R show origin/main:context/<repo-name>.md`, and merge:
keep facts that are still true, fix stale ones, drop finished work. Stay under ~150 lines.
Use exactly these sections:

```
# <repo-name>
_Last checkpoint: <YYYY-MM-DD>_

## Session summary
## Purpose
## Stack and layout        (languages, frameworks, key dirs, entry points)
## How to build, test, run  (exact commands)
## Deploy target            (bare metal / Docker / k8s / LXC, environments)
## Conventions
## Decisions and rationale
## Current work             (goal, status, next steps, open questions)
## Gotchas
```

Rules:
- Keep the session summary to roughly 150 words. Include purpose, entry points,
  verification commands, and critical project constraints. Keep past work and
  task-specific details in the relevant sections below.
- agentic-config is mirrored to GitHub, so write as if the file were public:
  - no passwords, usernames, secrets, tokens, IPs or account IDs, and none of the user's
    own domains or hostnames, public or private (vendor names like `gitlab.com` are fine);
  - this includes the GitHub user named in apps.md: write "the GitHub user from apps.md";
  - never read `.substitute` or copy any of its values;
  - name a sensitive value only by its kind or a placeholder (`<user>`, `<domain>`,
    `<password>`, "the cluster domain"), never by value.
- Facts only, no transcripts. Prefer `path:line` pointers over pasted code.
- Only the files of the repos the user named for this save (this repo's file by default);
  never read or edit other projects' context files otherwise.
- Include legacy project facts only when the user also agrees to migrate them (see below).

## MR steps
One save is one branch, one commit and one MR, for one repo or several.
- One repo: branch `B` = `ai/context-<repo-name>`, worktree `W` = `<scratch>/agentic-config-ctx-<repo-name>`.
- Several repos: `B` = `ai/context-<YYYY-MM-DD>`, `W` = `<scratch>/agentic-config-ctx-<YYYY-MM-DD>`.
  If that branch exists and is merged, add `-2`, `-3`, ... (never `--force-with-lease` a date branch).
- `<repos>` below = the repo names of the save, comma-separated, in the order of the save.

Keep the user's checkout of `R` in place. Use the worktree from any repo's session
for an approved save. Pushing again to an open `B` updates its MR. Re-send the
title and description on every push (step 6). Write the literal `ai/...` branch name in every
`worktree add`, `switch` and `push` (no shell variables or loops: the `ai/` guard reads the
command text), one push per command.

1. `git -C R fetch origin --prune` and `git -C R worktree prune`.
2. Pick the base. List the unmerged `origin/ai/context-*` branches
   (`git -C R merge-base --is-ancestor origin/<branch> origin/main` fails) and their files
   (`git -C R diff --name-only origin/main...origin/<branch>`):
   - one of them already changes a file of this save: use that branch as `B` and base =
     `origin/<branch>`, so the save is added to its open MR (extend the title and Changed files);
     otherwise two open MRs would conflict on the same file;
   - otherwise base = `origin/main`, with `B` as named above.
3. `git -C R worktree add -B <B> <W> <base>`. If `W` is left over from an earlier run of this
   session, run `git -C R worktree remove --force <W>` first. If `B` is checked out in another
   worktree, stop and tell the user.
4. Copy each reviewed draft to `W/context/<repo-name>.md`. Stage them all and read
   `git -C W diff --cached` for sensitive values before committing. Also grep every staged file
   for `@`, IPs and domain endings (`.com`, `.net`, `.io`, `.dev`, `.lan`, `.local`), and
   review every hit.
5. `git -C W commit -m "AI-ed: context <repos>"` (one commit for the whole save).
6. Push with the push options from the Git and merge request delivery standard:
   `git -C W push -u origin <B> -o merge_request.create -o merge_request.target=main -o merge_request.title="AI-ed: context <repos>" -o merge_request.description="<h3>Summary</h3><ul><li>one bullet per repo...</li><li>public-safety check done</li></ul><h3>Changed files</h3><ul><li><code>M context/<repo-name>.md</code></li>...</ul><p>AI-assisted change (ai/ branch, AI-ed: title).</p>"`,
   with Changed files from `git -C W diff --name-status origin/main...HEAD`.
   Only for a single-repo `B` whose base was `origin/main` while `origin/B` is an old,
   already-merged branch, add `--force-with-lease=<B>`.
7. Check the push landed (`git -C R fetch origin` then `git -C R rev-parse -q --verify origin/<B>`;
   retry once if not). Then always run `git -C R worktree remove --force <W>`, even if the push failed.
8. Tell the user the MR URL.

Context MRs get no CHANGELOG entry and no version bump: `context/` isn't a plugin.

## Migrating legacy project notes
Keep active workflow and repository instructions in `AGENTS.md` and preserve Claude's
`@AGENTS.md` import when present. If the user approves migrating legacy project facts
from a tool instruction file, copy those facts into the draft. Remove migrated text
from the original file only with approval in the project's own MR, then report both
MR URLs.

After saving, say in one line that the context MR is open, then continue the user's request.
