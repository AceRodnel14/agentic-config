# Research notes

One file per topic: `<topic-slug>.md`, written by the `platform-std:rnd` agent when it
researches something the standards and repos don't cover yet. The orchestrator and the
reviewer check here before sending a topic to rnd, and rnd builds on an existing note
instead of starting over.

Each note has a status: `proposed` (rnd's recommendation), `adopted` (the reviewer
accepted it; often it also becomes a `standards/*.md` section) or `rejected`.

Generic knowledge only. Review notes before committing: they must never contain
secrets, tokens, passwords, usernames, IPs, real account IDs or the user's own domains
and hostnames (public or private), and project-specific
findings belong in `context/<repo>.md` instead.

## Index

- [aws-terraform-readonly-guard.md](aws-terraform-readonly-guard.md) (adopted): read-only AWS CLI and Terraform/OpenTofu for an agent guard: IAM (ViewOnlyAccess) as the real control, default-deny allowlist for `aws` (describe-/list-/get-... minus secret, credential and data ops, no endpoint overrides), terraform/tofu offline commands plus `plan -lock=false` only, plus minimal DevOps standards; used by workagents' work-std guard. terragrunt rule not adopted.
- [docker-minor-pinning.md](docker-minor-pinning.md) (adopted): pin Docker base images and apk packages to at least the minor version; distroless keeps the rolling tag.
- [rednote-media-downloader.md](rednote-media-downloader.md) (adopted): add rednote.com to an MV3 extension without request signing: post data from the /explore SSR state (one fetch per click), originals from ci.xiaohongshu.com probed with a ranged GET, redId from the profile DOM; captcha after bursts of fetches.
- [naver-blog-media-downloader.md](naver-blog-media-downloader.md) (adopted): add Naver Blog photos to an MV3 extension from the loaded DOM only: data-linkdata src rewritten to postfiles.pstatic.net ?type=w3840, publish time from postWriteDate / addDate (KST text fallback), desktop iframe via all_frames, no Referer or host permission needed.
- [naver-entertain-media-downloader.md](naver-entertain-media-downloader.md) (adopted): Naver Entertain news photos from the loaded page only: original file by stripping the imgnews query, press name from the Next.js RSC officeInfo.hname (logo alt fallback), publish time from serviceDatetime (KST, 입력 text fallback), fotorama viewer slide-change race handled by re-reading until footer and picture agree.
- [go-icmp-ping-distroless.md](go-icmp-ping-distroless.md) (adopted): pure-Go ICMP ping in distroless nonroot: x/net/icmp udp4 ping sockets, explicit ping_group_range sysctl, no NET_RAW. The proposed standards text is not yet in go.md/containers.md.
- [mongodb-apps.md](mongodb-apps.md) (adopted): MongoDB in Go apps (driver v2, server 4.4+, external `MONGO_URI` by default, background connect, in-place use of mongoose data, case-insensitive unique index).
- [xiaozhi-esp32-lcdwiki-es3c28p.md](xiaozhi-esp32-lcdwiki-es3c28p.md) (adopted): XiaoZhi on the lcdwiki ES3C28P 2.8" ESP32-S3 (ILI9341 + ES8311): upstream board `freenove-esp32s3-display-2.8-lcd`, 180-degree rotation via DISPLAY_MIRROR_X/Y, ESP-IDF release/v6.1 (>= 6.0.1, 5.x unsupported).
- [esp32s3-rtsp-cctv-viewer.md](esp32s3-rtsp-cctv-viewer.md) (adopted): CCTV on a 2.8" ESP32-S3 ILI9341 board: no H.264/H.265 decode on the S3, so pull 320x240 MJPEG (or JPEG snapshots) over plain HTTP/1.0 from an existing Agent DVR (`video.mjpg` / `grab.jpg`, `ot=2`); go2rtc on KEDA considered and not needed.
- [esp32s3-ble-touchpad.md](esp32s3-ble-touchpad.md) (adopted): ESP32-S3 touch board as a BLE HID mouse with on-device gestures: NimBLE-Arduino with a project-owned report map (69-byte detent descriptor in phase 1, Resolution Multiplier only in phase 2 with re-pairing), FT6336 read directly over I2C, Wi-Fi never referenced. The proposed standards text is not yet in embedded.md.
- [esp32s3-world-clock.md](esp32s3-world-clock.md) (adopted): ES8311 speaker from Arduino with direct register writes + ESP_I2S (no library), JPEG-frame screensaver via LovyanGFX drawJpg, media as git-ignored generated headers with `__has_include` placeholders, local-time edge-crossing alarm, non-blocking daily NTP resync, trace-the-outline shape matcher, headless native LovyanGFX preview (`-DLGFX_LINUX_FB`, no SDL). The proposed standards text is not yet in embedded.md.
- [ble-hid-reconnect-accept-list.md](ble-hid-reconnect-accept-list.md) (adopted): faster, bonded-only reconnect for a NimBLE-Arduino BLE HID peripheral: undirected advertising filtered by the controller accept list (clear-then-add before each start) with a fast then slow interval, open advertising without a bond, no directed advertising toward RPA hosts. On-air test pending; the proposed standards text waits for it. ESP32-S3/C3 only: on the classic ESP32 the controller can't resolve RPAs, so the accept list doesn't apply there (see esp32-cyd-passman-hid.md and embedded.md).
- [esp32s3-radio-runtime-switching.md](esp32s3-radio-runtime-switching.md) (adopted): one Arduino firmware switching radios at runtime on the ESP32-S3: BLE off with `NimBLEDevice::deinit(true)` and a full rebuild on, Wi-Fi off with `WiFi.mode(WIFI_OFF)`, never both up, and a non-blocking MJPEG camera as a core-0 FreeRTOS worker decoding into PSRAM sprites behind a lock-free triple buffer. On-air behaviour unproven.
- [esp32-cyd-passman-hid.md](esp32-cyd-passman-hid.md) (adopted): classic-ESP32 CYD (4 MB, no PSRAM) with Wi-Fi upload portal and NimBLE HID keyboard in one firmware: reboot-based mode switch, custom no-OTA partitions (2 MB app), ArduinoJson 7.4.3 one-object-at-a-time parse from LittleFS, passkey pairing with one locked bond and no accept list (classic ESP32 has host-based privacy), CYD2USB ST7789 panel and XPT2046 touch settings; verified on the board. Its standards text is in embedded.md ("Classic ESP32 (ESP32-D0WD) with BLE and Wi-Fi").
