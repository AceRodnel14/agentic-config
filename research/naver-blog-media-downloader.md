# Naver Blog (blog.naver.com, m.blog.naver.com) support in a Chrome MV3 media downloader
_Updated: 2026-11-07 · Status: adopted · Repos: chrome-extensions (media-downloader)_

## Decisions (adopted and built, 2026-11-07; these override the text below where they differ)
- Site id `naver-blog` (`MDSettings.SITES`), content script `sites/naver-blog.js` (not `naver`; later Naver sites get their own id/file).
- Website token in filenames: `naver` (from `MDSettings.websiteName`); folder `blog.naver.com` (`hosts[0]`).
- Filename date: UTC (`MDSettings.formatDate`), like the other sites, although the page shows KST; `takenAt` is the post epoch in seconds.
- Always add the picture's 0-based position as `_<n>`, one picture per click.
- Photos only (no stickers, GIF or video); `MDSettings.postTime` is never used.
- No new permissions: no `host_permissions` entries, only the content-script matches for `blog.naver.com` and `m.blog.naver.com`.

## Question
How can a plain-JS MV3 extension add Naver Blog posts (desktop and mobile web): a download button per picture
(one picture per click, no new tabs), username = blog id from the URL, the post's own publish time for the date,
the highest-quality image, handling of the desktop iframe layout, and which permissions/Referer rules apply?
Scope: photos only; videos, GIFs, stickers and other Naver sites come later.

## Recommendation
Everything needed is already in the page the user is looking at; no extra request, no API, no signing, no host
permission for the downloads.

- Content script `sites/naver-blog.js` (settings.js, report.js first, like the other sites). Matches:
  `https://blog.naver.com/*` and `https://m.blog.naver.com/*`, with `"all_frames": true`.
  - Desktop `blog.naver.com/<blogId>/<logNo>` is only a frameset page; the post lives in `iframe#mainFrame`, same origin
    (`blog.naver.com`), URL `/PostView.naver?blogId=<blogId>&logNo=<logNo>&...`. With `all_frames` the script runs in the
    top frame and in that frame (plus some `about:blank` helper frames, which a manifest match does not inject into
    because `match_about_blank` is off). Do nothing unless `document.querySelector(".se-viewer .se-main-container")`
    exists, so the empty frameset and the list page (`/PostList.naver`, titles only, no body) stay inert. Each click on a post
    in a list is a full navigation of the iframe to a new `PostView.naver`, so the script is injected again; no SPA
    handling is needed on desktop. The same `PostView.naver?blogId=&logNo=` URL also works as a top-level page (search results link
    to it), so key off the document, not the frame.
  - `m.blog.naver.com/<blogId>/<logNo>` is a normal server-rendered top-level page, same `.se-viewer` markup (verified live: no frames).
- Pictures: for each `.se-main-container a.__se_image_link[data-linkdata]` (covers plain `se-image`, `se-imageStrip`, `se-imageGroup`
  components; stickers use `se-sticker` and a different host, so they are excluded automatically) parse the JSON attribute:
  `src` = clean URL without `?type`, `originalWidth`, `originalHeight`, `fileSize` (mobile; desktop lacks fileSize). Do NOT use `<img src>`:
  it is `?type=w80_blur` until lazy-loaded and a smaller type (`w773` desktop, `w400`/`w800` mobile) afterwards.
  Put the button in the `.se-module-image` wrapper (position relative), `stopPropagation` on pointer events because the
  surrounding `<a href="#" onclick="return false">` opens Naver's image layer; the page injects images lazily, so use the MutationObserver pattern.
- URL rewrite: take `src`, replace the host with `postfiles.pstatic.net` (mobile `src` is on `mblogthumb-phinf.pstatic.net`, which does
  not serve `w3840`; desktop `src` is already `postfiles`), keep the path as is, append `?type=w3840`. Result is the same bytes on desktop and mobile.
- Extension: from the last path segment, lowercased, `jpeg` -> `jpg`; `png` stays png. Seen: `.jpg`, `.JPG`, `.JPEG`, `.png` (see matrix below). Content-Type matched the extension on every sample.
- Username: `blogId` from the URL: desktop frame `URLSearchParams(location.search).get("blogId")` (or path `/<id>/<logNo>` when top-level), mobile path `/<id>/<logNo>`. `logNo` is the post id (not needed in the name).
- Date (publish time, epoch ms, no parsing of the localized text):
  - Desktop (PostView): inline script `var postWriteDate = "<ms>";` -> regex over `document.scripts[*].textContent` (page globals are not visible from the isolated world).
  - Mobile: DOM attribute `#_post_property[addDate]` (`display:none` div) = ms. Also `<script>` `baParams.postWriteDate = '<ms>'`.
  - Fallback: visible text `.se_publishDate` (desktop) / `.blog_date .txt` (mobile), format `YYYY. M. D. HH:mm`, KST (UTC+9) (parse as `+09:00`). Minute precision, and recent posts may show relative text, so use only as a fallback.
  - Verified: epoch converts to exactly the displayed KST time on both layouts (epoch ms / 1000 in KST equals the shown `YYYY. M. D. HH:mm`, checked on 3 posts).
  - Do not call `MDSettings.postTime`. `takenAt = floor(ms/1000)`; `createdDate = MDSettings.formatDate(ms)` (UTC ISO, like the other sites; say so to the user, since the page shows KST).
- Naming: `MDSettings.SITES` entry `{ id: "naver-blog", name: "Naver Blog", hosts: ["blog.naver.com", "m.blog.naver.com"] }`. `siteFolder` uses `hosts[0]` -> folder `blog.naver.com`;
  `MDSettings.websiteName(location.hostname)` already returns `naver` for both hosts (no change to `TWO_PART_SUFFIXES`) -> token `naver`, e.g.
  `<save>/blog.naver.com/<blogId>_--naver--_2023-03-30T050012.063Z_3.jpg`. Because one click saves one picture, always add the picture's 0-based position in the post as `_<n>`
  (unlike carousels, a single-file click would otherwise overwrite/uniquify identically named files of the same post). Count positions over all images in document order.
- Manifest: no new `host_permissions` for the downloads (`chrome.downloads` of CDN URLs needs none; no Referer is sent and none is needed). Add `https://postfiles.pstatic.net/*` only if
  a background `fetch`/probe is wanted (the CDN sends no CORS headers, so a content-script fetch would fail but a background fetch with host permission works).
  The content script match patterns are the only new permission-like entries. `README`/`context.md` per the docs-sweep rule: new section, `MDSettings.VARIABLES.website` text, Enabled websites list.

## Alternatives considered
- Parse `<img src>` / `data-lazy-src`: lazy, size-dependent, `w80_blur` placeholder until scrolled; `data-linkdata.src` is stable.
- Open the PostView URL in a new tab or fetch it: unnecessary, and the user forbade extra tabs. Everything is in the loaded DOM.
- Match only `https://blog.naver.com/PostView.naver*`: skips the frameset (good) but misses nothing on desktop; `all_frames` on the whole host plus a DOM guard is more robust against URL variants (`/PostView.nhn`, `?Redirect=Log&logNo=`). Either works; the DOM guard is needed anyway.
- Call a blog API: none needed; no signing, no login required for public posts.
- Original upload: not reachable (below). `w3840` is the ceiling.

## Evidence
All checks on 2026-11-07 with curl (no cookies) and a Linux Chrome 156 over CDP; 6 public posts (1 desktop, 5 mobile), 1 request per page, no crawling.
- Server-rendered HTML, no login: `blog.naver.com/<id>/<logNo>` returns a ~2.8 KB frameset with `<iframe id="mainFrame" name="mainFrame" src="/PostView.naver?blogId=..&logNo=..&redirect=Dlog&widgetTypeCall=true&noTrackingCode=true&directAccess=false">`.
  The mobile page is ~85-250 KB with the full post. Live frame tree: top frame + `mainFrame` (same origin) + ~8 `about:blank` helper frames named `padding`, `layeredframe`, etc.
- Components seen in the 6 posts: `se-documentTitle`, `se-text`, `se-image`, `se-imageStrip`, `se-imageGroup`, `se-quotation`, `se-horizontalLine`, `se-oglink`, `se-sticker`. No video component (`se-video`, `v2_video`) in any of them.
  Image counts per post: 8 to 33.
- Image type matrix over all 6 posts (path = `/<date>/<hash>/<hash>.<DIR>/<name>.<ext>`):

  | folder in path | file extension | count | Content-Type of `?type=w3840` |
  |---|---|---|---|
  | `.JPEG` | `.jpg` | 99 | image/jpeg |
  | `.JPEG` | `.JPG` | 18 | image/jpeg |
  | `.JPEG` | `.JPEG` (name is literally `image.JPEG`) | 19 | image/jpeg |
  | `.PNG` | `.png` | 4 | image/png |

  No GIF, WebP, HEIC or BMP picture occurred; no case where the extension disagreed with the Content-Type. Names can contain percent-encoded Korean text and `'` (JSON is in a single-quoted attribute; read via `dataset.linkdata`, not a regex).
  The uppercase folder (`JPEG`/`PNG`) is the encoder tag, the real file name is the last segment. Sticker/emoticon GIF/PNG come from `storep-phinf.pstatic.net` (`?type=p100_100`, `pa100_100`) and are out of scope. Two `abs-0.twimg.com` svg entries in one `data-linkdata` were link-preview cards (`se-oglink`), not pictures: filter on `pstatic.net` hosts or on `a.__se_image_link`.
- Quality (spike on 3 images; `Range: bytes=0-0` for sizes, full GET for pixel sizes):
  - `?type=w3840` on `postfiles.pstatic.net`: 3000x2000 original -> 3000x2000 (no upscaling), 1.64 MB; 2666x4000 original with `fileSize` 5608832 -> 2666x4000, 5605932 bytes (about the original byte size; EXIF/ICC stripped, only ~3 KB smaller, so effectively the upload); 8640x5400 original -> 3840x2400 (capped at 3840 wide), 1.12 MB.
  - No `type`: returns a 100 px thumbnail placeholder (2 KB), not the original. `w5000`, `w9999`, `w1920`, `w2048`, `orig` -> 404; so `w3840` is the largest allowed type and the original of very large uploads is not reachable. Allowed `w` values seem to be a whitelist (`w2000` also 404 on the mobile host).
  - Mobile host `mblogthumb-phinf.pstatic.net`: `w966`, `w800`, `w400`, `w80_blur` work, `w3840`, `w2000` -> 404. Hosts serving `w3840`: `postfiles.pstatic.net`, `blogfiles.pstatic.net` (identical bytes). `blogthumb.pstatic.net` -> 404. The same `<date>/<hash>/<hash>.JPEG/<name>` path works on all of these hosts.
  - Output is re-encoded (EXIF dropped), so camera EXIF dates are not in the file; the exiftool helper can write the post date.
- Referer/CORS: no Referer -> 200/206 on `postfiles`/`blogfiles`; Referer `https://blog.naver.com/`, `https://m.blog.naver.com/` or `https://www.naver.com/` -> 206; a foreign Referer (`https://example.invalid/`) -> 403 `text/html` on `postfiles`/`blogfiles`/`blogthumb` (hotlink protection; `mblogthumb-phinf` allowed it). Chrome extension downloads send no Referer, so they are fine (not re-tested through `chrome.downloads`, only curl). Responses have no `Access-Control-Allow-Origin` (checked with an `Origin` header) -> content-script `fetch` would fail on CORS; `chrome.downloads` is unaffected. `Cache-Control: max-age=2592000`, `Accept-Ranges: bytes`.
- Live DOM (CDP, isolated world): desktop frame has `.se-viewer`, `.se-main-container`, `#post-view<logNo>`, `.se_publishDate`; 19 `a.__se_image_link` with valid `data-linkdata`; `<img>` already swapped to `w773`/`w80_blur` by the page's lazy loader (`data-lazy-src` holds the target). Mobile page: 24 links, all valid JSON, `#_post_property[addDate]`, `.blog_date .txt`; images carry `class="se-image-resource _lazy-loading-target-image"` and a swapped `src`; `data-lazy-src` may be emptied after load.
- Date sources: mobile `addDate` and desktop `postWriteDate` agreed with the visible text in all 3 cases compared (including one desktop post whose images were uploaded in 2025 but whose publish date is 2023: the publish date, not the file date, is what the page shows).
- Blog home on desktop (`/<blogId>`): the iframe is `PostList.naver?...` with titles only (76 posts listed); no images or post body, so no buttons there. Links in it go to `PostView.naver?blogId=&logNo=&...&from=thumbnailList`.

## Risks and open questions
- Only SmartEditor ONE (`se-*`) markup was checked. Old posts (SmartEditor 2 / "legacy", `__se_object`, `post_ct`, images under `blogfiles.naver.net`) were not available in the samples; they would need another selector and may not accept `type=w3840` on the same path. Out of scope until the user hits one.
- `w3840` is a downscale for uploads wider than 3840 px (one sample was 8640 wide). The full-size original was not found; if the user needs it, Naver may not expose it on the web. Say so in the button tooltip/docs.
- Output is JPEG/PNG re-encoded by Naver; PNG in particular can be large (8.6 MB seen). Animated GIFs are unverified: the image pipeline may return a still frame for `type=w3840`, or Naver may convert GIFs to mp4 inside a video component. Test with a real GIF post before supporting it.
- Videos: none seen in the 6 posts. Not investigated. Naver blog videos are typically a separate `se-video` component played through Naver's own player; the page text contains the string `rmcnmv` (the player API) in every post even without videos, so it is not a signal. Needs a real sample.
- Foreign-Referer 403 means that if a future version fetches from a content script on another site, or if `chrome.downloads` ever adds a Referer, check again. Current design is safe.
- The post-day timestamp is KST; the filename uses UTC like the other sites. Ask the user whether they want KST in names for Naver.
- Duplicate pictures in one post (same `src` twice) will produce two index values; acceptable. Hidden/blocked posts (neighbours-only, adult) require login; not tested.
- Class names (`__se_image_link`, `se-main-container`) are Naver's editor internals; low churn so far (the markup is the same on all 6 posts, 2023-2026), but a smoke test per release is advisable.
- Per-picture button on mobile: tapping on a phone-size page is not a concern (desktop Chrome with the mobile host only). Use the desktop-style hover-less always-visible button as on the other sites.

## Proposed standard
None: site-specific; belongs in the repo's `context.md` once built.
