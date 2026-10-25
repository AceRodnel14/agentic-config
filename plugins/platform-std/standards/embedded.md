# Embedded standards (ESP32 / Arduino with PlatformIO)

## Starting board control (initialization)
Board control is off at the start of every session. Building and host-side tests
(`pio run`, `pio test -e native`, `pio check`) need no board and run freely.
Before the first action that needs the physical board, ask the user whether to start
controlling it. On yes, run the `platform-std:esp-board` skill, which:
1. unlocks board commands for this session,
2. runs `usbipd.exe list` and finds the board (asks if unsure which device),
3. gets it shared if needed (`usbipd bind` needs Windows admin: the user runs it or
   approves a UAC prompt),
4. attaches it with `usbipd.exe attach --wsl --busid <BUSID> --auto-attach` in the background,
5. checks `/dev/ttyUSB*`, `/dev/ttyACM*` and `pio device list`.
After that, flashing, erasing and the serial monitor run without further prompts.
`/platform-std:esp-board stop` detaches the board and locks control again.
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
