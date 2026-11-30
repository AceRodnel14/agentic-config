# esp32-projects
_Last checkpoint: 2026-11-27_

## Purpose
ESP32 / Arduino firmware projects, one PlatformIO project per folder. Four board families:
- ES3C28P ESP32-S3 2.8" touch display (16 MB flash, OPI PSRAM, ES8311 codec): `esp32-deck/`
  (clock with daily alarm, MJPEG cameras, GIF, solid colour, BLE touchpad, icon tabs),
  `world-clock/`, `mjpeg-viewer/`, `touchpad/`.
- CYD2USB (ESP32-2432S028R, classic ESP32-D0WD-V3, 4 MB flash, no PSRAM, ST7789 320x240, XPT2046
  touch, CH340): `passman-phystool-hid/`, a hardware password typer (passman v3 JSON uploaded over a
  Wi-Fi QR hotspot, typed as a BLE HID keyboard).
- Waveshare ESP32-S3-LCD-1.47 (ESP32-S3R8, 8 MB octal PSRAM, 16 MB quad flash, native USB, ST7789
  172x320 landscape, WS2812 GPIO38, BOOT GPIO0, no touch): `lcd-dongle-hid-web/`, a USB keyboard+mouse
  dongle with a PIN-protected LAN web app (modes: anti-idle, password sender, macros, string sender,
  on-page keyboard, touchpad).
- Guition JC3248W535 (ESP32-S3 R8, 8 MB octal PSRAM, 16 MB quad flash, native USB only, AXS15231B
  320x480 QSPI display + AXS15231B touch, I2S amp, NO reachable BOOT/RESET button):
  - `esp32-deck-3.5/`: portrait deck (5-zone clock PH/UTC/ET/AU/JP with alarm, Photo 1/2, stopwatch,
    countdown timer, USB HID touchpad and macro keys; Wi-Fi setup hotspot, internet only for time).
  - `esp32-deck-3.5-display/`: display-only variant (no HID, 3 photos, dual HTTP MJPEG/snapshot
    livestream, centisecond stopwatch, live CPU/RAM in Idle box).
  - `esp32-deck-3.5-hid/`: pure USB HID variant (keyboard+mouse only in prod, no MSC/storage, no BLE;
    5-zone clock PH/UTC/ET/AU/IND with no alarm/audio, 1 photo, touchpad with Left/Right buttons +
    2-finger drag, 9 sequential macros, 17-key numpad with Bksp, Passman v3 password typer uploaded
    via temporary QR SoftAP; Wi-Fi only for time sync & Passman upload).
  Board facts: agentic-config `research/esp32s3-jc3248w535-axs15231b-board.md`.

## Stack and layout
- PlatformIO, Arduino on espressif32@8.0.0 (core 3.3.12 / IDF 5.5), LovyanGFX 1.2.36,
  NimBLE-Arduino 2.5.2, ArduinoJson 7.4.3, links2004/WebSockets 2.7.3 (lcd-dongle), Arduino_GFX
  (`moononournation/GFX Library for Arduino`) 1.6.9 BSD-2 (esp32-deck-3.5 flush only). C++17 native tests.
- Each project: `platformio.ini`, `src/` (glue), `include/`, `lib/` (pure, tested logic), `test/`.
  `initial_setup/` holds the WSL + PlatformIO setup and the ES3C28P reference. Libs are copied per
  project (no shared lib folder).
- esp32-deck: `src/main.cpp`, `net_time.*`, `https_time.*`, `radio.*`, `audio.*`, `config.h`
  (`cfg::`), `store.*`, `flashlog.*`, `rtc_state.*`; libs `clockcore`, `tone`, `eventlog`, `layout`,
  `deck`, `ui`. world-clock has its own copy of `lib/clockcore`.
- passman: `src/portal.*`, `storage.*`, `ble_kbd.*`, `ui.*`; libs `store`, `keymap`, `wifiqr`,
  `bootmode`, `bondpolicy`, `ui`; `tools/build_prebuild.py` -> `include/build_gen.h`.
- lcd-dongle-hid-web: `src/main.cpp`, `net.*` (STA retry, mDNS, gateway-ping link watchdog),
  `notify.*` (one-shot Discord notice task), `portal.*`, `api.*` (WebServer :80 + WebSockets :81),
  `hid.*` (one HID task + queue), `anti.*`, `storefs.*`, `button.*`, `led.*`, `creds.*`, `log.h`;
  libs `netsetup` (`linkctl`: Reconnector, LinkWatchdog ladder, notice retry policy), `wifiqr`, `ui`,
  `hidlogic`, `store`, `keymap`; `web/setup.html` + `web/app.html` (+ optional webhook URL) embedded by
  `tools/build_prebuild.py` (pytest in `tools/tests/`); `docs/research-usb-hid.md`.
- esp32-deck-3.5: `src/` main, `config.h`, `display.*` (Arduino_GFX QSPI flush), `canvas.*` (one
  320x480 LGFX_Sprite in PSRAM), `touch.*`, `hid.*`, `audio.*`, `net*.*`, `https_time.*`, `portal.*`,
  `creds.*`, `store.*`, `flashlog.*`, `rtc_state.*`, `stats.*`, `log.h`; libs `clockcore` (5 zones),
  `tone`, `eventlog`, `shape`, `gesture` (+ `FrameFilter`), `touchlogic` (+ `MultiHold`), `netsetup`,
  `wifiqr`, `hidlogic` (macros + mouse map), `layout`, `deck`, `ui`, `chrono`; `web/setup.html`;
  `tools/build_prebuild.py`, `media_prebuild.py`, `convert_media.py`, `check_usb_symbols.py`,
  `tools/tests/test_deck35_*.py`.
- esp32-deck-3.5-hid: same JC3248W535 stack (no audio/alarm/chrono), plus `src/prefs.*`, `pm_storage.*`,
  `upload_portal.*`; libs `clockcore` (IND +5:30 instead of JP), `hidlogic` (+ `numpad`, `padsplit`),
  `keymap`, `store` (Passman v3 JSON -> LittleFS `/store.bin`, ArduinoJson 7.4.3), `touchlogic`
  (`kInvalidLiftSamples = 3` phantom-touch fix from `esp32-deck-3.5-display`); `web/setup.html` +
  `web/upload.html`; variant `variants/jc3248w535hid/pins_arduino.h`; `tools/tests/test_deck35hid_*.py`.

## How to build, test, run
From a project folder:
- `pio test -e native`; `pio test -e preview` (screens to PPM in `preview/`, git-ignored).
- `pio check -e native --skip-packages --severity=high --severity=medium --severity=low --fail-on-defect=high --fail-on-defect=medium`
- esp32-deck `pio run -e es3c28p`; passman `pio run -e cyd`; lcd-dongle `-e lcd147-dev` / `-e lcd147-prod`;
  esp32-deck-3.5 and esp32-deck-3.5-hid `-e jc3248-dev` (HID + CDC log, default) / `-e jc3248-prod`
  (HID only; post-build symbol check). `./manual_cicd_lint.sh` and `uv run --with pytest pytest` from
  the repo root before every push.
- lcd-dongle page preview: `python3 -m http.server 8000` in `web/`, open `app.html?mock=1`.
- Serial 115200 via pyserial from `~/.platformio/penv/bin/python`. Board from WSL: platform-std:esp-board
  skill (usbipd); use `/dev/serial/by-id/...` paths. esptool: `~/.platformio/packages/tool-esptool/esptool`
  (v5, dashed subcommands). Opening the port resets the board.
- esp32-deck-3.5 flashing (no buttons): dev `pio run -e jc3248-dev -t upload --upload-port /dev/ttyACM0`
  (1200 bps touch, verified); otherwise update mode (hold the top-left "Clock" label 5 s, or the
  "Wi-Fi setup" bottom band in setup mode, confirm Yes -> `usb_persist_restart(RESTART_BOOTLOADER)`),
  then esptool 0x0 / 0x8000 / 0xe000 boot_app0 / 0x10000 on the ROM port; a replug always boots the app.

## Deploy target
Bare metal, flashed over USB. No server side. ES3C28P battery: 1-cell LiPo, MX1.25 plug.

## Conventions
- GitLab is the source of truth; CI `lint_all` on MRs, `sync_to_github_remove_sensitive` after merge.
- CI runs `pio check -e native` and `pio test -e native` for every `platformio.ini` plus root pytest;
  no `pio run` in CI (user decision; firmware builds and previews stay local).
- Each app `[env]`: `check_src_filters = +<src/> +<include/> +<lib/>`, `check_skip_packages = yes`;
  keep `[env:native]` (`test_ignore = test_preview`, `lib_ignore = ui` with a preview env).
- Add generated files to both `.gitignore` and `gitignore` (mirror copy).
- Python tests under a project's `tools/tests/` need unique basenames (CI collects all `test_*.py` from root).
- Serial lines prefixed by module; never log labels, usernames, passwords, PINs, session ids,
  typed text, keys, macros, SSIDs, URLs, touch coordinates or the passkey.
- Personal media (photos, GIFs) live in a git-ignored `media/`, converted at build into a git-ignored
  header; a committed placeholder keeps builds and previews working.
- Work on the `ai/` branch in the user's checkout, not a worktree (user preference).
- Board testing from WSL only: no Windows-side commands (PowerShell etc.) except usbipd (user rule).
- Flashing a board needs the user's own approval; subagent flash commands are blocked by the
  permission classifier, so the main session flashes after the user asks.

## Decisions and rationale
- esp32-deck: SNTP rounds + HTTPS Date fallback; zones as data, never setenv("TZ") (newlib leak);
  synthesised alarm with bell -> beep escalation; audio opened once at boot; HealthWatch restart at
  95% for 5 min; KeptState resume/catch-up (10 min); LittleFS event log.
- passman: Upload (Wi-Fi) vs Use (BLE) mode by reboot; SSID `ESP_PASSMAN_HID_<YYMMDD>`, random AP
  password per build shown as QR; every reflash wipes the store; US ASCII typing.
- lcd-dongle: setup AP `ESP_DONGLE_<YYMMDD>`, random AP password per build (QR only); Wi-Fi creds in
  NVS survive reflash; STA retry 5 x 10 s then forever, never back to the AP; screen off 2 min after
  boot; BOOT short press wakes, 10 s hold = factory reset. HID: TinyUSB keyboard+mouse via variant
  `waveshare_esp32_s3_lcd_147` (303a:828a); random 6-digit PIN per boot, 128-bit session, lockout
  doubling to 15 min; macros 100 ms per key, last key held one more step; US layout only.
- lcd-dongle link watchdog (user report: after 1-2 h Connected + IP but unreachable, no ping; anti-idle
  still works). A 30-min periodic reboot was rejected (new PIN, session drop, USB re-enumeration).
  Instead ESP-IDF `ping_sock` to `WiFi.gatewayIP()` every 10 s (2 s timeout), armed after the first
  reply on a link; 6 timeouts in a row = one ladder step: reassociate (`Reconnector::forceReconnect`)
  -> radio cycle -> `ESP.restart()`; a reply resets. After a watchdog restart (RTC_NOINIT flag +
  ESP_RST_SW) another restart waits for 30 min uptime. No screen diagnostics (user decision). Research:
  agentic-config `research/esp32s3-wifi-silent-link-watchdog.md`; root cause unproven.
- lcd-dongle Discord notice (user request): once connected after a watchdog restart, its own task posts
  "Relinking did not work, restarted." (CA bundle, no setInsecure, max 3 tries 60 s apart). URL only at
  build time: env `DONGLE_WEBHOOK_URL` or git-ignored `.webhook_url`, validated, never logged; empty = off.
- esp32-deck-3.5 (user decisions): portrait, Layout A rows (code, H:MM, :SS, AM/PM + date; alarm
  row adds bell + `7:05 AM`); 7 bottom tabs; idle screen chosen per tab (Clock/Photo 1/Photo 2/
  Stopwatch/Timer), touch wakes to the same tab, no idle on Touchpad/Macros or while stopwatch/timer
  runs; stopwatch MM:SS (no tenths, 1 s redraw), timer to 23:59:59, both from zero after restart;
  timer rings like the alarm (bell 60% -> beep 90% after 5 min) until a tap; alarm = esp32-deck;
  Wi-Fi reset = 2 fingers still 10 s on any tab except Touchpad (touch reports max 2 points); update
  mode via hidden long-press (no crash-loop guard); dev + prod builds; AP `ESP_DECK35_<YYMMDD>`,
  random 12-char password per build, creds survive reflash; USB badge on Touchpad/Macros; Arduino_GFX
  only to flush a LovyanGFX sprite (LovyanGFX has no AXS15231B panel), full-frame flushes (~50 ms);
  USB identity 303a:7D35 "esp32-projects"/"ESP32 Deck 3.5" (private PID, collision caveat in README).
- esp32-deck-3.5-hid (user decisions): 180-deg rotated native portrait (`kDisplayRotation = 0`,
  `kTouchFlipX/Y = false`); 6 tabs (Clock with PH/UTC/ET/AU/IND +5:30 and no alarm/audio, 1 Photo,
  Touchpad with Left/Right buttons + 2-finger drag, 9 sequential 100 ms macros, 17-key external numpad
  with `Bksp` top-left instead of Num Lock, Passman v3 typer); only Clock and Photo can be Idle (5-min
  inactivity timeout on all tabs releases HID and switches to Idle); live CPU/RAM in Idle box; 95% for
  5 min health restart; Wi-Fi creds, idle choice, and Passman `/store.bin` survive reflashes/reboots,
  erased by 2-finger 10 s factory reset on non-Touchpad tabs; Passman types characters individually at
  human pace (`30 ms` hold + `55 ms` gap = `85 ms` <= 100 ms/char); AP `ESP_DECK35H_<YYMMDD>`; separate
  USB PIDs `303a:7D36` (`jc3248-dev`, HID+CDC) and `303a:7D37` (`jc3248-prod`, pure HID only).

## Current work
- esp32-deck-3.5-display: MR !8 merged into `main` (`ae0bf33`).
- esp32-deck-3.5-hid: MR !9 (`ai/esp32-deck-3.5-hid`) open. All local checks pass (130 native tests,
  14 preview PPMs, `pio check`, `jc3248-dev` & `jc3248-prod` with `check_usb_symbols: OK`, 94 pytest,
  `./manual_cicd_lint.sh`). Flashed on JC3248W535; applied 180-deg orientation flip, touchpad I2C
  glitch/debounce/2-finger-drag/scroll fixes, and distinct dev/prod USB PIDs (`0x7D36`/`0x7D37`).
- lcd-dongle: MR !5 (Wi-Fi base + USB HID web app) is merged; prod build not yet flashed. MR !7
  (`ai/lcd-dongle-link-watchdog`): link watchdog + Discord notice, open; review clean, qa functional
  check passed; compile/native-tested only. Next: the user flashes it and runs README check 12 (silent
  dead link). Companion agentic-config MR !73 holds the research note; !7's description doesn't link
  !73 yet (token lacked MR edit scope).
- esp32-deck-3.5 on `ai/esp32-deck-3.5`: implemented, reviewed (clean after one fix round), qa
  functional check passed (lint, 203 native tests, previews, both builds, pytest, privacy guard, setup
  page). MR !6 open; the user merges it only after board testing passes. The DEV build is flashed on the board (verified write, board stays attached to WSL);
  its flash log shows boot, `audio ready`, saved Wi-Fi creds and a synced clock. The user's checklist
  results are not reported yet.
- Still needed (user's board checklist, not yet done): colours/upright, touch accuracy, Wi-Fi setup
  via QR then the 5 clocks, both photos, stopwatch/timer (timer rings, tap stops), alarm 2 min ahead
  (trace stops), update-mode confirm; then USB HID on Windows (detach from WSL first); then the prod
  build (only after dev update mode works; re-check update mode from prod at once).
- USB identity: the first dev flash enumerated 303a:1001 with the devkit product string (core 3.3.12
  calls USB.begin() before setup() when CDC is on boot, so runtime setters are ignored). Fixed in the MR
  with a project variant `variants/jc3248w535/pins_arduino.h` (303a:7D35); not yet board-verified.
- Colour order (`rgb565_nonswapped`) and the 180-degree sprite turn are unverified on the panel.
- esp32-deck items still not board-verified: heap flat over 30-60 min, alarm/bell sound with audio
  kept open, resume, catch-up, health restart (README status table).

## Gotchas
- ES3C28P and JC3248W535 have no battery-backed RTC; Wi-Fi without DNS breaks SNTP.
- NimBLE: `CONFIG_BT_NIMBLE_MAX_BONDS` is ignored (use `-DMYNEWT_VAL_BLE_STORE_MAX_BONDS`);
  `setCallbacks(ptr)` deletes callbacks on deinit unless `false` is passed.
- cppcheck can't parse the GCC 14 headers (`check_skip_packages`); ArduinoJson needs a suppression.
- Don't run two pio builds in the same folder at once; after flag changes `-t clean` may be needed.
- `include/build_gen.h` (passman, lcd-dongle, esp32-deck-3.5) holds the AP password and, for lcd-dongle,
  the webhook URL when set: git-ignored, never put it in git; firmware built with a webhook URL is not shared.
- CYD variants differ: the CYD2USB is ST7789 (invert off, offset 0, touch offset 4, touch
  x 450-3650 / y 350-3720); ILI9341 defaults show a mirrored, clipped picture there.
- esp32-deck builds run `tools/media_prebuild.py`; a fresh worktree lacks `media/` and `include/secrets.h`.
  Its audio task stack is 4 KB: keep buffers `static`.
- millis() maths: always a clamped/signed elapsed helper with a fresh `now` per tick.
- lcd-dongle under WSL: Windows owns the HID device, so attaching needs `usbipd bind --force` (admin);
  Windows gets it back only after `usbipd unbind` + replug. The 1200 bps touch re-enumerates the board as
  the ROM device 303a:1001, so `pio -t upload` can lose the port: flash with esptool on the ROM by-id port.
  `lsusb` isn't installed: read `/sys/bus/usb/devices/*`.
- JC3248W535: the AXS15231B panel has no usable hardware rotation (portrait upright = software rotation
  2; touch x' = 319-x, y' = 479-y); partial window writes are unproven; touch reports max 2 points and
  the 2nd point drops out up to ~1.5 s with unstable ids (debounce, match by position); I2S BCLK 42 /
  LRCK 2 / DOUT 41; the first flash from built-in USB-JTAG to a TinyUSB build breaks the usbipd bind
  (one admin `usbipd bind --busid <id>`), later reflashes and update mode kept it.
- JC3248W535 USB HID dev->prod switching on Windows: reusing the same VID/PID for HID+CDC (dev) and
  HID-only (prod) causes Windows to cache the old composite descriptor so `tud_mounted()` is true
  (green USB badge) while Windows drops HID reports. Give dev and prod distinct PIDs (e.g. `0x7D36` /
  `0x7D37`). Also always flash via the ROM port (`usb-Espressif_USB_JTAG_serial_debug_unit_*`), not the
  running app's CDC port.
- AXS15231B touchpad: transient `!s.valid` I2C errors must NOT feed `count=0` (causes cursor stutter
  and ghost double-taps); avoid 50 ms full-frame display flushes during touch; use 40 ms lift debounce
  + tap cooldown, keep held Left/Right buttons latched during 2-finger dropout grace even before 2
  simultaneous points are reported, and translate virtual 2-finger points by smooth survivor delta in
  `FrameFilter` so 2-finger scroll continues through 2->1 dropouts.
- `pkill -f`/`pgrep -f` patterns can match and kill the calling shell: kill by PID.
- Waveshare's demo says BOOT is GPIO9; the schematic (and the board) say GPIO0.
