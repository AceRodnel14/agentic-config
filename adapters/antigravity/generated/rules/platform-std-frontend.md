---
trigger: model_decision
description: "React, TypeScript, and Vite UIs or plain HTML, CSS, and JS UIs for ESP devices"
---

# Frontend standards

## Web apps in front of Go APIs (default)
- React + TypeScript, built with Vite, `npm` with a committed lockfile.
- Serve the built `dist/` from the Go binary with `embed`, or as its own nginx
  container when the frontend deploys separately.
- Keep a typed API client in one place; it must match the backend contract.
- TypeScript is pinned `~6.0` because typescript-eslint 8.x supports only `<6.1`; revisit
  when typescript-eslint supports TS 7.
- Lint with ESLint and type-check with `tsc --noEmit`; tests with Vitest
  (component or smoke). Tests and dev dependencies never reach `dist/` or the image.
- Handle loading and error states; keep the bundle small (check `vite build` output).
- Theme with semantic CSS custom properties and a paired `{ light, dark }` `#rrggbb` hex
  palette (`DEFAULT_PALETTE` in `theme.ts`, kept in sync with `styles.css` and verified for
  WCAG AA `>= 4.5:1` contrast in Vitest). Support `default` (reads same-origin
  `/.well-known/theme.json`, overridable domain-wide at the reverse proxy) plus per-app
  `light`/`dark`/`auto` overrides and user `#rrggbb` hex colour selection (swatches + custom picker).
- Respect `Content-Security-Policy` (`default-src 'self'; style-src 'self'`): no external font
  or icon CDNs (use system font stacks unless self-hosted fonts are requested), and no inline
  `style={{ ... }}` attributes (set runtime CSS variables via CSSOM `style.setProperty`, and use
  inline SVG `fill` for colour swatches).
- Show the app name and release version (`<app-name> v<version>`, e.g. `passman v1.3.0`) at the
  bottom of the upper-right dropdown (the signed-in user dropdown, or the `Menu` dropdown in
  apps without accounts) as a non-interactive muted footer row separated by a divider line,
  sourced from the app's release version so it stays in sync on releases.

## ESP / microcontroller UIs
- Plain HTML, CSS and vanilla JS only; no framework or build step unless the repo has one.
- Keep pages tiny (they live in flash): inline small assets, gzip if the firmware supports it.
- Talk to the device through simple JSON endpoints; no external CDN dependencies,
  since the device may be offline.
