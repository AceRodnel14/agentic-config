# RedNote (rednote.com) support in a Chrome MV3 media downloader
_Updated: 2026-11-07 (reviewer decisions added) · Status: adopted · Repos: chrome-extensions (media-downloader)_

## Decisions (reviewer adopted, 2026-11-07; these override the text below where they differ)
- User scope: per-post buttons (profile grid tile and opened note) plus a profile-picture button; no bulk/"download all"; live photos save both the still and the clip; rednote.com only.
- (a) redId source: the DOM `.user-redId` text first (strip "rednote ID:"). `basicInfo` has no userId, so the stored state's `basicInfo.redId` is used only when a post card in it (`user.notes[*][i].noteCard.user.userId`) equals the profile id in the URL (`basicInfoFor` in sites/rednote.js), because RedNote is a single-page app and the inline state goes stale after moving between profiles. The 24-hex id and the nickname are never used as fallbacks (no redId = refuse with a message).
- (b) Extension of originals: the background probes each `ci.xiaohongshu.com` original with a ranged GET (`Range: bytes=0-0`; 200 or 206 means the original exists, not HEAD) and takes the extension from its Content-Type; on any other answer it falls back to the state's WB_DFT url (webp). The user approved the `https://ci.xiaohongshu.com/*` host permission (add it to host_permissions).
- (c) Parsing the inline state: after `new Set([...])` -> `[...]`, replace undefined with the tighter `/([:\[,])undefined(?=[,}\]])/g` -> `"$1null"` instead of `:undefined`.
- Observed limit: a captcha redirect (`/website-login/captcha`) appeared after about 100 same-origin note fetches in a few minutes; keep one fetch per click, no prefetching.

## Question
How can a plain-JS MV3 extension add rednote.com (international Xiaohongshu web app): per-post download button on the
profile grid tile and the opened note, filename username = the profile's "rednote ID" (redId), publish time for
createdDate/takenAt, profile-picture button, live photos (still + clip), and do originals exist without watermark and
without reimplementing RedNote's request signing?

## Recommendation
- Content script `sites/rednote.js` only (isolated world is enough; no MAIN-world helper needed). Data the page already has:
  - Profile identity: `window.__INITIAL_STATE__.user.userPageData.basicInfo.{redId,nickname,images,imageb}` (Vue refs: unwrap `._value` if `__v_isRef`). The isolated world cannot see page JS globals, so read the same data from the SSR script
    (`<script>window.__INITIAL_STATE__=...</script>` in `document.documentElement.innerHTML`/fetched HTML) or add a tiny MAIN-world reader. NOTE: `user.userInfo.redId` is the VIEWER's own id: never use it.
    DOM fallback: `.user-redId` text "rednote ID: xxx" (strip the prefix).
  - Grid tile: `section.note-item`; `a.cover[href]` = `/user/profile/<uid>/<noteId>?xsec_token=...&xsec_source=pc_user` (note id + token in the href, no state needed). Tile card in state (`user.notes[0][i]`: `id`, `xsecToken`, `noteCard.{type,time,displayTitle}`) has only a cover, no file ids.
- One lookup per click, no signing: `fetch('/explore/<noteId>?xsec_token=<tok>&xsec_source=pc_user', {credentials:'include'})` from the content script (same origin). The server-rendered HTML contains `window.__INITIAL_STATE__` with
  `note.noteDetailMap[<noteId>].note` (full detail, ~360 KB). Parse: regex `window\.__INITIAL_STATE__\s*=\s*(\{[\s\S]*?\})\s*</script>`, then `.replace(/new Set\(\[([^\]]*)\]\)/g,"[$1]").replace(/:undefined/g,":null")` before `JSON.parse` (the state is JS, not JSON). Verified for image and video notes.
  - Opened note (modal, URL `/discovery/item/<id>?xsec_token=..&xsec_source=pc_user`): `state.note.noteDetailMap[state.note.currentNoteId].note` is already populated by the page's own signed `POST /api/sns/web/v1/feed`; the same fetch-the-HTML route works too, so use one code path (note id + xsec_token from the URL / tile href).
- Files (all unsigned, no Referer needed, plain https works, tested with curl without Referer):
  - Image i of `note.imageList[i]`: ORIGINAL = `https://ci.xiaohongshu.com/<fileId>` (fileId used exactly as in state, including any `oss-sg/notes_pre_post/` or `notes_uhdr/` prefix; no query). Seen: 2316x3088 JPEG 1.7 MB, `?imageInfo` confirms size; Content-Type image/jpeg. The state's own `infoList` WB_DFT url is a signed (timestamped path) 1080x1440 WebP 235 KB reduction: do not use as primary; use as fallback if ci returns non-200. `?imageView2/2/format/png` gives an 8 MB PNG (re-encode, avoid).
  - Video: `note.video.media.stream.<codec>[0].masterUrl` (codec keys `EF4/EF5/EF6/EF7`, obfuscated; pick the first non-empty array; `mediaV2` is the same data as a JSON string; EF4 was h264 mp4, 720x1280, 8.9 MB). Unsigned, plain http/https. Higher quality alternative: `note.video.consumer.originVideoKey` (`pre_post/…`) at `https://sns-v11.rednotecdn.com/<originVideoKey>` = original HEVC 13.3 MB (same resolution; HEVC plays poorly in some players), also unsigned. Recommend h264 masterUrl (use `backupUrls[0]` on failure).
  - Cover/first frame of a video note is in imageList[0] too; skip it for video notes.
  - Profile picture: `basicInfo.images` (360 px webp via `?imageView2/2/w/360/format/webp`) -> strip everything after `?`: `https://sns-avatar-qc.rednotecdn.com/avatar/<id>` = original 1170x1170 JPEG 920 KB (`?imageInfo` verified), unsigned. Button on the profile header (name `profile` for createdDate, like the other sites).
  - Live photos: NOT verified (none found in ~90 notes of the 6 sample profiles, one capture/rate-limit stopped further scanning). State flags them: `imageList[i].livePhoto === true` and `imageList[i].stream` (empty `{}` for normal images; for live photos it holds codec keys like video streams with `masterUrl`: standard Xiaohongshu structure, unconfirmed here). Plan: still = ci original of fileId, clip = first non-empty `stream.*[0].masterUrl` as .mp4; needs a real live-photo note to confirm.
- Filename: username = `redId`; createdDate = `MDSettings.formatDate(note.time)` (note.time is ms; equals `noteCard.time` on the tile); `takenAt = Math.floor(note.time/1000)`; website `rednote`; folder `rednote.com` (`MDSettings.SITES` entry `{id:"rednote", name:"RedNote", hosts:["rednote.com"]}`). Do not call `MDSettings.postTime` (so "Prefer description YYMMDD" never applies); `_<index>` for multi-file notes (live photo: still/clip pairs numbered together).
- Manifest: content script match `https://www.rednote.com/*` (js: settings.js, report.js, sites/rednote.js). host_permissions: `https://www.rednote.com/*` only (the fetch is same-origin). `chrome.downloads` of ci.xiaohongshu.com / *.rednotecdn.com / sns-avatar URLs needs no host permission. Add the CDN hosts only if a content/background `fetch` of them is later wanted.
- Pagination: profile state loads the first page (9-39 tiles seen); more tiles appear as the user scrolls and tile buttons are injected by MutationObserver, nothing else to do.

## Alternatives considered
- Call the signed API (`POST webapi.rednote.com/api/sns/web/v1/feed`) with the page's `window._webmsxyw(path, body)` signer: works (spiked, HTTP 200, only `x-s`/`x-t` needed) but couples to RedNote's signer and needs a MAIN-world bridge; rejected by the reviewer's rules.
- Click the tile cover programmatically and read `noteDetailMap` after the page's own signed fetch: works, but opens the modal and is racy. Fetching the SSR HTML is simpler.
- Use state WB_DFT urls: signed/expiring path and downscaled WebP.
- "Download all" from the profile: declined by the user.

## Evidence
- Chrome 156 test browser over CDP, Playwright 1.64.1, 2026-11-07. Pages seen: `/user/profile/<24hex>`, `/discovery/item/<id>?xsec_token=…&xsec_source=pc_user` (modal), `/explore/<id>?…` (SSR page).
- 6 sample profiles; state redId matched DOM `.user-redId` on all. Always read per page, never hard-code.
- State top keys: global, user, note, feed, login, guestBrowse… `user` keys: loggedIn, userInfo (viewer!), userPageData{basicInfo,interactions,tabPublic,…}, notes (array of arrays, one per tab; `notes[0]` = Notes), noteQueries (cursor/hasMore per tab).
- Note detail fields (camelCase in state): `type` normal|video, `time`, `lastUpdateTime`, `noteId`, `title`, `desc`, `user{userId,nickname,avatar,xsecToken}` (no redId), `imageList[]{fileId,url:"",urlDefault,urlPre,infoList[{imageScene WB_PRV|WB_DFT,url}],width,height,livePhoto,stream,traceId}`, `video{capa.duration, consumer.originVideoKey, media.stream.EF4[0].{masterUrl,backupUrls,format,videoCodec…}, image.firstFrameFileid}`.
- Same API returns snake_case (`image_list`, `file_id`, `live_photo`) if ever used.
- Signed request seen from the page: `POST https://webapi.rednote.com/api/sns/web/v1/feed` with headers x-s, x-t, x-s-common, x-rap-param; body `{source_note_id, image_formats, extra, xsec_source:"pc_user", xsec_token, need_translation}`. Not needed by the recommended design.
- No Referer needed (curl, no Referer, Range 0-0): `https://ci.xiaohongshu.com/<fileId>` 206 image/jpeg total 1727737; `http(s)://sns-v11.rednotecdn.com/stream/…_258.mp4` 206 video/mp4 8887897; `https://sns-v11.rednotecdn.com/pre_post/<originVideoKey>` 206 13304645; avatar `https://sns-avatar-qc.rednotecdn.com/avatar/<id>` 206 image/jpeg 920799. Bare fileId on `sns-web-i10.rednotecdn.com/<fileId>` -> 403 "invalid uri format" (needs the signed form); `ci.xiaohongshu.com/avatar/<id>` -> 404 (avatars only on the sns-avatar host).
- Watermark: viewed the original image (2316x3088) and a frame from both the h264 master and the HEVC origin video: no visible watermark. Not exhaustive (other notes/accounts may differ; RedNote's in-app save adds one, the web files do not).
- Logged out (fresh CDP context): profile page loads with `loggedIn:false, guest:true`, state still carries basicInfo/redId and 15 tile cards, but a "Log in to view this user's notes" overlay (QR + phone) covers the grid; tiles are not clickable. Note HTML fetch was not tested logged out. Logged in: everything above works. So: login required for practical use.
- Rate limit / captcha: after ~100 same-origin `/explore/<id>` HTML fetches over a few minutes, one direct navigation to `/explore/<id>?…` was redirected to `/website-login/captcha?...` (rate-limit/bot check; solving it in the browser or waiting clears it). One fetch per click is far below this, but do not batch/prefetch tiles.

## Risks and open questions
- Captcha/rate limit (see above): keep strictly one fetch per click, no prefetching; surface "RedNote asked for a captcha, open the page and solve it" in the toast when the fetched HTML URL/redirect points at `/website-login/captcha` (`r.redirected` / `r.url`, or missing `__INITIAL_STATE__`).
- Parsing the SSR state with regex/`new Set` replacement is fragile; fall back to the page's live `noteDetailMap` for an opened note (needs a MAIN-world reader) and test on RedNote changes. Codec keys `EF4..EF7` are obfuscated and may change: pick generically.
- Original images come from ci.xiaohongshu.com (a Chinese-domain COS host) not the rednotecdn CDN; availability for all notes unconfirmed (older `notes/` prefix worked for one sample only partly tested: HEAD only for pre_post and uhdr prefixes). Keep the WB_DFT fallback.
- Live photos unconfirmed (no sample). Original image format may be HEIC/PNG for some uploads: take the extension from Content-Type/`?imageInfo` rather than assuming .jpg.
- `xsec_token` in tile href may expire; reading it at click time from the DOM avoids this. Profile-modal vs standalone note page: redId exists only in the profile state; for a standalone `/explore/<id>` page it would need a second lookup of `/user/profile/<uid>` (not tested; skip unless needed).
- Standards: none yet; this is site-specific, belongs in the repo's `context.md` once built.
