# Traefik v3 as a docker-compose edge proxy (host-only access)
_Updated: 2026-10-28 · Status: adopted (2026-10-28, reviewer: verified in local demo) · Repos: compose infra stack for apps on a single VM (parity with the Kubernetes Traefik setup)_

## Question
How to run Traefik v3 as a standalone docker-compose "infra" stack on one Linux VM, so
that separate app compose projects are exposed through it (HTTP apps only) on `web` (:80)
and `websecure` (:443), and are reachable **only by their DNS name** (Host header / SNI).
Raw VM IP or unknown host must be refused on both entrypoints, without leaking the
default certificate. Decisions taken during the research:
- A known host is served on **both** entrypoints: plain HTTP on :80, HTTPS on :443.
  **No HTTP→HTTPS redirect.**
- Dashboard: hostname + **LAN IP allowlist** (CIDR from `.env`), no basic auth, never
  `api.insecure`.
- Reuse an existing self-signed wildcard cert (`*.<domain>` + `<domain>`) kept on the VM,
  not in git. Images must be multi-arch (amd64 + arm64).

## Recommendation
- **Image:** `traefik:v3.7.16` (latest stable, 2026-10-20). Pin by tag, and add the digest
  where practical. Multi-arch, incl. `linux/amd64` and `linux/arm64/v8`.
- **Static config in a mounted `traefik.yml`** (not CLI flags).
- **File provider for TLS only:** `providers.file.filename` set to a single `tls.yml`
  (certs, default store, default TLS options with `sniStrict: true`). Keep everything
  else (dashboard router, middlewares) out of it, in Docker labels. Reason: one invalid
  file in a watched directory makes Traefik drop the **whole** file-provider config,
  `sniStrict` and the cert included. That fails open (see Evidence).
- **Docker provider through a socket proxy:** `wollomatic/socket-proxy:1.13.2` (scratch
  image, regex allowlist per method, `-allowfrom=traefik`, non-root, read-only) on an
  `internal: true` network shared only with Traefik. `exposedByDefault: false`. There's no
  `providers.docker.network` in the static config, because static config can't read
  `.env`. Every router-bearing container sets the label
  `traefik.docker.network=${TRAEFIK_NETWORK:-proxy}` instead.
- **Shared network:** `${TRAEFIK_NETWORK:-proxy}` (default `proxy`, matching apps.md and
  `templates/app`). Create it once (`docker network create proxy`, optionally with a fixed
  `--subnet`). Every stack declares it `external: true` with
  `name: ${TRAEFIK_NETWORK:-proxy}`, so no `compose down` tries to remove it while others
  are attached.
- **Cert location from `.env`:** mount the host directory `${TLS_CERT_DIR}` read-only at
  `/certs`. Give Traefik the file names as env vars (`TLS_CERT_FILE`, `TLS_KEY_FILE`) and
  read them in `tls.yml` with Go templating (`{{ env "TLS_CERT_FILE" }}`). The fallback is
  the fixed names `tls.crt`/`tls.key`. _Templating is under verification in the local
  demo (amendment pending)._
- **No redirect.** `websecure` has `http.tls: {}`. `web` has no `redirections`.
- **App labels: two explicit routers per app** (`<app>` on `web`, `<app>-tls` on
  `websecure` with `tls=true`) that share one service. That behaviour is documented: a
  router with a `tls` section serves only HTTPS. A single router listed on
  `web,websecure` without a `tls` label also worked in the spike, because Traefik generated
  a plain `<app>` router on web and a `websecure-<app>` TLS router. That split isn't
  documented, so don't rely on it in a template.
- **Host-only refusal needs no extra routers:**
  - `sniStrict: true` refuses TLS handshakes with no SNI (any access by IP: clients
    never send an IP literal as SNI, RFC 6066 §3) or with an SNI no configured cert
    covers. TLS alert 112 `unrecognized_name`, no certificate sent.
  - Any request that matches no router gets Traefik's built-in **404** on both
    entrypoints. A catch-all `HostRegexp(.+)` priority-1 router is only needed for a
    custom error page.
- **Dashboard:** router on **`websecure` only**: `Host(${TRAEFIK_DASHBOARD_HOST})` →
  `api@internal`, middleware `ipAllowList.sourceRange=${DASHBOARD_ALLOW_CIDR}`. Defined as
  labels on the Traefik container, so compose interpolates `.env`. Don't put it on
  `web`: the allowlist doesn't protect plain-text traffic on the LAN, and HTTPS costs nothing here.
  Leave `ipStrategy` unset (it then uses the TCP peer address).
- **Health and logs:** `ping: {}` + healthcheck `traefik healthcheck --ping` (ping is on
  the internal `traefik` entrypoint :8080, never published). `log.level: INFO`,
  `accessLog: {}` to stdout (headers dropped by default), `json-file` rotation.
  `entryPoints.*.http.aliasHeadersStrategy: delete` (v3.7.12+ warns when it's unset).
  `core.strictTLSOptions: true`.

### Expected results (all confirmed in the spike, see Evidence)
| Request | Result |
|---|---|
| `https://<app>.<domain>/` (known host, SNI ok) | 200 from the app (`X-Forwarded-Proto: https`) |
| `http://<app>.<domain>/` (known host on :80) | 200 from the app over plain HTTP (`X-Forwarded-Proto: http`), no redirect |
| `https://<vm-ip>/` (no SNI), also with a forged `Host: <app>.<domain>` | TLS handshake refused, alert 112 `unrecognized_name`, no cert sent (curl exit 35) |
| TLS with an SNI outside the cert (`foo.example`) | Handshake refused, alert 112, no cert sent |
| `https://unknown.<domain>/` (SNI covered by the wildcard, no router) | Handshake OK (wildcard cert), **404** |
| `http://<vm-ip>/`, `http://` with a foreign Host, unknown `*.<domain>`, or HTTP/1.0 without Host | **404** |
| Dashboard via `https://traefik.<domain>/` from inside the CIDR | 200 |
| Dashboard from outside the CIDR (also with a forged `X-Forwarded-For`) | 403 |
| Dashboard via `http://traefik.<domain>/` (:80) | 404 (no router on web) |
| `:8080` from outside | connection refused (not published) |

The only thing an unknown name under the wildcard learns is the cert (and so the domain
it already used). Nothing leaks for raw-IP or foreign-name TLS.

### Infra stack (template)
`<stack-dir>/.env` (git-ignored; `.env.example` documents it)
```
TRAEFIK_DASHBOARD_HOST=traefik.<domain>
DASHBOARD_ALLOW_CIDR=<lan-cidr>            # comma-separated list allowed
DOCKER_GID=<docker-gid>                     # getent group docker | cut -d: -f3
SOCKET_PROXY_UID=65534                      # 0 only on Docker Desktop (socket owned by root)
TRAEFIK_NETWORK=proxy
TLS_CERT_DIR=<host-cert-dir>                # outside git, dir 0700, key 0600
TLS_CERT_FILE=tls.crt
TLS_KEY_FILE=tls.key
```

`<stack-dir>/compose.yml`
```yaml
name: traefik
services:
  socket-proxy:
    image: wollomatic/socket-proxy:1.13.2
    restart: unless-stopped
    user: "${SOCKET_PROXY_UID:-65534}:${DOCKER_GID:?set in .env}"
    read_only: true
    mem_limit: 64M
    cap_drop: [ALL]
    security_opt: ["no-new-privileges:true"]
    command:
      - "-loglevel=info"
      - "-listenip=0.0.0.0"
      - "-allowfrom=traefik"            # only the service named traefik may connect
      # verified minimal allowlist; wollomatic anchors the pattern itself (no ^/$), path only, no query string
      - "-allowGET=/v1\\.[0-9]{1,2}/(version|containers/json|containers/[0-9a-f]{12,64}/json|events)"
      - "-allowHEAD=/_ping"             # needed by Traefik >= 3.6.1
      - "-watchdoginterval=3600"
      - "-stoponwatchdog"
      - "-shutdowngracetime=5"
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock:ro
    networks: [socket]
  traefik:
    image: traefik:v3.7.16
    restart: unless-stopped
    depends_on: [socket-proxy]
    read_only: true
    security_opt: ["no-new-privileges:true"]
    ports: ["80:80", "443:443"]
    volumes:                            # mount directories, not single files (see Risks)
      - ./config:/etc/traefik:ro        # traefik.yml, tls.yml
      - ${TLS_CERT_DIR:?set in .env}:/certs:ro   # on the VM, outside git
    environment:
      TLS_CERT_FILE: ${TLS_CERT_FILE:-tls.crt}   # read by tls.yml via {{ env }}
      TLS_KEY_FILE: ${TLS_KEY_FILE:-tls.key}
    labels:
      traefik.enable: "true"
      traefik.docker.network: ${TRAEFIK_NETWORK:-proxy}
      traefik.http.routers.traefik-dashboard.rule: Host(`${TRAEFIK_DASHBOARD_HOST:?set in .env}`)
      traefik.http.routers.traefik-dashboard.entrypoints: websecure
      traefik.http.routers.traefik-dashboard.tls: "true"
      traefik.http.routers.traefik-dashboard.service: api@internal
      traefik.http.routers.traefik-dashboard.middlewares: traefik-dashboard-lan
      traefik.http.middlewares.traefik-dashboard-lan.ipallowlist.sourcerange: ${DASHBOARD_ALLOW_CIDR:?set in .env}
    healthcheck:
      test: ["CMD", "traefik", "healthcheck", "--ping"]
      interval: 30s
      timeout: 5s
      retries: 3
      start_period: 10s
    logging:
      driver: json-file
      options: { max-size: "10m", max-file: "3" }
    networks: [socket, proxy]
networks:
  socket:
    internal: true
  proxy:
    name: ${TRAEFIK_NETWORK:-proxy}
    external: true
```

`config/traefik.yml` (static)
```yaml
global: { checkNewVersion: false, sendAnonymousUsage: false }
log: { level: INFO }
accessLog: {}
ping: {}
api: { dashboard: true }            # no api.insecure
core: { strictTLSOptions: true }
entryPoints:
  web:
    address: ":80"
    http: { aliasHeadersStrategy: delete }      # no redirections: plain HTTP is served
  websecure:
    address: ":443"
    http: { tls: {}, aliasHeadersStrategy: delete }
providers:
  docker:
    endpoint: "tcp://socket-proxy:2375"
    exposedByDefault: false        # no `network:` here; set per container by label
  file:
    filename: /etc/traefik/tls.yml
    watch: true
```

`config/tls.yml` (dynamic, the only file-provider file; Go templating + Sprig `env` works
only in dynamic files, never in static config)
```yaml
tls:
  certificates:
    - certFile: /certs/{{ env "TLS_CERT_FILE" }}
      keyFile: /certs/{{ env "TLS_KEY_FILE" }}
  stores:
    default:
      defaultCertificate:
        certFile: /certs/{{ env "TLS_CERT_FILE" }}
        keyFile: /certs/{{ env "TLS_KEY_FILE" }}
  options:
    default:
      minVersion: VersionTLS12
      sniStrict: true
```

If templating fails verification, use the fixed names `/certs/tls.crt` and
`/certs/tls.key`, and name the files that way on the host. If an env var is empty, the
path becomes `/certs/` and the cert fails to load. Because of the fail-open behaviour below,
that breaks `sniStrict` too, so keep the compose defaults
(`${TLS_CERT_FILE:-tls.crt}`) and run the post-deploy check.

Certificate on the VM, in `${TLS_CERT_DIR}`: the cert 0644 and the key 0600 (owner root,
since the official image runs as root), directory 0700. Never commit them. Updating the cert
files reloads through the watched `tls.yml` only if that file changes too (touch it), or
recreate the container.

### App override (`docker-compose.traefik.yml`, per apps.md)
```yaml
services:
  app:
    networks: [default, proxy]
    labels:
      traefik.enable: "true"
      traefik.docker.network: ${TRAEFIK_NETWORK:-proxy}
      traefik.http.services.<app>.loadbalancer.server.port: "8080"
      # plain HTTP on :80
      traefik.http.routers.<app>.rule: Host(`<app>.<domain>`)
      traefik.http.routers.<app>.entrypoints: web
      traefik.http.routers.<app>.service: <app>
      # HTTPS on :443
      traefik.http.routers.<app>-tls.rule: Host(`<app>.<domain>`)
      traefik.http.routers.<app>-tls.entrypoints: websecure
      traefik.http.routers.<app>-tls.tls: "true"
      traefik.http.routers.<app>-tls.service: <app>
networks:
  proxy:
    name: ${TRAEFIK_NETWORK:-proxy}
    external: true
```
Run: `docker compose -f docker-compose.yml -f docker-compose.traefik.yml up -d`. The app
publishes no host ports in this mode. Router, service and middleware names are global per Docker host: a duplicate with a different
configuration makes Traefik drop **both** definitions ("defined multiple times with
different configurations"). Prefix them with the app/stack name. Because :80 is served, apps must decide `Secure` cookies and absolute URLs from
`X-Forwarded-Proto` (apps.md already requires that) and trust it only from the
`proxy` subnet (`TRUSTED_PROXIES`). A fixed `--subnet` keeps that value stable.

## Alternatives considered
- **Direct socket mount (`/var/run/docker.sock:ro`)**: `:ro` only stops writes to the
  socket file, the API stays fully usable (root-equivalent if Traefik is compromised).
  Rejected as the default.
- **Tecnativa docker-socket-proxy (`v0.5.0`, HAProxy/Alpine, Apache-2.0, multi-arch)**:
  the proxy the Traefik docs name. Coarser section toggles (`CONTAINERS=1`), README run
  example uses `--privileged`, no documented non-root/read-only, fewer releases. Second choice.
- **wollomatic/socket-proxy (chosen)**: MIT (some files Apache-2.0), scratch image,
  method+path regex allowlist, source-host allowlist, watchdog; amd64/arm64/arm/v7.
- **Single router on `web,websecure`** (no `tls` label, entrypoint `http.tls` does it):
  works on v3.7.16 (spike: Traefik generated `whoami@docker` [web, plain] and
  `websecure-whoami@docker` [websecure, tls]), but that split isn't documented. Two
  explicit routers cost four lines and rely only on documented behaviour.
- **HTTP→HTTPS redirect** (superseded by the decision to serve :80): the entrypoint-level
  `redirections` adds a match-all router, so raw IP and foreign hosts get
  `301 → https://<that-host>/` (spike). If a redirect is ever wanted, use a domain-scoped
  file router (`HostRegexp(^(.+\.)?<domain>$)` + `redirectScheme` + `noop@internal`),
  which was spiked: IP/foreign → 404.
- **Basic auth on the dashboard** (superseded): `basicAuth.usersFile` worked (401/200).
- **`sniStrict: false`**: the handshake by IP completes and serves the wildcard cert
  (spike: `subject=CN=*.spike.test`), which leaks the domain. Rejected.
- **File provider on a directory with several files**: convenient, but fail-open on any
  parse error (below). Use `filename` for TLS, or validate before deploy.

## Evidence
Versions checked 2026-10-28 (GitHub releases API + `docker buildx imagetools inspect`):
- traefik `v3.7.16` (2026-10-20; v3.6.25 2026-07-31; v2.11.60): amd64, arm64/v8, arm/v6, ppc64le, riscv64, s390x.
- wollomatic/socket-proxy `1.13.2` (2026-10-24): amd64, arm64, arm/v7.
- tecnativa/docker-socket-proxy `v0.5.0` (2026-07-27): 386, amd64, arm64, arm/v6, v7, v8, ppc64le, s390x.

Sources:
- TLS options, `sniStrict` (refuses clients with no `server_name` or one matching no
  cert; "the default certificate is irrelevant on that matter"): https://doc.traefik.io/traefik/reference/routing-configuration/http/tls/tls-options/
- Docker provider (`exposedByDefault`, `network`, `endpoint`, socket security, filtering
  proxy): https://doc.traefik.io/traefik/reference/install-configuration/providers/docker/
- EntryPoints (`http.redirections` defaults, `http.tls` "Enable TLS on every router
  attached", a router `tls` section replaces it, `aliasHeadersStrategy` keep/delete/reject,
  `forwardedHeaders.trustedIPs`): https://doc.traefik.io/traefik/reference/install-configuration/entrypoints/
- Rules and priority (priority = rule length, `Host(*.example.com)` wildcard):
  https://doc.traefik.io/traefik/reference/routing-configuration/http/routing/rules-and-priority/
- IPAllowList middleware (`sourceRange`, `ipStrategy.depth`, `excludedIPs`):
  https://doc.traefik.io/traefik/reference/routing-configuration/http/middlewares/ipallowlist/
- File provider Go templating (dynamic files only, Sprig functions; mount the parent
  directory so watch works): https://doc.traefik.io/traefik/v3.4/providers/file/
- Logs/access logs: https://doc.traefik.io/traefik/reference/install-configuration/observability/logs-and-accesslogs/
- Migration v3 (v3.6.16 Docker API ≥ 1.40; v3.7.11 `core.strictTLSOptions`; v3.7.12
  `aliasHeadersStrategy`): https://doc.traefik.io/traefik/migrate/v3/
- https://github.com/traefik/traefik/releases ·
  https://github.com/wollomatic/socket-proxy (Traefik example, `-allowHEAD=/_ping` for ≥ 3.6.1) ·
  https://github.com/Tecnativa/docker-socket-proxy

Spike: Docker 29.9.1 (Docker Desktop, amd64), isolated projects `spike-traefik` and
`spike-app`, host ports 18480/18443, throwaway `*.spike.test` cert, `traefik/whoami`
in a separate project on an external network. Final config as above (two routers, labels
dashboard with allowlist from `.env`):
```
HTTPS known host                         200   (X-Forwarded-Proto: https)
HTTP known host                          200   (X-Forwarded-Proto: http)
HTTPS by IP (no SNI) / + Host header     curl exit 35 (alert 112)
HTTPS foreign SNI                        curl exit 35
HTTPS unknown name under wildcard        404
HTTP by IP / foreign Host / unknown name / HTTP/1.0 no Host   404 / 404 / 404 / 404
Dashboard HTTPS, CIDR not matching       403   (also 403 with spoofed X-Forwarded-For)
Dashboard HTTPS, CIDR matching           200
Dashboard on :80                         404
API routers: whoami@docker [web] plain · whoami-tls@docker [websecure] tls · dashboard@docker [websecure] tls
ipStrategy.depth=1 + spoofed XFF         403 (entrypoint drops untrusted XFF first)
--- earlier variants
entrypoint redirect on web: HTTP by IP -> 301 https://127.0.0.1/ ; Host evil.example -> 301 https://evil.example/
sniStrict=false: s_client -noservername -> subject=CN=*.spike.test ; HTTPS by IP -> 404
invalid file in dynamic dir ("http cannot be a standalone element"): HTTPS by IP -> 404 and
  served cert = "TRAEFIK DEFAULT CERT" (sniStrict and the wildcard cert silently gone)
```
Everything was torn down afterwards (containers, networks; helper image removed).

## Risks and open questions
- **Socket-proxy allowlist too broad in the upstream example (reviewer finding M1)**:
  `containers/.*` also allows GET on `containers/<id>/archive` (file contents),
  `/logs`, `/top`, `/export` and `attach/ws`. Anchor and narrow it to what the Docker
  provider reads (verified 2026-10-28):
  `-allowGET=/v1\.[0-9]{1,2}/(version|containers/json|containers/[0-9a-f]{12,64}/json|events)`
  (+ `-allowHEAD=/_ping`). Don't add `^`/`$`: wollomatic anchors patterns itself (README).
  It matches the path only, not the query string. In compose YAML the backslash is written `\\`.
  Verified: `version`, `containers/json`, `containers/<id>/json` and `events` (with
  filters) return 200; `archive`, `logs`, `top`, `export` return 403. Traefik still picks
  up restarted containers.
- **Global names / shared host**: router, service and middleware names (Docker labels) are
  global per Docker host. Duplicates with different config drop both definitions. Use
  unique, prefixed names (e.g. `traefik-dashboard`, `<app>`, `<app>-tls`). Run smoke
  tests on a dev machine, never on a host next to production Traefik/apps, where a test
  stack's labels could collide with or shadow real routers.
- **Unreadable key fails open, while the healthcheck stays green (reviewer finding L5)**:
  if Traefik can't read the key (e.g. the container runs with `cap_drop: [ALL]`, so root
  has no `CAP_DAC_OVERRIDE`, and the key isn't owned by root), the cert fails to load.
  Traefik logs an error, serves its generated default cert, and `sniStrict` is lost with
  it, yet `traefik healthcheck --ping` still reports healthy. Key root-owned 0600. The only
  real check is after deploy: `openssl s_client -connect <vm-ip>:443 -noservername` must
  fail with alert 112, and `-servername <app>.<domain>` must show the wildcard subject
  (not `TRAEFIK DEFAULT CERT`).
- **Single-label domains and wildcards**: browsers and TLS libraries reject a wildcard
  directly under a single-label name (`*.<tld>`-style, e.g. `*.lan`), as RFC 6125 §6.4.3
  and CA/B rules treat it like a public-suffix wildcard. Use a two-label internal zone
  (`*.home.<tld>`, ideally under a domain you own, or `home.arpa`), or list explicit SANs
  per host.
- **File provider fails open**: a parse error in any file in a watched directory drops
  the provider's entire config (TLS options and certs included). Traefik keeps running and
  serves its generated cert without `sniStrict`. Hence a single `filename`, YAML lint
  before deploy, and a post-deploy check (`openssl s_client -connect <vm-ip>:443 -noservername`
  must fail with alert 112).
- **ipAllowList pitfalls**:
  - With no `ipStrategy`, it checks the TCP peer address (`RemoteAddr`). That's correct
    when clients reach Traefik directly.
  - `ipStrategy.depth`/`excludedIPs` make it read `X-Forwarded-For`. That's safe only
    while the entrypoint discards untrusted XFF, which is the default. Setting
    `forwardedHeaders.insecure: true`, or `trustedIPs` that include client ranges,
    makes the allowlist spoofable with a header. Only set `ipStrategy` when a real proxy
    or LB sits in front, and then trust only that proxy.
  - The peer address must be the real client. On a Linux VM with Docker's default
    iptables DNAT, IPv4 clients keep their source IP. With `userland-proxy` paths
    (IPv6 published ports, hairpin from the host itself, Docker Desktop) the peer shows
    up as the bridge gateway (`172.x.0.1` in the spike). An allowlist containing the Docker
    bridge range is then allow-all, and a LAN-only CIDR blocks everyone. Check
    `ClientHost` in the access log from a LAN machine after deploy.
- **Plain HTTP on :80** carries everything in clear text on the LAN (cookies, logins).
  Apps that need it can add their own redirect router later.
- **Single-file bind mounts break on editor/sed replacement** (inode change → container
  fails to restart: `error mounting ... no such file or directory`). Mount directories.
- Static config changes need `docker compose up -d --force-recreate traefik`.
- **Clients without SNI** (old clients, probes hitting the IP) fail on :443. Probe by name.
- **SNI/Host mismatch**: a client can open TLS for `a.<domain>` and send `Host: b.<domain>`,
  and it is routed to b. This is harmless while every router shares the default TLS options
  and protection sits on the router (the dashboard allowlist still applies).
- **Socket proxy uid**: `${SOCKET_PROXY_UID:-65534}:${DOCKER_GID}`. Use `0:0` only on
  Docker Desktop, where the spike ran it that way. On a Linux VM, `65534:<docker-gid>`
  follows the proxy's README (unverified here).
- **Go templating in `tls.yml`** (`{{ env "..." }}`) comes from the v3 file-provider docs
  (dynamic files only, Sprig functions), but this spike didn't exercise it. The local demo is
  verifying it, and the fallback is fixed file names.
- Docker Engine API ≥ 1.40 is required since Traefik v3.6.16.
- ACME is out of scope. Switching later means a `certResolver` instead of the file cert.

### Proposed standard text (for `standards/containers.md`, section "Traefik on a compose host")
- One infra compose stack runs `traefik:v3.x.y` (pinned) with the Docker provider
  (`exposedByDefault: false`) behind `wollomatic/socket-proxy` on an internal network;
  never mount the Docker socket into Traefik directly.
- Apps join the pre-created external network `${TRAEFIK_NETWORK:-proxy}` (label
  `traefik.docker.network=${TRAEFIK_NETWORK:-proxy}`; no `providers.docker.network` in the
  static config) only through their
  `docker-compose.traefik.yml` override, with two routers on one service: `<app>` on `web`
  and `<app>-tls` on `websecure` with `tls=true`, both `Host(<app>.<domain>)`. In that mode
  they publish no host ports.
- Host-only access: `tls.options.default.sniStrict: true` in a single file-provider file
  (`providers.file.filename`) plus Traefik's default 404 for unmatched hosts. No
  match-all routers or entrypoint-level redirects. After deploy, check that
  `openssl s_client -connect <vm-ip>:443 -noservername` fails and `curl http://<vm-ip>/` returns 404.
- Certificates live on the host outside git, mounted read-only as a directory; key
  root-owned 0600. Wildcards need a two-label zone (no `*.<single-label>`), else explicit SANs.
- Router/service/middleware names are host-global: prefix them; smoke-test on a dev host.
- Socket proxy allowlist is anchored and minimal (no `containers/.*`).
- Dashboard only via a `Host()` router on `websecure` with `ipAllowList` (CIDR from
  `.env`, no `ipStrategy` unless behind a trusted proxy), never `api.insecure`.
- Healthcheck `traefik healthcheck --ping`; `log.level: INFO`; access logs to stdout.
