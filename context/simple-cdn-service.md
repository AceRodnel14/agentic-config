# simple-cdn-service
_Last checkpoint: 2026-12-15_

## Session summary

Small nginx container for serving static files from a mounted volume. entrypoint.sh renders
nginx.conf.template. Check Docker Compose, docker build --check ., ShellCheck, and nginx
startup in an isolated container after changes. Network access is controlled by the
allowlist, and files in the secured folder additionally require a URL key.

## Purpose
Minimal static-file CDN: a plain nginx container that serves files (images etc.) from a mounted folder.
Everything is LAN-restricted. Files under `/secured/` additionally need a secret key in the URL (`?key=`),
so automations can fetch them without any interaction. No frontend; the root page is nginx's autoindex.

## Stack and layout
- `Dockerfile`: `FROM nginx:latest`, copies the template, entrypoint and `assets/favicon.ico`.
- `entrypoint.sh` (POSIX sh, runs under dash): builds `allow` lines from `ALLOWED_LAN`, validates
  `SECURED_KEY`, renders `nginx.conf.template` with an explicit `envsubst` variable list into
  `/etc/nginx/conf.d/default.conf`, then `exec nginx`.
- `nginx.conf.template`: `log_format secured`, `map $arg_key $secured_key_ok`, a server for `${SERVER_NAME}`
  (`location = /favicon.ico`, `location ^~ /secured/`, `location /`) and a `default_server` returning 403.
- `assets/favicon.svg` (hand-written source) and `assets/favicon.ico` (16/32/48 px, generated from it and committed).
- `docker-compose.yml`, `.env.example` (SECURED_KEY placeholder), `README.md` (usage docs).
- `.gitlab-ci.yml`: includes shared templates `sync_to_github` and `build_container_images_all` from the gitlab-actions project.

## How to build, test, run
- Build: `docker build -t simple-cdn-service:test .`
- Run: `docker run --rm -p <port>:80 -e SERVER_NAME=cdn.example.com -e ALLOWED_LAN=<lan-cidr> -e SECURED_KEY=$(openssl rand -hex 32) -v ./static:/usr/share/nginx/html:ro simple-cdn-service:test`
- Test with curl: always send `-H 'Host: <SERVER_NAME>'` (other hosts hit default_server → 403); simulate the client
  with `-H 'X-Forwarded-For: <ip>'` (works because real_ip trusts any source); use `--path-as-is` for traversal cases.
- Lint: `shellcheck entrypoint.sh`, `yamllint -d relaxed docker-compose.yml` (both have pre-existing findings).
- Regenerate the favicon: command in `README.md` (rsvg-convert per size, then `magick` into one ICO).
- Compose has a fixed `image:` tag and no `build:`; for local tests use `docker run` or an override.

## Deploy target
- Multi-arch image built and pushed by CI (gitlab-actions `build_container_images_all`) as
  `<dockerhub-user>/simple-cdn-service`; compose currently references a date-style tag.
- Runs in Kubernetes (manifests live in a separate repo, not here) behind an ingress; also usable via compose.
- Env: `SERVER_NAME` (one or more space-separated host names or wildcards, e.g. `"cdn.example.com cdn2.example.com"`; rendered verbatim into `server_name`, so several domains need no code change, only an Ingress rule per host), `ALLOWED_LAN` (space-separated CIDRs), `SECURED_KEY` (from a K8s Secret via `secretKeyRef`).

## Conventions
- Line endings: `nginx.conf.template`, `Dockerfile`, `docker-compose.yml`, `.gitlab-ci.yml` are CRLF;
  `entrypoint.sh` and `README.md` are LF. Keep each file's endings, no whole-file conversions.
- `entrypoint.sh` must be mode 100755 in git (it was 100644 before 2026-11 and the image failed to start).
- Keep the `envsubst` variable list explicit so nginx `$` variables survive.
- No secrets in git: compose uses `${SECURED_KEY:-}`, `.env` is gitignored.

## Decisions and rationale
- `/secured/` uses a URL key, not Basic Auth: the user wants no username and no prompt, for automations.
- Key: 32–128 chars of `[A-Za-z0-9_-]`, whole-string `case` check (grep per line allowed a newline injection).
  Invalid → exit 1 without echoing the key. Unset → starts, all of `/secured/` returns 403 (fail-closed).
- Key match is a case-sensitive regex map entry `"~^<key>$" 1;`; a plain map string is case-insensitive.
- Missing/wrong key → 403 (same as outside-LAN, so no oracle). `try_files $uri =404` + `autoindex off`:
  folder URLs and missing files return 404 with the key, and the key never reaches error.log from the LAN.
- Access log for `/secured/` uses `$uri` (no query string).
- `/secured/` still requires `ALLOWED_LAN` too.
- Favicon: real ICO served at `/favicon.ico` (browsers ignore SVG there without a `<link>`), baked into
  `/usr/share/nginx/brand/` because the html root is volume-mounted; always the built-in one, LAN-only.

## Current work

- MR !1 added secured URLs and the built-in favicon. MR !2 switched publishing to the shared
  Docker Hub and GitHub mirror jobs. Both are merged.
- Main has no numbered release file. The local changelog proposes 0.2.0 and records the
  reporting-only work under it. Local CI adds configuration lint and advisory Trivy scans.

## Gotchas
- The correct key used from outside `ALLOWED_LAN` is written to error.log ("access forbidden by rule"); accepted.
- Ingress/proxy logs and browser history keep full URLs, including the key.
- nginx accepts the query parameter name in any case (`?KEY=` works); only the value is the secret.
- Existing content in a `secured/` folder becomes 403 until `SECURED_KEY` is set.
- The MR pipeline may show 0 jobs, since shared CI skips `ai/` branch pipelines and there is no lint template.
