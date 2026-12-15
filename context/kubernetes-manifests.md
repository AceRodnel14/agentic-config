# kubernetes-manifests
_Last checkpoint: 2026-12-15_

## Session summary

Kubernetes resource definitions and Helm values, organized by application. Start with
template/ for deployment changes and 00infra/ for cluster setup. Validate manifests offline
using the shared CI kubeconform options. GitLab holds private configuration, and the GitHub
mirror uses a scrubbed copy. Leave .substitute values to the user and keep secrets and
internal hostnames out of notes and reports.

## Purpose
The user's live Kubernetes setup: plain YAML applied with `kubectl apply -f <dir>/`,
plus a few Helm releases. Infra repo: GitLab has real values, the GitHub mirror is
scrubbed via `.substitute` (see `standards/gitlab-ci.md`, "Infra repos").

## Stack and layout
- One folder per app: `<app>/` or `<app>/<variant>/` (e.g. `code/amd64`, `code/arm64`,
  `grist/autoscaling` vs `grist/not`). A few single-file apps (`<app>.yml`).
- Files per app: `deployment.yml`, `service.yml` (`<app>-service`),
  `ingress-route.yml` (Traefik IngressRoute) or `ingress.yml`, `scaler.yml`,
  `persistent-volume.yml`.
- `<namespace>.*`: the user's own apps, images built by their repos' CI.
- `00infra/`: MetalLB + Traefik (README has the order). `11cron/`: CronJobs.
- Helm-installed, repo holds values/ingress only: `headlamp`, `prometheus`,
  `komodor.helm-dashboard` (commands in their READMEs).
- `secrets/`, `ssl/`, `scripts/*.{yml,js,json}`: GitLab only, ignored on the mirror.
- Namespace `default` unless noted. Hosts are `<app-host>`.

### Templates (`template/`)
`template/{autoscaling/}{http,https}/` with placeholders `CHANGEME` (app name) and
`CHANGEPORT`; the example image/env in each is a leftover, replace it.
- Autoscaling (KEDA HTTP add-on): Deployment `replicas: 0`; `HTTPScaledObject`
  `<app>-http` (min 0, max 1, `scaledownPeriod: 1800`); the IngressRoute sends traffic
  to `keda-add-ons-http-interceptor-proxy` (ns `keda`, port 8080), which wakes the app.
- Not autoscaling: `replicas: 1`, standard `Ingress` straight to `<app>-service`.
- HTTPS: entrypoint `websecure` + TLS secret `<tls-secret>` (internal CA, `ssl/`).
  HTTP: entrypoint `web`.
- Storage: static NFS PV + PVC pair `<app>-data-pv` / `<app>-data-pvc`, RWO, `Retain`,
  export path `<base>/<app>/data` (autoscaling) or `<base>/<app>`; folder must exist.
- Autoscaling templates pin `kubernetes.io/arch: amd64`; drop it for multi-arch images
  (the platform standard). The plain `http` template also sets a custom `dnsConfig`.

## How to build, test, run

- Use the kubeconform command and schema sources in core/standards/containers.md.
- Keep validation offline. Render Helm charts with helm template and run ShellCheck on modified shell scripts.

## Deploy target

- The user applies app folders to Kubernetes. GitHub receives the scrubbed mirror.

## Conventions

- Start changes from the appropriate template/ folder.
- Use GitLab-only paths for secrets and preserve the mirror exclusions.

## Decisions and rationale

### Default and known exceptions
Default for new apps: **autoscaling + https**. Known exceptions:
- Recorded in history: `paperless` (autoscaling removed 2026-03; HTTPS kept),
  `grist` (HTTPS reverted to HTTP 2026-03; has an autoscaling and an always-on variant),
  `issued` (needs HTTP so its redirects work; autoscaling fine).
- Always on, reason not recorded (likely background work, monitoring or long-lived
  sessions; confirm with the user): `uptime`, `prometheus`, `grafana`, `checkmate`,
  `gethomepage`, `trilium`, `apache-guacamole`, `web-firefox`, Helm apps, CronJobs.
- Autoscaling but plain HTTP, reason not recorded: `adminer`, `it-tools`, `mazanoke`,
  `mongo-express`, `qr-code`, `<namespace>.subnet-scanner`, `<namespace>.watchlist`.
- `code`: separate amd64/arm64 folders, each pinned to its arch.

### Private configuration

- Credential-bearing files belong in GitLab-only paths. Use the shared mirror preview workflow to check what reaches GitHub.
- A schema check can skip a custom resource when no schema is available. Review the affected resource before delivery.

## Current work

- GitLab main records 0.2.0. Local CI work adds the shared infrastructure lint template under
  that version.
- MR !2, which moves selected credentials into Kubernetes Secrets, is open with a merge
  conflict. Its changes are pending.

## Gotchas
- `.substitute` order matters (specific values before the domain suffix and subnets).
- `.substitute.sh` scans the whole GitHub working copy including `.git/`.
- `<namespace>.docuscrypt` and `<namespace>.passman` pin amd64 although their CI builds multi-arch.
