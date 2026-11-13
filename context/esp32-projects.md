# esp32-projects
_Last checkpoint: 2026-11-13_

## Purpose
ESP32 / Arduino firmware projects for the ES3C28P ESP32-S3 2.8" touch display board, one
PlatformIO project per folder. The main one in daily use is `esp32-deck/` (clock with daily
alarm, MJPEG cameras, GIF, solid-color screen, BLE touchpad in one firmware with icon tabs).

## Stack and layout
- PlatformIO, Arduino framework on espressif32@8.0.0 (Arduino core 3.3.12 / ESP-IDF 5.5),
  LovyanGFX 1.2.36, NimBLE-Arduino 2.5.2. C++17 for the native tests.
- Projects: `esp32-deck/`, `world-clock/`, `mjpeg-viewer/`, `touchpad/`. `initial_setup/` holds
  the VS Code + WSL + PlatformIO setup and the ES3C28P board reference (not a project).
- Each project: `platformio.ini`, `src/`, `include/` (`secrets.example.h` committed,
  `secrets.h` git-ignored with Wi-Fi credentials), `lib/` (pure, testable logic), `test/`.
- esp32-deck key files: `src/main.cpp` (setup/loop, tabs, alarm), `src/net_time.*` (non-blocking
  SNTP state machine), `src/https_time.*` (HTTPS Date fallback worker task), `src/radio.*`
  (Wi-Fi/BLE switching), `src/camera_task.*` (camera worker), `src/config.h` (timings),
  `lib/clockcore` (time zones, alarm detector, `timeAcceptable`, `parseHttpDate`, `keepTimeOnBoot`),
  `lib/layout/layout.h` (tab order and hit rects), `lib/deck` (idle codes, radio rules, color
  palette), `lib/ui` (drawing, tab icons), `src/store.*` (NVS namespace "deck").

## How to build, test, run
From a project folder (e.g. `esp32-deck/`):
- `pio test -e native` (unit tests of the pure logic)
- `pio run -e es3c28p` / `pio run -e es3c28p -t upload`
- `pio check --skip-packages -e es3c28p`
- `pio test -e preview` (renders every screen to PPM in `preview/`, dev only)
- Serial at 115200. From scripts use pyserial (`~/.platformio/penv/bin/python`); `pio device
  monitor` needs a TTY.
- Board from WSL: usbipd attach (board shows as "USB JTAG/serial debug unit", `/dev/ttyACM0`);
  use the platform-std:esp-board skill.

## Deploy target
Bare metal: flashed over USB to the ES3C28P board (ESP32-S3, 16 MB flash, OPI PSRAM).
No server side.

## Conventions
- GitLab is the source of truth; CI comes from the shared gitlab-actions templates: `lint_all`
  on MRs and `sync_to_github_remove_sensitive` after a merge (one-way GitHub mirror, sensitive
  values replaced by the GitLab-only `.substitute` mapping).
- CI (`lint_all`, gitlab-actions jobs `lint_platformio` + `test_platformio`) runs, for every
  `platformio.ini`, `pio check -e native --skip-packages` (fails on high or medium defects) and
  `pio test -e native`. Override of embedded.md (user decision): no `pio run` in CI; firmware
  builds, `pio check -e es3c28p` and `pio test -e preview` stay local.
- Each app's `[env]` sets `check_src_filters = +<src/> +<include/> +<lib/>` so `pio check` also
  scans `lib/` (pio's default skips it); a new app copies this line and keeps an `[env:native]`.
- `manual_cicd_lint.sh` at the root is the agentic-config template plus two marked local additions
  (`lint_platformio`, `test_platformio`, mirroring gitlab-actions `jobs/lint.yml`). Keep them when
  refreshing the copy from the template. Run it before every push; everything must pass.
- pio's `--severity` is a display filter, not a minimum: list every level (`--severity=high
  --severity=medium`), or high defects are hidden and the check passes.
- Pure logic lives in `lib/` with native Unity tests; tests never go into the firmware build.
- Serial log lines are prefixed by module (`radio:`, `sntp:`, `https:`, `time:`, `resync:`,
  `alarm:`, `cam:`, `deck:`).

## Decisions and rationale
- Time sync (esp32-deck), after the device hung on "Getting the time..." and missed an alarm:
  - Boot sync runs SNTP rounds of 50 s (`kBootRoundMs`) with three servers: pool.ntp.org,
    time.cloudflare.com, and time.google.com's fixed anycast IP (no DNS needed). SNTP is
    never restarted inside a round: the old 20 s restart undid lwIP's 15 s-per-server rotation.
  - After each failed round, one HTTPS Date fallback to Cloudflare's public resolver IP over
    port 443, certificate verified with the built-in CA bundle (the IP SAN verifies). Runs in a
    worker task so it never blocks `loop()`; Wi-Fi off waits for `https_time::idle()`.
  - Background (daily and warm-boot) sync: SNTP, then one HTTPS attempt 40 s after the sync
    start (`kDailyNtpMs`, measured from sync start so a flapping link still reaches it), gives
    up at 75 s (`kDailyGiveUpMs`). One HTTPS attempt per background sync (user's choice).
  - Warm resets (software, panic, watchdogs, brownout, USB, deep sleep) keep the RTC time: the
    clock and alarm run immediately and a background sync follows. Power-on, reset button and
    unknown are cold and use the blocking boot sync.
  - Every time result is checked with `clockcore::timeAcceptable` (year >= 2026) before use.

- Tabs (esp32-deck): Clock, Camera 1..N, GIF (film-reel icon), Color (picture icon), Touchpad;
  `tabCount = cams + 4` (8 tabs of 40 px at 4 cameras). Color tab: solid fill picked from 8 dark
  colors (`deck::kSolidColors`, buttons along the bottom); can be the idle display (full-screen
  color only). Idle codes are stored by code, not tab index: Clock 0, GIF 1 (default),
  Camera k = 2+k, Color 6; unknown codes fall back to GIF.
- The color index (NVS key "color") is saved only while Color is the idle display (on ticking
  its checkbox, or a color tap while it is the idle tab); otherwise the tab starts black.
  User's rule, to avoid needless flash writes.

## Current work
- MR !1 (`ai/repo-setup`, initial repo setup + time-sync fix + Color tab) is open, not merged.
  Its description states the testing accurately.
- C++ lint/tests in CI: gitlab-actions MR (`ai/platformio-lint`) adds the PlatformIO jobs to
  `lint_all`; merge it before MR !1 so MR !1's pipeline shows them.
- Open manual checks: alarm rings after a two-finger warm restart; real unplug cold boot;
  cold-boot recovery on a Wi-Fi network without working DNS; background sync on a flapping link;
  tap-through of the Color tab (buttons, idle checkbox, saved color after restart).

## Gotchas
- The board has no battery-backed RTC: after a power loss the clock and alarm wait for a sync.
- One Wi-Fi network the board joined had no working DNS (DNS = gateway, no second DNS); name
  lookups failed and SNTP never started. The serial `radio: ip/gateway/dns` and per-server
  `sntp: server N ... reach` lines show this.
- `-DCONFIG_BT_NIMBLE_MAX_BONDS` is ignored (core sdkconfig redefines it); use
  `MYNEWT_VAL_BLE_STORE_MAX_BONDS` (`esp32-deck/platformio.ini`).
- cppcheck can't parse the GCC 14 headers: `check_skip_packages = yes`.
- A TLS connect can't be interrupted: Wi-Fi can stay up to about 5 s after the alarm starts or
  the Touchpad tab opens.
- Building runs `tools/media_prebuild.py`, which regenerates `include/media_gen_*.h` from
  `media/`; each build in the real folder needs the user's go (otherwise build in a scratch copy).
- Camera streams can stall on their own (camera server or Wi-Fi); unrelated to the time sync.
