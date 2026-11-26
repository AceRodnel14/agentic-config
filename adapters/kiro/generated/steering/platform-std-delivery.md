---
inclusion: manual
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

## Before pushing
Run the repository's `./manual_cicd_lint.sh` where present and fix any failures.
See {{KIRO_HOME}}/steering/platform-std-gitlab-ci.md for the local CI procedure and sensitive data rules.

## Repository credits
The project's root `README.md` ends with `---` and an AI credit line. Use
`_Developed with assistance from AI (<model> in <tool>)._` and preserve existing entries
when adding a model or tool. Every repo has a root MIT `LICENSE` with
`Copyright (c) <year> Ace Rodnel Espanola`.
