---
description: Save a flattened snapshot of the current project's context (purpose, architecture, conventions, decisions, current work) to the central agentic-config repo as a GitLab MR, so new sessions start from it. Use only after the user agrees to save it - when asked at the context threshold, after understanding a repo, after finishing a change - or when they ask to save/flatten project context.
---

In work mode (session notice), tell the user context saves are off at work and stop.

Project context lives in agentic-config, not in the project: `context/<repo-name>.md`,
loaded at session start. `<repo-name>` is the basename of `git rev-parse --show-toplevel`.
`R` is `${user_config.context_repo_path}` written as an absolute path (expand `~`
yourself; the guard reads paths literally). If `R` doesn't exist, say so and stop.

## Who does what
- The orchestrator (main session) asks the user. Only after a yes for this save (naming the
  repos when there are several) does it write one draft per repo to
  `<scratch>/context-<repo-name>.md` and send the reviewer all draft paths and repo names of
  the save in one message. One save is one MR, however many repos it covers.
- The reviewer checks the draft (rules below) and ships it with the MR steps.
- Teammates never start a save on their own.

## Draft
Start from the current file, `git -C R show origin/main:context/<repo-name>.md`, and merge:
keep facts that are still true, fix stale ones, drop finished work. Stay under ~150 lines.
Use exactly these sections:

```
# <repo-name>
_Last checkpoint: <YYYY-MM-DD>_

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
- If the project has a `CLAUDE.md`, merge its content into the draft (migration, see below).

## MR steps (reviewer)
One save is one branch, one commit and one MR, for one repo or several.
- One repo: branch `B` = `ai/context-<repo-name>`, worktree `W` = `<scratch>/agentic-config-ctx-<repo-name>`.
- Several repos: `B` = `ai/context-<YYYY-MM-DD>`, `W` = `<scratch>/agentic-config-ctx-<YYYY-MM-DD>`.
  If that branch exists and is merged, add `-2`, `-3`, ... (never `--force-with-lease` a date branch).
- `<repos>` below = the repo names of the save, comma-separated, in the order of the save.

The user's checkout of `R` is never switched, stashed or committed to.
This worktree is the only method (no temp clones), and it is allowed from any repo's session
(core.md "Task scope" exception). Pushing again to an open `B` updates its MR; re-send the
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
6. Push with the push options from core.md:
   `git -C W push -u origin <B> -o merge_request.create -o merge_request.target=main -o merge_request.title="AI-ed: context <repos>" -o merge_request.description="<h3>Summary</h3><ul><li>one bullet per repo...</li><li>public-safety check done</li></ul><h3>Changed files</h3><ul><li><code>M context/<repo-name>.md</code></li>...</ul><p>AI-assisted change (ai/ branch, AI-ed: title).</p>"`,
   with Changed files from `git -C W diff --name-status origin/main...HEAD`.
   Only for a single-repo `B` whose base was `origin/main` while `origin/B` is an old,
   already-merged branch, add `--force-with-lease=<B>`.
7. Check the push landed (`git -C R fetch origin` then `git -C R rev-parse -q --verify origin/<B>`;
   retry once if not). Then always run `git -C R worktree remove --force <W>`, even if the push failed.
8. Tell the user the MR URL.

Context MRs get no CHANGELOG entry and no version bump: `context/` isn't a plugin.

## Migrating a project CLAUDE.md
Projects keep no `CLAUDE.md`: their context lives here. When the project has one, ask the
user before migrating. Then:
- merge its content into the draft (context MR above);
- remove `CLAUDE.md` in the project's own `ai/` MR;
- give both MR URLs.

After saving, say in one line that the context MR is open, then continue the user's request.
