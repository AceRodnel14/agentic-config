---
description: Start an agent team (lead + reviewer, rea, backend, frontend, infra teammates) for a cross-layer task. Run as /platform-std:team <task>.
argument-hint: "[task description]"
disable-model-invocation: true
---

Create an agent team for this task: $ARGUMENTS

Spawn only the teammates the task needs, with these agent types and names:
- `platform-std:reviewer` named **reviewer**: always included
- `platform-std:rea` named **rea**: reverse-engineering an existing app; asks reviewer about feasibility
- `platform-std:backend` named **backend**: Go API / Python work
- `platform-std:frontend` named **frontend**: React/TS or ESP UI work
- `platform-std:infra` named **infra**: containers, Kubernetes, LXC, OpenTofu, CI

Lead rules:
1. Ask the reviewer for a standards brief first and include it in each spawn prompt,
   along with repo, file paths and constraints (teammates don't see this conversation).
2. Put small tasks on the shared task list with dependencies:
   (rea analysis + reviewer feasibility, when reverse-engineering) → brief → API contract → implementation (backend / frontend / infra) → review → MR.
3. Each teammate owns distinct files; no two teammates edit the same file.
4. Wait for teammates to finish; don't do their work yourself.
5. The reviewer finalises the MR (`ai/` branch, `AI-ed: ` commits and MR title). Nobody merges.
6. End with a summary: what changed, review findings, MR link, open questions.
