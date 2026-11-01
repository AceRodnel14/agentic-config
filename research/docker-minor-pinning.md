# Docker dependency pinning to minor version
_Updated: 2026-11-01 · Status: adopted · Repos: certifire, jira-workloginator, passman, docuscrypt_

## Question
Pin every Docker dependency at least to its current MINOR (patch updates fine, no
silent minor jumps). Concrete tags for node, golang, alpine, distroless, postgres, apk packages.

## Recommendation
- Official images (node, golang, postgres): use the `X.Y-variant` rolling minor tag
  (`24.22-alpine3.24`, `1.26-alpine3.24`, `18.6-alpine3.24`). Patch moves, minor does not. Pin the alpine
  variant too: bare `-alpine` follows the newest Alpine and silently changes the base
  (and libc/openssl) at the next rebuild.
- alpine runtime: `alpine:3.24` is already minor-pinned (a branch only gets patch and security updates).
  Flag: passman is on 3.22; 3.22 is still published, moving to 3.24 is optional.
- apk packages: the pinned Alpine branch already gives minor stability (Alpine stable branches
  take only security/bugfix updates; the repo holds one version per package per branch).
  Do not add `=` exact pins: the mirror drops old -rN builds, so exact pins break rebuilds.
  If a constraint is wanted (and to satisfy hadolint DL3018) use fuzzy `pkg~=X.Y`.
- distroless `static-debian12:nonroot`: no minor tags exist (rolling, rebuilt weekly; the
  content is static: ca-certs, tzdata, passwd). Options: leave it (cheap, gets security fixes) or pin
  `@sha256:` digest of the index (reproducible, but never updates without a bump). Recommend tag
  + digest (`static-debian12:nonroot@sha256:<index digest>`), which fits containers.md "tag and digest where
  practical", only if a bump mechanism exists (Renovate/Dependabot, or a manual quarterly check). Without a
  bumper, leaving the tag is the lower-risk choice (a stale digest means unpatched CVEs).
  Note debian12 is the older release; `static-debian13` exists as a later option.
- Bumping tool: not needed to meet the rule; a manual "bump on release" works. Renovate
  (self-hosted or GitLab-supported) is the standard way to bump tags/digests via MRs if
  digests are adopted. Mention only.

## Decision (adopted 2026-11-01)
Reviewer adopted the note. Distroless keeps the rolling tag (`static-debian12:nonroot`), no digest:
there is no bumper and a stale digest would hold unpatched CVEs (user's choice, as in containers.md).
Everything else as recommended above.

## Alternatives considered
- Full patch pins (`24.22.2-alpine3.24`): maximum reproducibility but needs a bumper to get patches; more than asked.
- Major-only tags (`24-alpine`, `18-alpine`): current state, lets minors move; rejected by the rule.
- apk exact `=`: breaks when a revision leaves the mirror.

## Evidence
Checked 2026-11-01 via Docker Hub tags API and `docker buildx imagetools inspect`:
| Image | Exists | Archs |
|---|---|---|
| node:24.22-alpine3.24 (24.22.2) | yes | amd64, arm64 (+s390x) |
| node:22.23-alpine3.24 (22.23.4) | yes | amd64, arm64, arm, s390x |
| golang:1.26-alpine3.24 (1.26.10) | yes | amd64, arm64 (+more) |
| alpine:3.24 (3.24.3), alpine:3.22 (3.22.7) | yes | amd64, arm64/v8 |
| postgres:18.6-alpine3.24 (=18-alpine today) | yes | amd64, arm64/v8 |
| gcr.io/distroless/static-debian12:nonroot, index digest sha256:afa5c872c891853ca7fcf1f12c3edb23f7eeef36189728842dd51042ff57f7ab (changes weekly) | yes | amd64, arm64/v8, arm/v7, s390x, ppc64le |
- Docker Hub: https://hub.docker.com/v2/repositories/library/{node,golang,alpine,postgres}/tags
- Alpine release branches policy: https://alpinelinux.org/releases/ ; apk version constraints: https://wiki.alpinelinux.org/wiki/Package_management (fuzzy `~`)
- hadolint rule DL3018: https://github.com/hadolint/hadolint/wiki/DL3018
Spikes (alpine:3.22/3.24 containers):
- `apk policy`: each package has exactly one version on the branch (3.24: openssl 3.5.9-r0, tzdata 2026e-r0,
  ca-certificates 20261020-r0, postgresql17-client 17.11-r0, postgresql18-client 18.6-r0; 3.22 postgresql17-client 17.11-r0).
- `apk add "openssl=~3.5"` OK; `openssl~3.5` OK. `ca-certificates~20` FAILS ("breaks: world[ca-certificates~20]"):
  `~` is a prefix/fuzzy match, so date-versioned packages need a full-ish prefix (`ca-certificates~=2026`) or no
  constraint. `tzdata~=2099` fails as expected (constraint is enforced).
- hadolint (docker image) on `apk add --no-cache openssl~=3.5 tzdata~2026`: no DL3018; unpinned `apk add ca-certificates` -> DL3018 warning.
  So `~`/`~=` constraints satisfy DL3018.

## Risks and open questions
- Flag (passman): `postgresql17-client` (pg_dump/psql 17) against `postgres:18` server: pg_dump refuses
  to dump a newer server major ("aborting because of server version mismatch"). Alpine 3.24 ships `postgresql18-client`;
  moving passman to alpine:3.24 + `postgresql18-client` fixes it. Not verified against passman's actual use (not run).
- alpine 3.22 EOL is ~2027-05; a minor-pin on an old branch still gets fixes until then.
- Node/golang `X.Y-alpine3.24` tags must be bumped by hand when Alpine 3.25 appears; `-alpine3.24` and
  runtime `alpine:3.24` should move together to avoid musl/openssl skew between build and runtime (only matters with CGO/native node modules).
- Constraints on apk packages add a failure mode: if a branch ever bumps the minor (rare), builds fail loudly. That is intended.
- Digest pin requires a bumper; would change recommendation to "leave tag" if the team does not adopt Renovate.
