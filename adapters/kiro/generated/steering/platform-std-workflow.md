---
inclusion: manual
---

# Agent workflow

- The main session owns the user request, scope, integration, and final verification. Handle questions, investigation, and straightforward changes directly. Read the applicable standards and run checks for the changed behavior.
- When the user asks for delegation, hand off one bounded task to an executor or the relevant specialist. Add more agents only when the user asks for parallel work and the tasks have independent scope. If delegation is unavailable, complete the work in the main session.
- Give each executor the goal, relevant files and standards, edit boundaries, and acceptance checks. Pass only the context needed for the task when the tool supports it. Give each file one editing owner.
- Executors complete their assigned work, run targeted checks, and report changed paths, check results, and blockers. They work without spawning agents. Commit, push, or open merge requests only when the user authorizes that delivery and the main session assigns it.
- The main session reviews the combined diff and runs integration checks as needed. For requested independent review or QA, pass the task's changed paths and existing check results.
- When prompted to push to GitLab and create or update a merge request, follow the delivery standard (`delivery.md`). For CI/CD-only changes, keep the current version and add a non-technical entry under that version in `CHANGELOG.md`. Other versioned changes use a patch by default, a minor bump for new features, or a major bump at the user's explicit request. Context-only MRs skip versioning and changelog updates.

Before editing agentic-config, consult the applicable files in `core/standards/`, including
`core/standards/core.md`. Its standards references name files in that directory.
Consult the relevant sections of `context/agentic-config.md` for repository-specific details.
Verify generated trees with `python3 build.py --check`.
