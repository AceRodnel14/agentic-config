# Viewing a CCTV/RTSP stream on a 2.8" ESP32-S3 ILI9341 board
_Updated: 2026-11-11 · Status: adopted · Repos: esp32 projects (lcdwiki ES3C28P class board)_

## Question
Can an ESP32-S3 (8 MB octal PSRAM, 16 MB flash, ILI9341 320x240 over SPI, 2.4 GHz Wi-Fi) pull an RTSP stream from an IP camera or NVR and show it? What fps/latency, which options, which framework, what must the user supply? Credentials must stay out of the (publicly mirrored) repo.

## Recommendation
1. Best: a small always-on LAN relay (go2rtc, MIT, multi-arch Docker) that pulls the camera's RTSP (H.264/H.265, any profile), transcodes with ffmpeg to a 320x240 MJPEG stream, and the ESP32 pulls only MJPEG. Expect roughly 8-15 fps and ~0.3-1 s latency. The ESP never holds the camera password; only the relay does.
2. Zero-server fallback: set the camera or NVR substream to MJPEG (if the camera offers it) and connect directly (RTSP MJPEG client, digest auth). Many modern cameras only offer H.264/H.265 substreams, so this often is not possible.
3. Cheapest to build: periodic HTTP JPEG snapshots (camera snapshot URL, or go2rtc /api/frame.jpeg?src=..&width=320&height=240), 1-3 fps slideshow. Good first milestone before video.
Do not plan on decoding H.264/H.265 on the S3 for a CCTV stream.

## Findings
### Codec reality on ESP32-S3
- No hardware video or JPEG decoder on the S3. Everything is software on 2 cores.
- H.265: no decoder. Not an option.
- H.264: Espressif esp_h264 (v1.5.0) has a software decoder (from tinyH264) for the S3, but it supports only constrained baseline profile, I420 output. Measured on ESP32-S3R8: 320x192 ~23 fps (mono task) / ~27 fps (dual task), 640x480 ~9 / ~11 fps; ~1 MB RAM at 320x192, ~2.5 MB at 640x480. Typical CCTV substreams are Main/High profile (CABAC, B-frames) and 640x360 to 704x576, so they will not decode; you would need a camera setting of baseline + small resolution + low bitrate, which few cameras allow. Then you also need YUV to RGB565 conversion and scaling.
- MJPEG: esp_jpeg (TJpgDec backend, Apache-2.0) decodes a 320x180 JPEG to RGB565 in ~56-60 ms on S3 (ROM-less, DIO flash) => ~15-17 fps ceiling decode-only; 320x240 is ~75-80 ms (scaled estimate, ~12 fps). It can descale 1/2, 1/4, 1/8 while decoding, so a 640x480 source can be decoded at 1/2 into 320x240 more cheaply than full decode but still slower than a native 320x240 stream. Baseline JPEG only (RTP/JPEG from cameras is baseline). JPEGDEC (bitbank2) is an alternative decoder used by esp-cpp/camera-display.
- SPI display: 320x240x16 bit = 153.6 kB/frame = 1.23 Mbit. At 20 MHz SPI (the XiaoZhi board config) ~60 ms/frame => ~16 fps max; at 40 MHz ~30 ms => ~25-30 fps; ILI9341 is spec'd for slower clocks but 40 MHz is commonly used (80 MHz is often unstable). DMA lets decode of frame N+1 overlap the transfer of frame N. So the realistic ceiling is the JPEG decode, ~10-15 fps, not the display.
- Wi-Fi: 320x240 MJPEG is ~10-25 kB/frame, 2-4 Mbit/s at 15 fps: fine on 2.4 GHz.
### Source-side limits to know
- RTP/JPEG (RFC 2435) cannot carry dimensions above 2040 px; fine here.
- Many NVRs' RTSP substream is H.264 only; MJPEG on a camera substream often limited to specific resolutions/low fps.
### RTSP client libraries
- espp/rtsp (ESP component registry, MIT, v1.4.2): RTSP client with MJPEG/H.264/generic depacketizers; registry page does not mention authentication, so digest support must be tested/added. Used by esp-cpp/camera-display (MIT, ESP-IDF, JPEGDEC, ESP32-S3-BOX and T-Deck 320x240 SPI LCDs; no stream auth described).
- chickymonkey/Esp-rtsp-stream: ESPHome external component (ESP-IDF, needs PSRAM). RTSP MJPEG only ("does not decode H.264/H.265"), Basic and Digest auth, TCP transport, default max_fps 12 on S3, author reports ~15-20 fps idle at VGA and ~5-6 fps on a busy BOX-3, tested on ESP32-S3-BOX-3 with a 320x240 SPI TFT, LVGL canvas or draw lambda. Recommends go2rtc/Frigate `ffmpeg:...#video=mjpeg` for non-MJPEG cameras. Closest existing proof of exactly this use case; licence not confirmed (LICENSE file not read).
- ESP-IDF esp_http_client supports Basic and Digest (MD5, SHA-256) for the HTTP snapshot/MJPEG-over-HTTP paths; this is the simplest auth route.
- No found project does RTSP + H.264 decode + ILI9341 on S3. ChirayuR/VideoJet is a decode-only H.264 S3 experiment (no RTSP, no display).
### Relay (go2rtc) facts
- MIT; images alexxit/go2rtc and ghcr.io/alexxit/go2rtc, amd64 and arm64, ffmpeg bundled.
- Endpoints: `/api/stream.mjpeg?src=<name>` (MJPEG stream) and `/api/frame.jpeg?src=<name>` with `width`/`w`, `height`/`h`, `rotate`, `cache` params. Resize for the stream: use a source like `ffmpeg:<rtsp url>#video=mjpeg#width=320#height=240` (the `mjpeg` template appears in the ESPHome project's README; not listed among go2rtc's built-in h264/h265 templates in its ffmpeg README, so may need `#raw=` or a custom template; verify). Frame rate can be limited with `#raw=-r 10`.
- Also supports RTSP output of the transcoded stream, so the ESPHome/RTSP client route works too.
- Frigate or Home Assistant camera proxy (HA `/api/camera_proxy_stream/<entity>` needs a long-lived token) are heavier alternatives if the user already runs them.
### Credentials
- Relay design: camera creds live only in the relay config (on the server, not in this repo); the ESP only needs the relay URL. Keep relay on the LAN, bind to LAN, enable go2rtc basic_auth if exposed beyond a trusted VLAN.
- Direct design: URL with user:pass in `secrets.h` (git-ignored) with a committed `secrets.h.example`; a camera account with view-only rights and a dedicated user is advisable. Plain RTSP/HTTP Basic is cleartext on the LAN; Digest avoids sending the password but the stream is unencrypted.
### Framework
- Fastest path with proven code: ESPHome (ESP-IDF backend) + the Esp-rtsp-stream component, ILI9341 display and touch are native in ESPHome. Secrets go in ESPHome's git-ignored secrets.yaml. Trade-off: leaves the PlatformIO/Arduino layout and XiaoZhi firmware; one firmware = one purpose.
- ESP-IDF native: espp/rtsp (or esp_http_client MJPEG) + esp_jpeg/JPEGDEC + esp_lcd ILI9341 (as in XiaoZhi's board code, which already has the pin map) gives best performance control.
- PlatformIO/Arduino: works with TFT_eSPI/LVGL + HTTPClient for snapshots and MJPEG-over-HTTP parsing (simple boundary parser); no mature Arduino RTSP client with digest found; Arduino is the weakest fit for RTSP, fine for HTTP snapshots/MJPEG-over-HTTP via the relay. PlatformIO can also build ESP-IDF projects (espressif32 platform, framework = espidf).
- Coexistence with XiaoZhi: separate firmware; flashing replaces it (OTA partitions would allow both but is more work).

## Alternatives considered
- On-chip H.264 decode: possible only for baseline <=~320x192 streams that cameras rarely offer; rejected.
- Direct MJPEG substream: simplest if camera supports it; limited by camera.
- Snapshots: simplest, low fps.
- ESP32-P4 board: would handle higher fps/H.264 better (HW H.264 encoder only; decoder is software), but not this board.

## Evidence (URLs)
- esp_h264 README and perf tables: https://github.com/espressif/esp-h264-component/blob/master/esp_h264/README.md
- esp_jpeg README (TJpgDec, speed table, scaling): https://github.com/espressif/idf-extra-components/tree/master/esp_jpeg
- go2rtc: https://github.com/AlexxIT/go2rtc ; mjpeg API: https://github.com/AlexxIT/go2rtc/blob/master/internal/mjpeg/README.md ; ffmpeg source: https://github.com/AlexxIT/go2rtc/blob/master/internal/ffmpeg/README.md
- ESPHome RTSP MJPEG component: https://github.com/chickymonkey/Esp-rtsp-stream
- espp/rtsp: https://components.espressif.com/components/espp/rtsp
- esp-cpp/camera-display: https://github.com/esp-cpp/camera-display
- ESP-IDF esp_http_client (Basic/Digest): https://docs.espressif.com/projects/esp-idf/en/stable/esp32/api-reference/protocols/esp_http_client.html
- Display clock and bandwidth figures are arithmetic and general knowledge; XiaoZhi board config uses 20 MHz SPI.
- No hardware spike done (research only, no flashing).

## Risks and open questions
- Real fps/latency on this board are estimates; needs a spike (JPEG decode + SPI at 40 MHz on a 320x240 MJPEG).
- espp/rtsp digest auth unverified; Esp-rtsp-stream licence unverified.
- go2rtc mjpeg template/arguments for resizing need testing against the user's camera.
- Camera needs: brand/model, whether substream codec is configurable (MJPEG or baseline H.264), RTSP path, substream resolution, an always-on LAN machine (a Raspberry Pi or NAS is enough for one 320x240 transcode; CPU ffmpeg at that size is light).

## Reviewer decision (adopted, 2026-11-11; revised after Agent DVR findings)
These supersede the "always-on LAN machine", go2rtc and framework suggestions above.
1. Relay: the user's existing Agent DVR (8.1.8.0, LAN, port 8090, no login). go2rtc, KEDA and Traefik (the k8s part) are not used; see Alternatives: "not needed, Agent DVR already runs".
2. Endpoints: `/video.mjpg?oid=<id>&ot=2&size=320x240` for the stream and `/grab.jpg?oid=<id>&ot=2&size=320x240` for snapshots. `fps=<n>` is optional and undocumented. The first multipart part is a ~650 byte placeholder: skip it. The board requests HTTP/1.0 to avoid chunking and adds a dechunk layer only if the server still chunks (live check: with HTTP/1.0 the server answered `Connection: close`, no `Transfer-Encoding: chunked`, multipart body started directly; with HTTP/1.1 it chunks).
3. Security: the Agent DVR API is open to the LAN and has state-changing commands. The board calls only these two endpoints. Basic auth ("Protect API") is a future option, not implemented.
4. Camera IDs: a fixed CAMERA_IDS list in the git-ignored secrets.h (with `<dvr-host>:8090`); no getObjects discovery. Note ids are per object type, so always send `ot=2`.
5. Firmware unchanged: PlatformIO/Arduino with LovyanGFX 1.2.x and raw WiFiClient (JPEGDEC if fps is low).
Alternatives note: go2rtc + KEDA HTTP scale-to-zero + Traefik was the previous plan; not needed since Agent DVR already runs. The go2rtc spike was never run.

## Agent DVR source (update 2026-11-11; supersedes the go2rtc relay)
User already runs Agent DVR (server 8.1.8.0, Linux, default port 8090, no login for LAN). It becomes the MJPEG source; go2rtc/KEDA is dropped unless a blocker appears. Host below is `<dvr-host>:8090`. The go2rtc spike was never run (image removed).
Live read-only GET checks were done from a LAN client; no settings were changed.

### Endpoints (verified live)
- Camera list: `GET /command/getObjects` (JSON, ~10 kB). `objectList[]` entries have `id`, `name`, `typeID`. typeID 2 = camera, typeID 1 = microphone; ids are numbered per type, so a mic and a camera can both have id 1. The board must use cameras (typeID 2) only. Object entries contain no RTSP URLs or credentials in this response (checked: no "rtsp://", "@" or "password" in the entries); `data` field and other fields should still be treated as sensitive in general. Also `GET /command/getStatus` (small JSON: armed, device counts, version).
- Live MJPEG: `GET /video.mjpg?oid=<id>&size=320x240` (`oids=` also accepted and returns a stream; official docs show `oid`). Response: HTTP/1.1 200, `Content-Type: multipart/x-mixed-replace; boundary=myboundary`, `Transfer-Encoding: chunked`, `Access-Control-Allow-Origin: *`, Kestrel. Each part: `--myboundary\r\nContent-type: image/jpeg\r\nContent-length: N\r\n\r\n<JPEG>\r\n`. Content-length is present per part and accurate. The first part is a tiny placeholder frame (~650 bytes) before real frames. A header `JSONConfig: {...}` is also sent.
- Parameters: `size=WxH` is honoured (320x240 gives 320x240 baseline JPEG; with no size the default was also 320x240 here, set by server setting Default MJPEG Size, capped by Max MJPEG Size). `fps=N` appears honoured (fps=1 gave ~1 frame/s, fps=3 gave ~3 fps); `q=` made no clear difference; the official docs list size but I found no documented fps/quality params for video.mjpg, so treat `fps` as undocumented. The `maintainAR=true&backColor=0,0,0` options appear in community posts (not verified).
- Snapshot: `GET /grab.jpg?oid=<id>&size=320x240` returns `image/jpeg`, baseline 320x240, ~7.5-8.3 kB; latency ~7-25 ms on LAN. Works without size too.
- When ot (object type) is not given, oid is resolved as a camera (oid=1 returned the same size as oid=1&ot=2); pass `&ot=2` to be explicit.

### Measured
- Frame size at 320x240: ~8.1 kB mean (range ~7.5-8.4 kB). 8 kB x ~7 fps ~ 450 kbit/s: trivial for Wi-Fi.
- Frame rate over 5 s: single viewer roughly 5-7 fps (26-36 frames/5 s, varies by camera; source camera rate limits it). Three concurrent viewers (two on the same camera, one on another) each got about 3 fps in that run; byte counts for the two same-camera viewers were identical, which suggests encoded frames are shared per camera/size, but the lower rate under concurrency is noted and not explained (could be client-side curl startup or server load).
- JPEG is baseline (decodable by LovyanGFX/JPEGDEC/TJpgDec), 320x240 natively, so no ESP-side scaling is needed.
- No login was required for any of these from a LAN client. Server settings that could change this: "Protect API" (Server Settings > Local Server, enables basic auth on API endpoints), Max Sessions (limits simultaneous browser connections; 0 = unlimited), Access Timeout. If the user enables Protect API later, the board needs basic auth in secrets.h.

### Security note
- The unauthenticated /command/getObjects JSON exposes camera names and the full server API is open to any LAN device including commands that change state; the board should only call getObjects (optional), video.mjpg and grab.jpg. Port 8090 should not be exposed externally.

### Server cost
- Not measured (no access to the host). Agent DVR already decodes each camera for recording; a viewer adds resize + JPEG encode at 320x240 per distinct size/fps. Two viewers of one camera received byte-identical frames, so same-parameter viewers appear to share the encode.

### Recommendation
Drop go2rtc/KEDA. Board: PlatformIO/Arduino, raw WiFiClient to `<dvr-host>:8090`, GET `/video.mjpg?oid=<id>&ot=2&size=320x240&fps=<n>`, parse `Content-length`/boundary, decode with LovyanGFX/JPEGDEC; fall back to `/grab.jpg` polling (~1-5 fps). Camera ids come from secrets.h (CAMERA_COUNT plus an oid list), optionally discovered via getObjects at boot (typeID 2 only). Keep host:port in the git-ignored secrets.h.
### Sources
- https://www.ispyconnect.com/docs/agent/server-settings (Max/Default MJPEG Size, Protect API, Max Sessions)
- https://www.ispyconnect.com/docs/ispy/http (video.mjpg?oid=..)
- https://github.com/ispysoftware/Agent_API
- https://github.com/guim31/gladys-agentdvr (getStatus/getObjects, grab.jpg?oid=N)
- Community posts for video.mjpg ?size=...&maintainAR (Home Assistant and ioBroker forums).
