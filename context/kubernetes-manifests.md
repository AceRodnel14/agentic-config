# kubernetes-manifests
_Last checkpoint: 2026-10-25_

## Purpose
The user's live Kubernetes setup: plain YAML applied with `kubectl apply -f <dir>/`,
plus a few Helm releases. Infra repo: GitLab has real values, the GitHub mirror is
scrubbed via `.substitute` (see `standards/gitlab-ci.md`, "Infra repos").

## Layout
- One folder per app: `<app>/` or `<app>/<variant>/` (e.g. `code/amd64`, `code/arm64`,
  `grist/autoscaling` vs `grist/not`). A few single-file apps (`<app>.yml`).
- Files per app: `deployment.yml`, `service.yml` (`<app>-service`),
  `ingress-route.yml` (Traefik IngressRoute) or `ingress.yml`, `scaler.yml`,
  `persistent-volume.yml`.
- `eacer.*`: the user's own apps, images built by their repos' CI.
- `00infra/`: MetalLB + Traefik (README has the order). `11cron/`: CronJobs.
- Helm-installed, repo holds values/ingress only: `headlamp`, `prometheus`,
  `komodor.helm-dashboard` (commands in their READMEs).
- `secrets/`, `ssl/`, `scripts/*.{yml,js,json}`: GitLab only, ignored on the mirror.
- Namespace `default` unless noted. Hosts are `<app>.homelab`.

## Templates (`template/`)
`template/{autoscaling/}{http,https}/` with placeholders `CHANGEME` (app name) and
`CHANGEPORT`; the example image/env in each is a leftover, replace it.
- Autoscaling (KEDA HTTP add-on): Deployment `replicas: 0`; `HTTPScaledObject`
  `<app>-http` (min 0, max 1, `scaledownPeriod: 1800`); the IngressRoute sends traffic
  to `keda-add-ons-http-interceptor-proxy` (ns `keda`, port 8080), which wakes the app.
- Not autoscaling: `replicas: 1`, standard `Ingress` straight to `<app>-service`.
- HTTPS: entrypoint `websecure` + TLS secret `homelab-tls` (internal CA, `ssl/`).
  HTTP: entrypoint `web`.
- Storage: static NFS PV + PVC pair `<app>-data-pv` / `<app>-data-pvc`, RWO, `Retain`,
  export path `<base>/<app>/data` (autoscaling) or `<base>/<app>`; folder must exist.
- Autoscaling templates pin `kubernetes.io/arch: amd64`; drop it for multi-arch images
  (the platform standard). The plain `http` template also sets a custom `dnsConfig`.

## Default and known exceptions
Default for new apps: **autoscaling + https**. Known exceptions:
- Recorded in history: `paperless` (autoscaling removed 2026-03; HTTPS kept),
  `grist` (HTTPS reverted to HTTP 2026-03; has an autoscaling and an always-on variant),
  `issued` (needs HTTP so its redirects work; autoscaling fine).
- Always on, reason not recorded (likely background work, monitoring or long-lived
  sessions; confirm with the user): `uptime`, `prometheus`, `grafana`, `checkmate`,
  `gethomepage`, `trilium`, `apache-guacamole`, `web-firefox`, Helm apps, CronJobs.
- Autoscaling but plain HTTP, reason not recorded: `adminer`, `it-tools`, `mazanoke`,
  `mongo-express`, `qr-code`, `eacer.subnet-scanner`, `eacer.watchlist`.
- `code`: separate amd64/arm64 folders, each pinned to its arch.

## Sensitive data (checked 2026-10-27, names and counts only)
- Most credentials are inline env values in the app manifests (about 15 files with
  `*PASS*`/`*TOKEN*`/`*SECRET*` env names); `.substitute` scrubs them for GitHub. Only 3
  files use `secretKeyRef`/`secretRef`.
- `secrets/` (2 Secret files) and `ssl/` stay in GitLab. Secrets outside it, mirrored
  scrubbed: `prometheus/extra-configs.yml`, `apache-guacamole/00_secrets.yml`,
  `hoppscotch/secrets.yml` (candidate to move under `secrets/`; ask first).
- Mirror preview: 178 files reach GitHub, dotfiles only `.gitignore` + `.gitlab-ci.yml`,
  nothing from `secrets/`/`ssl/`, no `.homelab` host left; `homelab-tls` secret names remain.
- Validation: kubeconform (CI flags) 260/261 valid, 1 skipped; kube-linter flags missing
  requests/limits in older apps (e.g. `adminer`); fix only when touching them.

## Gotchas
- `.substitute` order matters (specific values before the domain suffix and subnets).
- `.substitute.sh` scans the whole GitHub working copy including `.git/`.
- `eacer.docuscrypt` and `eacer.passman` pin amd64 although their CI builds multi-arch.
