---
description: Start an agent team (lead + reviewer, qa, rea, backend, frontend, infra teammates). Use by default for any task that changes code, infra or CI; also run as /platform-std:team <task>.
argument-hint: "[task description]"
---

Create an agent team for this task: $ARGUMENTS

Spawn teammates only when the task reaches their area, with these agent types and names:
- `platform-std:reviewer` named **reviewer**: always included
- `platform-std:qa` named **qa**: test cases, smoke tests in a temporary environment, web data extraction; spawned at brief time when the task has testable behaviour; works with the reviewer, sends fixes to the owner
- `platform-std:rea` named **rea**: reverse-engineering an existing app; asks reviewer about feasibility
- `platform-std:backend` named **backend**: Go API / Python work
- `platform-std:frontend` named **frontend**: React/TS or ESP UI work
- `platform-std:infra` named **infra**: containers, Kubernetes, LXC, OpenTofu, CI

Lead rules:
1. Ask the reviewer for a standards brief first and include it in each spawn prompt,
   along with repo, file paths and constraints (teammates don't see this conversation).
2. Put small tasks on the shared task list with dependencies:
   (rea analysis + reviewer feasibility, when reverse-engineering) → brief/spec → (QA test plan, in parallel with) implementation (backend / frontend / infra, self-tested) → review + QA runs plan and smoke → fixes by owners → MR.
3. Each teammate owns distinct files; no two teammates edit the same file.
4. Wait for teammates to finish; don't do their work yourself.
   A finished teammate stays idle on standby: message it for later work in its area
   instead of spawning another; shut teammates down only when the team's task is done.
5. The reviewer finalises the MR (`ai/` branch, `AI-ed: ` commits and MR title). Nobody merges.
6. End with a summary: what changed, review findings, MR link, open questions.
