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

## ESP / microcontroller UIs
- Plain HTML, CSS and vanilla JS only; no framework or build step unless the repo has one.
- Keep pages tiny (they live in flash): inline small assets, gzip if the firmware supports it.
- Talk to the device through simple JSON endpoints; no external CDN dependencies,
  since the device may be offline.
