# esp32-projects
_Last checkpoint: 2026-11-23_

## Purpose
ESP32 / Arduino firmware projects, one PlatformIO project per folder. Three board families:
- ES3C28P ESP32-S3 2.8" touch display (16 MB flash, OPI PSRAM, ES8311 codec): `esp32-deck/`
  (clock with daily alarm, MJPEG cameras, GIF, solid colour, BLE touchpad, icon tabs),
  `world-clock/`, `mjpeg-viewer/`, `touchpad/`.
- CYD2USB (ESP32-2432S028R, classic ESP32-D0WD-V3, 4 MB flash, no PSRAM, ST7789 320x240, XPT2046
  touch, CH340): `passman-phystool-hid/`, a hardware password typer (passman v3 JSON uploaded over a
  Wi-Fi QR hotspot, typed as a BLE HID keyboard).
- Waveshare ESP32-S3-LCD-1.47 (ESP32-S3R8 rev v0.2, 8 MB octal PSRAM, 16 MB quad flash, native USB,
  ST7789 172x320 used landscape, WS2812 LED GPIO38, BOOT GPIO0, no touch): `lcd-dongle-hid-web/`, a
  USB keyboard+mouse dongle (never mass storage) with a PIN-protected LAN web app: mode 0 anti-idle
  (default at power-up), 1 password sender (passman JSON), 2 macro keys, 3 string sender with T9 pad,
  4 on-page keyboard, 5 touchpad.

## Stack and layout
- PlatformIO, Arduino on espressif32@8.0.0 (core 3.3.12 / IDF 5.5), LovyanGFX 1.2.36,
  NimBLE-Arduino 2.5.2, ArduinoJson 7.4.3, links2004/WebSockets 2.7.3 (lcd-dongle). C++17 native tests.
- Each project: `platformio.ini`, `src/` (glue), `include/`, `lib/` (pure, tested logic), `test/`.
  `initial_setup/` holds the WSL + PlatformIO setup and the ES3C28P reference.
- ES3C28P projects commit `secrets.example.h`; `include/secrets.h` (Wi-Fi) is git-ignored.
- esp32-deck: `src/main.cpp`, `net_time.*`, `https_time.*`, `radio.*`, `audio.*`, `config.h`
  (`cfg::`), `store.*`, `flashlog.*`, `rtc_state.*`; libs `clockcore`, `tone`, `eventlog`, `layout`,
  `deck`, `ui`. world-clock has its own copy of `lib/clockcore`.
- passman: `src/portal.*`, `storage.*`, `ble_kbd.*`, `ui.*`; libs `store`, `keymap`, `wifiqr`,
  `bootmode`, `bondpolicy`, `ui`; `tools/build_prebuild.py` -> `include/build_gen.h`.
- lcd-dongle-hid-web: `src/main.cpp` (modes, BOOT, PIN), `net.*` (STA retry machine, mDNS,
  diagnostics), `portal.*` (setup AP), `api.*` (WebServer :80 + WebSockets :81), `hid.*` (one HID
  task + queue), `anti.*`, `storefs.*` (LittleFS), `button.*` (5 ms BOOT sampler task), `led.*`,
  `creds.*`, `log.h` (LOGF, compiled out in prod); libs `netsetup`, `wifiqr`, `ui`, `hidlogic`
  (auth/session/lockout, macros, anti-idle, request validation), `store`, `keymap` (passman copies);
  `web/setup.html` + `web/app.html` embedded by `tools/build_prebuild.py`; `web/mock/mock.js` +
  `web/test/app_test.html` (dev only); `tools/check_usb_symbols.py`; `docs/research-usb-hid.md`.

## How to build, test, run
From a project folder:
- `pio test -e native`; `pio test -e preview` (screens to PPM in `preview/`, git-ignored).
- `pio check -e native --skip-packages --severity=high --severity=medium --severity=low --fail-on-defect=high --fail-on-defect=medium`
- esp32-deck `pio run -e es3c28p`; passman `pio run -e cyd`; lcd-dongle `pio run -e lcd147-dev`
  (CDC serial + logs, 1200 bps touch) and `-e lcd147-prod` (HID only; post-build symbol check fails
  on any MSC/CDC code). `./manual_cicd_lint.sh` from the repo root before every push.
- lcd-dongle page preview: `python3 -m http.server 8000` in `web/`, open `app.html?mock=1`;
  page tests: headless Chrome on `test/app_test.html`.
- Serial 115200 via pyserial from `~/.platformio/penv/bin/python`. Board from WSL: platform-std:esp-board
  skill (usbipd); use `/dev/serial/by-id/...` paths. esptool: `~/.platformio/packages/tool-esptool/esptool`.
  Opening the port resets the board.
- esp32-deck: serial command `log` dumps the flash log; coredump (ELF) at 0xFF0000, 64 KB
  (`esptool read-flash 0xFF0000 0x10000 <file>`, decode with esp-coredump against the same build).

## Deploy target
Bare metal, flashed over USB. No server side. ES3C28P battery: 1-cell LiPo, MX1.25 plug.

## Conventions
- GitLab is the source of truth; CI `lint_all` on MRs, `sync_to_github_remove_sensitive` after merge.
- CI runs `pio check -e native` and `pio test -e native` for every `platformio.ini`; no `pio run` in
  CI (user decision; firmware builds and previews stay local).
- Each app `[env]`: `check_src_filters = +<src/> +<include/> +<lib/>`, `check_skip_packages = yes`;
  keep `[env:native]` (`test_ignore = test_preview`, `lib_ignore = ui` with a preview env).
- Add generated files to both `.gitignore` and `gitignore` (mirror copy).
- `manual_cicd_lint.sh` = agentic-config template + local `lint_platformio` / `test_platformio`.
- Serial lines prefixed by module; never log labels, usernames, passwords, PINs, session ids,
  typed text, URLs or the passkey.
- Work on the `ai/` branch in the user's checkout, not a worktree (user preference).
- Board testing from WSL only: no Windows-side commands (PowerShell etc.) except usbipd (user rule).

## Decisions and rationale
- esp32-deck: SNTP rounds + HTTPS Date fallback; zones as data, never setenv("TZ") (newlib leak);
  synthesised alarm with bell -> beep escalation; audio opened once at boot; HealthWatch restart at
  95% for 5 min; KeptState resume/catch-up (10 min); LittleFS event log.
- passman: Upload (Wi-Fi) vs Use (BLE) mode by reboot; SSID `ESP_PASSMAN_HID_<YYMMDD>`, random AP
  password per build shown as QR; every reflash wipes the store; US ASCII typing.
- lcd-dongle (user decisions): setup AP `ESP_DONGLE_<YYMMDD>`, AP password random per build (QR holds
  it, screen shows only SSID + the default SoftAP address); Wi-Fi creds in NVS survive reflash; STA retry: 5 x 10 s
  (violet blink) then red 1 s / 10 s attempt forever, never back to the AP; LED off when connected;
  landscape screens, connected = IP + PIN; screen off 2 min after boot or BOOT press, a link drop
  never wakes it; BOOT short press wakes, 10 s hold = factory reset (Wi-Fi, store, anti-idle).
- lcd-dongle HID: TinyUSB keyboard+mouse, `board_build.variant = waveshare_esp32_s3_lcd_147`
  (303a:828a, "Waveshare"/"ESP32-S3-LCD-1.47"; -DUSB_VID/PID don't work); random 6-digit PIN per boot
  (drawn after Wi-Fi start), 128-bit HttpOnly SameSite=Strict session, 5 failures -> 30 s doubling to
  15 min; 3 min idle ends the session and reverts to mode 0; Host/Origin checks, single-use WS tickets;
  mode 0 default F15 every 45-60 s (options mouse1px, swipe, mouse_f15; NVS `anti`, Test button);
  password JSON in LittleFS survives reflash, never returned to the page; macros 100 ms per key, last
  key held one more step; US layout only.

## Current work
- MR !5 (`ai/lcd-dongle-hid-web`, commit d5dc505): lcd-dongle Wi-Fi base + USB HID web app. Open; the
  user is testing on Windows (phase B typing, red LED, reflash keeps creds, F15 keeps awake are README
  manual tests). Prod build not yet flashed (BOOT+RESET flow untested).
- Open points: the original connect-mode BOOT stall never reproduced (sampling moved to its own task);
  `/scan` blocks ~3 s; captive popup doesn't auto-open; the user's PC can't reach the dongle through
  its multi-LAN routing (the phone can; not firmware).
- MR !3 (passman) and !4 (esp32-deck alarm/log) are merged. esp32-deck items still not board-verified:
  heap flat over 30-60 min, alarm/bell sound, resume, catch-up, health restart (README status table).

## Gotchas
- ES3C28P has no battery-backed RTC; Wi-Fi without DNS breaks SNTP.
- NimBLE: `CONFIG_BT_NIMBLE_MAX_BONDS` is ignored (use `-DMYNEWT_VAL_BLE_STORE_MAX_BONDS`);
  `setCallbacks(ptr)` deletes callbacks on deinit unless `false` is passed.
- cppcheck can't parse the GCC 14 headers (`check_skip_packages`); ArduinoJson needs a suppression.
- Don't run two pio builds in the same folder at once; after flag changes `-t clean` may be needed.
- `include/build_gen.h` (passman, lcd-dongle) holds the AP password: git-ignored, never commit it.
- CYD variants differ: the CYD2USB is ST7789 (invert off, panel offset 0, touch offset 4, touch
  x 450-3650 / y 350-3720); ILI9341 defaults show a mirrored, clipped picture there.
- esp32-deck builds run `tools/media_prebuild.py` (`include/media_gen_*.h` from `media/`); a fresh
  worktree lacks `media/` and `include/secrets.h`. Its audio task stack is 4 KB: keep buffers `static`.
- millis() maths: always use a clamped/signed elapsed helper and tick with a fresh clock; a stale
  `now` once ended every lcd-dongle session at login (unsigned wrap).
- lcd-dongle under WSL: Windows owns the HID device, so attaching needs `usbipd bind --force`
  (admin) and Windows gets it back only after `usbipd unbind` + replug; the 1200 bps touch
  re-enumerates the board as the ROM device 303a:1001, so `pio -t upload` loses the port: flash with
  esptool (0x0, 0x8000, 0xe000 boot_app0, 0x10000) on the ROM by-id port. First flash over older
  JTAG-serial firmware also needs this. `lsusb` isn't installed: read `/sys/bus/usb/devices/*`.
- lcd-dongle dev log: the CDC port re-enumerates on every reboot, so a late logger misses
  `net: connected`; a BOOT wake press logs the IP again.
- `pkill -f`/`pgrep -f` patterns can match and kill the calling shell: kill by PID.
- Waveshare's demo says BOOT is GPIO9; the schematic (and the board) say GPIO0.
