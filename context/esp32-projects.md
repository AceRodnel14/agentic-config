# esp32-projects
_Last checkpoint: 2026-11-17_

## Purpose
ESP32 / Arduino firmware projects, one PlatformIO project per folder. Two board families:
- ES3C28P ESP32-S3 2.8" touch display (16 MB flash, OPI PSRAM, ES8311 codec): `esp32-deck/`
  (daily use: clock with daily alarm, MJPEG cameras, GIF, solid-color screen, BLE touchpad, icon
  tabs), `world-clock/`, `mjpeg-viewer/`, `touchpad/`.
- CYD2USB (ESP32-2432S028R "Cheap Yellow Display", micro-USB + USB-C, classic ESP32-D0WD-V3,
  4 MB flash, no PSRAM, ST7789 320x240, resistive XPT2046 touch): `passman-phystool-hid/`, a
  single-user hardware password typer (upload a passman / Nextcloud "Database Backup" v3 JSON over
  a Wi-Fi QR hotspot, browse the tree on screen, type username/password as a BLE HID keyboard).

## Stack and layout
- PlatformIO, Arduino on espressif32@8.0.0 (Arduino core 3.3.12 / ESP-IDF 5.5), LovyanGFX 1.2.36,
  NimBLE-Arduino 2.5.2, ArduinoJson 7.4.3 (passman). C++17 for native tests.
- `initial_setup/` holds the VS Code + WSL + PlatformIO setup and the ES3C28P board reference.
- Each project: `platformio.ini`, `src/` (glue), `include/`, `lib/` (pure, testable logic), `test/`.
  ES3C28P projects keep `secrets.example.h` committed, `secrets.h` git-ignored (Wi-Fi credentials).
- esp32-deck: `src/main.cpp` (setup/loop, tabs, alarm), `src/net_time.*` (SNTP), `src/https_time.*`
  (HTTPS Date fallback worker), `src/radio.*` (Wi-Fi/BLE switching), `src/ble_mouse.cpp`,
  `src/audio.*` (ES8311 + I2S, opened once at boot), `src/camera_task.*`, `src/config.h` (all `cfg::`
  tunables), `src/store.*` (NVS "deck"), `src/flashlog.*`, `src/rtc_state.*`, `src/heap_info.*`,
  `src/stats.*` (CPU/MEM % strip). Libs: `lib/clockcore` (zones, `AlarmDetector` with
  `catchUp/seed`, `parseHttpDate`, `formatAlarm12`), `lib/tone` (namespace `alarm_tone`, Arduino
  has `tone()`), `lib/eventlog`, `lib/layout`, `lib/deck` (idle codes, `HealthWatch`, `KeptState`,
  `tileShowsAlarm`), `lib/ui`. world-clock has its own copy of `lib/clockcore`.
- passman-phystool-hid: `src/main.cpp` (boot, build-ID wipe, mode), `src/portal.*` (SoftAP, DNS,
  streamed upload), `src/storage.*`, `src/ble_kbd.*`, `src/ui.*`, `src/display.h` + `src/config.h`,
  `lib/store` (JSON to `/store.bin`), `lib/keymap`, `lib/wifiqr`, `lib/bootmode`, `lib/bondpolicy`,
  `lib/ui`, `tools/build_prebuild.py` (generates `include/build_gen.h`), `partitions.csv`.

## How to build, test, run
From a project folder:
- `pio test -e native`; `pio test -e preview` (screens to PPM in `preview/`, esp32-deck also
  `alarm.wav`/`beep.wav`; dev only, git-ignored).
- `pio check -e native --skip-packages --severity=high --severity=medium --fail-on-defect=high --fail-on-defect=medium`
- esp32-deck: `pio run -e es3c28p [-t upload --upload-port /dev/serial/by-id/<espressif-jtag>]`.
- passman: `pio run -e cyd [-t upload]`; bring-up overrides via `PLATFORMIO_BUILD_FLAGS`
  (`-DPANEL_ILI9341[_2]`, `-DPANEL_INVERT`, `-DPANEL_OFFSET_ROTATION`, `-DTOUCH_OFFSET_ROTATION`,
  `-DTOUCH_DEBUG`).
- `./manual_cicd_lint.sh` from the repo root before every push.
- Serial 115200. Scripts use pyserial from `~/.platformio/penv/bin/python` (system python has none);
  `pio device monitor` needs a TTY. Opening the port resets the board (ES3C28P: reason `usb`, even
  with DTR/RTS low; CYD: CH340 DTR/RTS).
- Board from WSL: platform-std:esp-board skill (usbipd). ES3C28P is "USB JTAG/serial debug unit";
  use `/dev/serial/by-id/usb-Espressif_USB_JTAG_serial_debug_unit_*` (the ttyACM number changes).
  CYD is CH340 (`/dev/ttyUSB0`).
- esp32-deck serial command `log` dumps the flash log. esptool:
  `~/.platformio/packages/tool-esptool/esptool`. Coredump (ELF) at 0xFF0000, 64 KB:
  `esptool read-flash 0xFF0000 0x10000 <file>`, decode with esp-coredump against the same build.

## Deploy target
Bare metal, flashed over USB. No server side.
- ES3C28P battery: 3.7 V single-cell LiPo with a 1.25 mm 2-pin plug (MX1.25), not JST PH 2.0;
  check polarity on the silkscreen. TP4054 charges at ~290 mA: protected cell, 300 mAh or more.

## Conventions
- GitLab is the source of truth; CI from the shared gitlab-actions templates: `lint_all` on MRs
  and `sync_to_github_remove_sensitive` after a merge (one-way GitHub mirror, `.substitute`).
- CI runs, for every `platformio.ini`, `pio check -e native --skip-packages` (fails on high or
  medium) and `pio test -e native`. Override of embedded.md (user decision): no `pio run` in CI;
  firmware builds, device-env checks and previews stay local.
- Each app's `[env]` sets `check_src_filters = +<src/> +<include/> +<lib/>` and
  `check_skip_packages = yes`; keep an `[env:native]` (with `test_ignore = test_preview`,
  `lib_ignore = ui` when there is a preview env).
- Both `.gitignore` (used by git) and `gitignore` (mirror copy) list generated files; add to both.
- `manual_cicd_lint.sh` is the agentic-config template plus two marked local additions
  (`lint_platformio`, `test_platformio`); keep them when refreshing.
- pio's `--severity` is a display filter, not a minimum: list every level.
- Pure logic in `lib/` with native Unity tests; tests never go into the firmware build.
- Serial lines are prefixed by module (`radio:`, `sntp:`, `alarm:`, `audio:`, `heap:`, `health:`,
  `deck:`, `portal:`, `ble:`, ...). Alarm lines carry time and zone. passman never logs labels,
  usernames, passwords, URLs or the passkey.
- Work on the `ai/` branch in the user's checkout (`/home/<user>/esp32-projects`), not a separate
  worktree (user preference; change-scope blocks deletes outside the session folder).

## Decisions and rationale
- esp32-deck time sync: SNTP rounds of 50 s with three servers, one HTTPS Date fallback per failed
  round in a worker task, background sync gives up at 75 s, warm resets keep RTC time, results
  checked with `clockcore::timeAcceptable` (year >= 2026).
- Time zones are data (offsets + DST rules, POSIX string in a comment); `toLocal(utc, Zone)` is pure
  maths, tested against host libc. Never use setenv("TZ")/tzset/localtime on the device: newlib's
  setenv leaks ~23 B per change (it exhausted the heap in ~45 min and silenced the alarm).
- Tabs: Clock, Camera 1..N, GIF, Color, Touchpad; idle codes stored by code (Clock 0, GIF 1 default,
  Camera k = 2+k, Color 6); color index saved only while Color is the idle display.
- Alarm sound is synthesised (`lib/tone`). Escalation: bell (4 beeps of 2048 + 4096 Hz per second)
  first, then after `cfg::kAlarmEscalateMs` (5 min, epoch time from the first ring) the louder beep
  (880 Hz, 300/700 ms, level 32000). The media converter is GIF only; videos are converted one-off
  to `media/gif.gif` (git-ignored) with ffmpeg (15 fps, 320x240, palettegen).
- Alarm tile: while armed, the alarm zone's tile shows an alarm glyph and `7:05 AM` instead of
  seconds. Picker: Cancel / ON-OFF / bell (speaker test, same tone) / Save.
- Audio (ES8311 + I2S) opens once at boot and stays open, muted, amp off, writing zeros, so an
  alarm never allocates at ring time (small constant power cost). Each start resets the pattern.
- Health restart (`HealthWatch`): restart when CPU or internal MEM used % stays >= 95 for 5 min;
  per-signal on/off flags in `cfg`; no restart cap (user's choice).
- Alarm resume/catch-up: `KeptState` in RTC_NOINIT memory (magic + FNV-1a), trusted only on warm
  resets. A ringing alarm resumes after a restart; one missed during a reboot rings if at most
  `cfg::kAlarmCatchUpMin` (10) min late; the handled date stops a second ring.
- Flash event log (LittleFS on `spiffs`, two 16 KB files): events only (boot reason, alarm, escalation,
  resume, health restart, `heap:` lines), loop task only. Time-sync lines stay console only.
- passman-phystool-hid (user decisions): Upload mode (Wi-Fi only) and Use mode (BLE only), switched
  by reboot; SSID `ESP_PASSMAN_HID_<YYMMDD>` with a random AP password per build, shown as QR;
  every reflash wipes NVS + LittleFS via a build-ID check; plain JSON only, 768 KB cap, stored in
  plain text (documented risk); typing US ASCII, no Enter; labels ASCII only; BLE passkey on screen,
  one bond, `bt/locked` flag until Reset bonding, no accept list; partitions 2 MB app, ~1.94 MB
  LittleFS, no OTA; Android captive page doesn't auto-open (documented).

## Current work
- MR !4 (`ai/esp32-deck-alarm-log`, head 417bbe0): BLE-off panic fix, TZ leak fix (esp32-deck and
  world-clock), audio open from boot, tone + beep escalation, alarm tile, speaker-test bell, health
  restart, resume/catch-up, flash log with heap lines. Open. MR !2 (bell test) is folded in; the
  user closes it.
- Root causes of "alarm doesn't fire / bell silent": the BLE-off panic (NimBLE deleted static
  callbacks; fixed with `setCallbacks(&callbacks, false)`) rebooted the deck in the alarm minute,
  and the setenv leak exhausted internal RAM so I2S and newlib locks failed.
- Board-verified on the current build: `audio: ready`, `log` dump. NOT YET VERIFIED (README status
  table): heap flat over 30-60 min, no idle hiss, alarm/bell sound, resume, catch-up, bell->beep,
  the 4 zone tiles, health restart, alarm on the Touchpad tab. world-clock: native tests only.
- Open points (esp32-deck): GIF frame ~330 ms; NimBLE `ble_hs_stop ... rc=2` at BLE off; tune the
  95% memory threshold from heap logs.
- MR !3 (`ai/passman-phystool-hid`): open; CYD2USB board checks passed. Not tested: iPhone upload,
  the single-USB ILI9341 CYD. agentic-config MRs !56 (research note) and !57 (platform-std 0.3.17)
  open.
- Unused worktree `/home/<user>/esp32-projects-alarm-log`: the user removes it.

## Gotchas
- ES3C28P has no battery-backed RTC: after a power loss the clock and alarm wait for a sync.
- On a cold boot, or a warm reboot more than `cfg::kAlarmCatchUpMin` (10) min after the alarm
  minute, that day's alarm is skipped; warm reboots within 10 min catch up and a ringing alarm
  resumes. Saving the alarm inside its own minute also skips it.
- A Wi-Fi network without working DNS breaks SNTP; check `radio:` and `sntp:` serial lines.
- `CONFIG_BT_NIMBLE_MAX_BONDS` is ignored; use `-DMYNEWT_VAL_BLE_STORE_MAX_BONDS`.
- NimBLE `setCallbacks(ptr)` deletes the callbacks on deinit by default: pass `false` for statics.
- cppcheck can't parse the GCC 14 headers: `check_skip_packages = yes`. passman also suppresses
  `preprocessorErrorDirective` in ArduinoJson headers.
- A TLS connect can't be interrupted (Wi-Fi may stay up ~5 s after the alarm starts).
- esp32-deck builds run `tools/media_prebuild.py` (regenerates `include/media_gen_*.h` from
  `media/`); a fresh worktree lacks `media/` and `include/secrets.h`.
- The esp32-deck audio task stack is 4 KB: keep large buffers `static`.
- CYD variants differ: the CYD2USB is ST7789 (invert off, panel offset 0, touch offset 4, touch
  x 450-3650 / y 350-3720); ILI9341 defaults show a mirrored, clipped picture there.
- After a build-flag change pio may fail in the `ar` step (missing NimBLE `.o`):
  `pio run -e cyd -t clean`. Don't run two pio builds in the same folder at once.
- passman `include/build_gen.h` holds the AP password: git-ignored, never commit it.
- Boot prints "No core dump partition found" on the CYD (harmless).
