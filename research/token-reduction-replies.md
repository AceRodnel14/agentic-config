# Token reduction: shorter agent replies
_Updated: 2026-11-23 · Status: adopted (items 1-3; terminal tokens, shortcut comments, per-feature tests rejected) · Repos: agentic-config_

## Question
Cut tokens and reading time of agent replies, and of subagent reports that land verbatim in the orchestrator's context, by taking ideas from two public projects (ponytail, caveman) without installing either.

## Recommendation
Adopt ideas as plain standards text, install nothing:
1. A short "Replies" section in `core.md` (caveman voice rules, no broken grammar).
2. A fixed compact report contract per role in `core/roles/*.md` (cavecrew idea).
3. For backend, frontend, infra: ponytail's smallest-change ladder, "never cut" list and a closing "skipped / not checked" line, fitted into the existing "Keep it simple (homelab)" section.

Why: the measured gain of a *voice* over "be concise" is small (3% median), so the value is in the structure (answer first, no ceremony, bounded reports, no unrequested extras), which costs a few lines of standards and no runtime.

## Alternatives considered
- Install ponytail or caveman plugins: rejected. Node hooks, a status band, caveman proxy/telemetry/Auto account; extra supply chain for savings a prompt rule gives.
- Caveman ultra / wenyan modes: rejected. 35% (ultra) saving comes with cryptic output; our reports are read by humans and by other agents that must not misread them.
- Caveman-compress our own prompts/standards (`/caveman-compress`): rejected. Caveman itself cites Adobe research that caveman-style prompts make answers worse. Standards stay normal prose.
- Do nothing, "be concise": the measured baseline already captures most of the gain; kept as the floor.

## What each project does
- **ponytail** (github.com/dietrichgebert/ponytail, MIT, checked commit ebd8654, 2026-11-22): "lazy senior dev" skill. Ladder: need it at all; reuse in codebase; stdlib/platform; installed dependency; one line; else minimum code. Fix root cause once after grepping callers; moved code keeps error handling; non-trivial logic gets one small test; known shortcut gets a `shortcut: <limit>, <when to upgrade>` comment. "Never cut": validation at trust boundaries, error handling that prevents data loss, security, accessibility, hardware calibration, anything asked. Reply ends with one or two lines: what was skipped or not checked, and any risk. Levels lite/full/ultra.
- **caveman** (github.com/juliusbrussee/caveman, Apache-2.0, checked commit b89752f, 2026-11-23): `skills/caveman` is the voice: answer first; no greeting/hedge/recap/closer; short words; articles optional, never not/never/no/only; numbers and units exact; 20-word sentences (ASD-STE100); code, commands, paths, quoted errors verbatim; changed lines plus 1-2 lines of context, not whole files; no text between routine tool calls (one line before, one per phase, one result); user's language kept; plain prose for security warnings, irreversible actions, order-sensitive steps, confused users, anything persisted (code, commits, docs, issues, PRs, memory files) and questions to the user. `skills/cavecrew` gives subagents fixed output contracts (investigator: `path:line - symbol - note` plus `totals:`; builder: `path:line-range - change` plus `verified:`; reviewer: `path:line: severity: problem. fix.` plus totals; terminal tokens like `too-big.`, `needs-confirm.`), because subagent results enter the main context verbatim; also: never trust an absence claim ("No match.") without one targeted check.

## Their own numbers, with caveats
- caveman README "Say less" (n=10 dev questions, claude-opus-5-5, output tokens): none 6,983; "Answer concisely." 4,334; `/caveman` 4,119; `/ultracave` 2,693. So `/caveman` is only ~3% below "Answer concisely" at the median, ultra 35%. Self-reported, small n, measured on rules 3.1.0 and not re-run; the rules cost ~1,160 input tokens per session; no saving where billing is per request.
- caveman "Proof": Adobe Research CAVEWOMAN (arxiv.org/abs/2606.24083) 1.4-2.4x cost cut with caveman-style output, and cavemanning the *prompt* worsens answers; JetBrains blog (blog.jetbrains.com/ai/2026/07/speak-to-ai-agents-like-cavemen-tosave-tokens/) 86 real coding tasks, no measurable quality loss, only 8.5% fewer output tokens (sessions are mostly code and tool calls); Elastic 63.6% fewer response tokens on one domain. Third-party figures not re-verified by us.
- caveman "Read less" 33.2% fewer input tokens: synthetic large tool-output tasks, requires their proxy/compressor; HTML got 9.9% worse. Not applicable to us (rejected install).
- ponytail benchmarks/README (39 tasks, Opus 5.5, 5 runs, headless Claude Code, 2026-10-07, vs no skill): lines of code -53%, output tokens -45%, cost -26%, time -41%, hidden checks passed 97% vs 96%; risky logic shipped with a test 98% vs 68%. Self-reported, author's own task set; mostly from writing less code, not from terser prose. This supports item 3 more than item 1.
- Takeaway: concise-instruction baseline gets most of the output saving; the larger levers are less code written, bounded subagent reports and less read context.

## Adopt / reject
Adopt: answer-first, no ceremony, payload verbatim, never drop negations/numbers, plain prose for risky/persisted/question text, one status line per phase (not between routine calls), compact contracts, ladder, never-cut, "skipped / not checked" line, grep-callers-then-fix-root-cause, absence claims get one targeted check.
Reject: installs and hooks; ultra/wenyan; invented abbreviations and arrows; `shortcut:` comment convention and per-feature test mandates (overlap core.md "ask before extras" and existing test rules; reviewer may revisit); compressing prompts.

## Proposed standards text (compact; reviewer decides)
**core.md, new section after "Keep it simple (homelab)":**
```
## Replies
- Answer first, then reason, then next step. No preamble, recap or closer; no text between routine tool calls.
- Code, commands, paths, errors and numbers verbatim; never drop not/never/no/only. Full sentences, no dropped articles.
- Plain full sentences for security warnings, irreversible actions and questions to the user.
- Anything persisted (commits, MR descriptions, docs, context files, research notes) is normal prose.
```
**Keep it simple (homelab), one bullet for implementers (no duplication of the existing asks-first rules):**
```
- Smallest change first: reuse what the repo has, then stdlib/platform, then an installed dependency; fix the root cause once in shared code after grepping its callers. Never cut: input validation at trust boundaries, data-loss error handling, security, accessibility, anything asked.
- End the report with one line: what you skipped or did not check, and any risk.
```
**core/roles/*.md, replace each "Report" line (fixed order, one line per item, no prose intro, nothing already in the diff; reports enter the orchestrator's context verbatim):**
- backend/frontend: `files: <paths>. tested: <command: result>. new env/ports/deps: <list|none>. open: <questions|none>. skipped: <list|none>.` (frontend adds `build:` result)
- infra: `files:` / `checks: <command: result>` / `blast radius:` / `deploy: <how>` / `skipped:`
- qa: `deployable: yes|no. requirements: <each yes/no>. failures: <steps; expected vs actual; owner>.` or `No issues.`
- reviewer: `path:line: severity: problem. fix.` ranked, then `totals: N blocker N major N minor`, or `No issues.`
- rnd: keep the existing Report list; only add `skipped / not checked` and keep it to the stated order.
- rea: `findings:` bullets with `path|endpoint: fact`, then `unknown:`.
- Terminal first tokens for refusals: `too-big.`, `needs-confirm.`, `ambiguous.`
- Any role: a "none / not found" claim names the one check behind it.

## Evidence
- Read at /tmp scratchpad clones (read only, nothing run): ponytail AGENTS.md, skills/ponytail/SKILL.md, benchmarks/README.md; caveman skills/caveman/SKILL.md, skills/cavecrew/SKILL.md, README.md ("Say less", "Proof"). Licences from LICENSE files (ponytail MIT, caveman Apache-2.0).
- URLs: https://github.com/dietrichgebert/ponytail , https://github.com/juliusbrussee/caveman , https://arxiv.org/abs/2606.24083 , https://blog.jetbrains.com/ai/2026/07/speak-to-ai-agents-like-cavemen-tosave-tokens/ , https://www.elastic.co/search-labs/blog/elastic-caveman-ai-token-reduction (the last three as cited by caveman, not fetched).
- No spike run; no savings of our own measured.

## Risks and open questions
- Our gain is unmeasured. Cheap check: same 10 questions with and without the Replies section, count output tokens; expect a few percent, not 35%.
- Rules add input tokens on every session (caveman's cost ~1,160; ours ~80 words, far less).
- Over-terse reports can hide context a reviewer needs; the contracts keep `open:` and `skipped:` to prevent that.
- Role report edits touch 7 files; orchestrator.md has no report line (it reports to the user, covered by "Replies").
- Decision 2026-11-23: `shortcut:` comment convention and per-feature test mandate are left out (confirmed); the note goes into this task's MR.
- Ponytail's "ask less / do less" could clash with core.md's "required items stay"; the never-cut line is the guard.
