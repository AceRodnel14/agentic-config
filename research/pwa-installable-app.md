# Installable web app (PWA) without a service worker
_Updated: 2026-11-18 · Status: adopted · Repos: passman_

## Question
Make a self-hosted Go-embedded SPA (password manager, HTTPS-only behind a reverse proxy) installable on desktop and mobile, opening in its own window, with no offline caching of app or API data.

## Recommendation
Manifest + icons + a few `<head>` tags. No service worker.
- Chrome/Edge desktop and Android: installable with a manifest (name or short_name, 192 and 512 PNG icons, start_url, display standalone) over HTTPS. A service worker with a fetch handler stopped being required for the install prompt (Chrome 108 desktop, ~112 Android; Edge follows Chromium). Safari (macOS 14+ "Add to Dock", iOS 16.4+ manifest support) never needed one. Firefox desktop has no PWA install (Windows "taskbar tabs" is only a pinned window, no manifest needed); Firefox Android installs from the manifest. These come from release notes/docs I know; not re-fetched in this session.
- Name it `manifest.json`: Go's builtin mime table maps `.json` to `application/json` (spiked: `.json` -> "application/json", `.webmanifest` -> ""). `.webmanifest` only works if the container has /etc/mime.types with it; otherwise no Content-Type is set (spaHandler skips it) and Go sniffs text/plain, and with nosniff Chrome may reject it. Chrome accepts application/json for manifests. No Go change needed.
- CSP: no change. Manifest fetch falls under default-src 'self' (no manifest-src set); icons are same-origin images (img-src 'self').
- Icons (committed PNGs, no build dependency): icon-192.png, icon-512.png (purpose "any"), icon-maskable-512.png (separate entry, purpose "maskable"), apple-touch-icon.png 180x180. Windows needs nothing extra (uses the manifest icons). Do not combine "any maskable" in one entry.

Manifest (suggested):
```json
{
  "id": "/",
  "name": "passman",
  "short_name": "passman",
  "start_url": "/",
  "scope": "/",
  "display": "standalone",
  "theme_color": "#f1f6f9",
  "background_color": "#f1f6f9",
  "icons": [
    {"src": "/icon-192.png", "sizes": "192x192", "type": "image/png"},
    {"src": "/icon-512.png", "sizes": "512x512", "type": "image/png"},
    {"src": "/icon-maskable-512.png", "sizes": "512x512", "type": "image/png", "purpose": "maskable"}
  ]
}
```
(hex = approx. of --bg hsl(201 42% 96%); dark --bg hsl(201 28% 8%) is approx #0f161a.)

index.html additions:
```html
<link rel="manifest" href="/manifest.json" />
<link rel="apple-touch-icon" href="/apple-touch-icon.png" />
<meta name="theme-color" content="#f1f6f9" media="(prefers-color-scheme: light)" />
<meta name="theme-color" content="#0f161a" media="(prefers-color-scheme: dark)" />
```
Put the icons and manifest in web/public/ (Vite copies them to dist, which is embedded; Dockerfile already copies web/). Check dist contains them: spaHandler returns index.html with 200 for any missing file, so a missing manifest looks like a JSON parse error, not a 404.

Icon generation (one-off, tools present: rsvg-convert, ImageMagick `magick`; no inkscape). Spiked and verified sizes:
```
rsvg-convert -w 192 -h 192 favicon.svg -o icon-192.png
rsvg-convert -w 512 -h 512 favicon.svg -o icon-512.png          # transparent, "any"
rsvg-convert -w 180 -h 180 -b white favicon.svg -o apple-touch-icon.png   # iOS fills transparency with black, so give it a solid bg
rsvg-convert -w 338 -h 338 favicon.svg -o g.png                 # glyph = 66% of 512, inside the 80% safe zone
magick -size 512x512 xc:white g.png -gravity center -composite -strip icon-maskable-512.png
```
Spike output in the session scratchpad (icons/): 192x192, 512x512, 180x180, 512x512 maskable (mean luminance 0.88: glyph centred on white). Note: do not embed the SVG via `<image href>` in an SVG wrapper; rsvg silently drew a blank square (1.9 KB). The magick composite works. The glyph is a single-colour blue (#0a69c7) shape; background for the maskable/apple icon is a choice (white or the theme bg).

## Alternatives considered
- Service worker with an empty/network-only fetch handler: not required for install in current Chromium; adds a file, a cache-lifecycle risk and a CSP/scope surface for a vault. Rejected.
- manifest.webmanifest: the spec-recommended name, but needs Go/system mime support; manifest.json avoids touching server.go.
- vite-plugin-pwa / pwa-asset-generator: new build dependency, and generates a SW by default. Rejected.
- Adding mime.AddExtensionType(".webmanifest", ...) in Go: a small code change that buys nothing here.

## Evidence
- Spike: `mime.TypeByExtension` on Go 1.26.7: .json="application/json", .webmanifest="", .png="image/png", .svg="image/svg+xml". Container /etc/mime.types exists on this host only; the runtime image is likely minimal.
- Repo facts read: spaHandler (server.go ~L216-247) sets Content-Type only if mime returns non-empty; session cookie Path=/, HttpOnly, Secure (config), SameSite=Lax (auth.go L65-71); the only external link is `target="_blank" rel="noopener noreferrer"` (Details.svelte L57); theme-init.js sets data-theme from localStorage `passman.theme` (auto/light/dark).
- Docs (cite; known, not re-fetched): https://web.dev/articles/install-criteria ; https://developer.chrome.com/blog/improved-pwa-install ; https://developer.mozilla.org/en-US/docs/Web/Progressive_web_apps/Guides/Making_PWAs_installable ; https://developer.mozilla.org/en-US/docs/Web/Manifest ; https://webkit.org/blog/14445/webkit-features-in-safari-17-2/ and https://webkit.org/blog/13878/web-push-for-web-apps-on-ios-and-ipados/ (Safari web-app manifest support) ; https://web.dev/articles/maskable-icon (safe zone: 80% centre circle).

## Risks and open questions
- Gotchas: (1) In-app theme toggle (auto/light/dark) cannot be tracked by the static theme-color metas, which follow the OS only; acceptable. Optionally theme-init.js could set the meta from the stored mode; not recommended (extra code). (2) The manifest is fetched without credentials by default; if Traefik puts forward-auth/basic auth in front of the whole host, the manifest request gets 401 and install fails: add `crossorigin="use-credentials"` to the link. Unverified for this deployment, ask the user. (3) Cookies: Chrome/Edge standalone windows share the browser cookie jar (stay logged in); iOS Home Screen apps have separate storage from Safari, so a fresh login there. SameSite=Lax is fine (same-origin navigations). (4) External links with target=_blank open in the browser or a small in-app browser window; no change. (5) Updating icons/manifest later: no cache headers on these (browsers revalidate); the installed app refreshes the manifest on its own schedule. (6) Without a SW, installed apps show the browser's offline error when the server is down: intended for a vault.
- Not verified on real devices; confirm with Chrome DevTools > Application > Manifest ("Installability") and Lighthouse after the change, and iOS/macOS Safari by hand.
- Would change the recommendation: a wish for offline use or push (then a SW, with an explicit no-cache for /api and vault routes).

## Proposed standard
Not needed as a standard yet; optional one-liner for a frontend standards file: "Installable web apps: manifest.json (not .webmanifest, Go mime) + committed PNG icons incl. maskable; no service worker unless offline is a requirement."
