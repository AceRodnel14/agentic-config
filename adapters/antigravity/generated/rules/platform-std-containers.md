---
trigger: model_decision
description: "Dockerfiles, docker-compose, multi-arch images, Kubernetes manifests, Helm, Kustomize, or Proxmox LXC"
---

# Containers, Compose and Kubernetes

New apps start from agentic-config `templates/app/`; app baseline in apps.md.

## Images
- Multi-stage Dockerfile: build stage, then a minimal runtime stage
  (distroless or alpine/scratch for Go). Run as non-root.
- Pin every image at least to its minor version, including its OS variant, so a rebuild only gets patch
  updates and never crosses a minor (`node:24.22-alpine3.24`, `golang:1.26-alpine3.24`, `postgres:18.6-alpine3.24`,
  `alpine:3.24`). Build and runtime stages share the same Alpine minor. Images without minor tags (distroless)
  keep their rolling tag; add an `@sha256` digest only when something bumps it. Base images must be multi-arch.
- apk packages rely on the pinned Alpine branch: no exact `=` pins (the mirror drops old revisions); use
  `pkg~=X.Y` where a lint needs a constraint, and leave date-versioned packages (`ca-certificates`, `tzdata`) open.
  Bump minors deliberately, in their own change.
- `.dockerignore` excludes `.git`, tests, docs, local env files and build caches.
- Builds are multi-arch (`linux/amd64,linux/arm64`). Images are pushed to Docker Hub
  by the existing GitLab CI pipeline, not from this machine.
- One simple `HEALTHCHECK` (or an HTTP health endpoint the orchestrator can probe), no more.

## Local development and testing
- Each app repo has a `docker-compose.yml` for a quick build and run: the app plus only
  what it actually needs (e.g. its database); any extra service follows core.md "Keep it simple".
  Healthchecks in compose stay commented out (the image's `HEALTHCHECK` still runs).
  `.env.example` documents variables; real `.env` files are git-ignored.
- Test image builds locally with `docker build` / `docker buildx build`.
- Isolate every test stack: a unique project name (`docker compose -p <repo>-test ...`),
  its own network and named volumes, and no fixed host ports unless needed
  (let Docker pick, or use a port that isn't already taken).
- Never stop, modify or reuse containers, networks or volumes you didn't create.
- Tear down when done: `docker compose -p <repo>-test down -v`.

## Kubernetes
- Production runs on the user's Kubernetes. Manifests live in the separate
  `kubernetes-manifests` repository, not in the app repo; propose changes there through
  its own MR. Before writing manifests, read its context file
  (`context/kubernetes-manifests.md` in agentic-config) and start from its `template/`
  folder: default is autoscaling + HTTPS, unless the app is on its known-exceptions list.
- It is an infra repo mirrored to GitHub with substitutions: see gitlab-ci.md.
- Every workload: resource requests/limits and `securityContext` (non-root, read-only
  root filesystem where possible). Jobs/CronJobs get no probes.
- Long-running HTTP workloads: a liveness probe only, `httpGet` on a container port named
  `http` (declare `ports: [{name: http, containerPort: <port>}]`) and a light path
  (`/healthz`, else `/`; confirmed by QA's compose smoke run) that answers 2xx/3xx without
  auth or DB/downstream checks. Non-HTTP: `tcpSocket` on the serving port or a cheap `exec`.
  Relaxed timings, e.g. `initialDelaySeconds: 15, periodSeconds: 30, timeoutSeconds: 5, failureThreshold: 3`.
  `readinessProbe` (`/readyz`) and `startupProbe` go under it commented out inline, to
  uncomment when needed (startupProbe for slow boots). Documented app exceptions win.
- Deployment-only changes (manifests, Helm values, image bumps): no QA plan; the reviewer
  reviews the diff and the user deploys and runs the quick check, handed over in one block:
  `kubectl rollout status deploy/<app> -n <ns>`, pods Running with 0 restarts after ~60s
  (`kubectl get pods -n <ns> -l app=<app>`), the expected image
  (`kubectl get deploy <app> -n <ns> -o jsonpath='{..image}'`), HTTP 200 on the real URL.
- No arch `nodeSelector`/affinity; rely on multi-arch images.
- Secrets come from Kubernetes Secrets or a secret manager, never from manifests in git.

### Validate offline (no cluster access; the guard denies apply, create, delete, install, ...)
Run from the manifests repo root and fix what fails before review. kubeconform matches
CI's `lint_infra` job; the rest is local only.
- Schemas (CI flags), on the changed files or the whole repo:
  `kubeconform -summary -ignore-missing-schemas -schema-location default -schema-location 'https://raw.githubusercontent.com/datreeio/CRDs-catalog/main/{{.Group}}/{{.ResourceKind}}_{{.ResourceAPIVersion}}.json' -ignore-filename-pattern '(^|/)values\.ya?ml$|^template/' <files>`.
  New files: add `-strict` (unknown fields fail). A skipped CRD kind (no schema) needs a
  manual read against the operator's docs.
- Best practices: `kube-linter lint --include no-liveness-probe <changed app dir>`
  (requests/limits, non-root, read-only root filesystem; probes are off by default, the
  flag enforces liveness, readiness is unchecked on purpose; ignore `no-liveness-probe` on
  Jobs/CronJobs). Fix findings in what you changed; report findings in
  untouched files, don't fix them unasked.
- YAML: `yamllint -d relaxed <files>` (CI runs yamllint too).
- Helm: `helm lint <chart> -f <values>`, then `helm template <release> <chart> -f <values> | kubeconform -strict -summary -`.
- Kustomize: `kubectl kustomize <dir> | kubeconform -strict -summary -`.
- Allowed kubectl/helm: reads and rendering only (`get`, `describe`, `explain`, `kustomize`,
  `diff`, `helm template/lint/show/repo`). Never `--dry-run=server`: it reaches the cluster.
- On the trusted WSL the tools live in `~/.local/bin` (prefix it to `PATH` if a command is
  not found); elsewhere ask before installing them.

## LXC (Proxmox)
- Follow the Proxmox community helper-script conventions; document what was changed
  on the container so it can be rebuilt.
