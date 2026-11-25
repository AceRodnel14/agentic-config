---
trigger: model_decision
description: "ESP32, Arduino, PlatformIO firmware, BLE/Wi-Fi, or microcontroller hardware changes"
---

# Embedded standards (ESP32 / Arduino with PlatformIO)

## Starting board control (initialization)
Board control is off at the start of every session. Building and host-side tests
(`pio run`, `pio test -e native`, `pio check`) need no board and run freely.
Before the first action that needs the physical board, ask the user whether to start
controlling it. On yes, run the `platform-std-esp-board` skill, which:
1. unlocks board commands for this session,
2. runs `usbipd.exe list` and finds the board (asks if unsure which device),
3. gets it shared if needed (`usbipd bind` needs Windows admin: the user runs it or
   approves a UAC prompt),
4. attaches it with `usbipd.exe attach --wsl --busid <BUSID> --auto-attach` in the background,
5. checks `/dev/ttyUSB*`, `/dev/ttyACM*` and `pio device list`.
After that, flashing, erasing and the serial monitor run without further prompts.
`/platform-std-esp-board stop` detaches the board and locks control again.
One-time Windows prerequisite: `winget install usbipd`.
WSL is already prepared: PlatformIO (`uv tool install platformio`), its udev rules in
`/etc/udev/rules.d/99-platformio-udev.rules`, and the user is in `dialout`.

## Project conventions
- One `platformio.ini` with explicit `platform`, `board`, `framework` and pinned
  versions (`platform = espressif32@<version>`), plus `monitor_speed`.
- Code in `src/`, shared code in `lib/`, tests in `test/` (Unity). Keep a `native`
  environment for logic that can be unit-tested without hardware.
- Wi-Fi credentials and keys never in git: a git-ignored `include/secrets.h` with a
  committed `secrets.example.h`.
- Web UIs served by the device follow the ESP section of frontend.md.
- CI builds every environment with `pio run`; flashing happens only locally.

## Classic ESP32 (ESP32-D0WD) with BLE and Wi-Fi
- The classic ESP32's BLE controller cannot resolve RPAs (NimBLE uses host-based privacy
  there, unlike S3/C3): never restrict bonded hosts with the controller accept list, or RPA
  hosts are locked out. Protect a single bond with MITM passkey pairing (DisplayOnly when the
  board has a screen) and an app-level bond lock that refuses new pairing until the user resets
  the bond (verified with a Windows host).
- Limit bonds with `-DMYNEWT_VAL_BLE_STORE_MAX_BONDS=<n>`; `CONFIG_BT_NIMBLE_MAX_BONDS` is ignored.
- Firmware linking both Wi-Fi and NimBLE is about 1.8 MB on espressif32@8.0.0: on 4 MB boards
  use a custom no-OTA `partitions.csv` with a 2 MB app slot.
