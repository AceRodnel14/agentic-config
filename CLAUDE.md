# agentic-config

Claude Code plugin marketplace (`.claude-plugin/marketplace.json`) for the user's repos,
plus `context/`, the central store of flattened per-repo context.

- Plugins live in `plugins/<name>/`; `platform-std` is the always-on one.
- Keep every file small and focused; don't add agents or skills that weren't agreed.
- No secrets, tokens, private hostnames or real account IDs anywhere.
- Shipping changes: use the `release` skill (ai/<version> branch, CHANGELOG section,
  `AI-ed: ` commits and MR title, GitLab MR via push options). Never push to main or merge.
- Validate with `claude plugin validate .` before committing.
