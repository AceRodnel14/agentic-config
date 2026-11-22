---
description: Start or stop controlling an ESP32/Arduino board from WSL (usbipd attach, port check, unlock flash/monitor for this session). Use when a PlatformIO task needs the physical board, or when the user says to start/stop working with the board.
argument-hint: "[start|stop]"
---

Board control is locked until this runs: the guard refuses upload, erase, monitor,
`esptool` and `usbipd` commands in this session until the marker below exists.

## start (default)
1. Ask the user: "Start controlling the board now? I'll attach it to WSL with usbipd
   and then flash/monitor as needed." Continue only on a clear yes.
2. Unlock this session:
   `mkdir -p "${CLAUDE_PLUGIN_DATA}/board-sessions" && touch "${CLAUDE_PLUGIN_DATA}/board-sessions/${CLAUDE_SESSION_ID}"`
3. `usbipd.exe list`. If the command isn't found, usbipd-win isn't installed: ask the
   user to run `winget install usbipd` on Windows, then retry.
   Identify the board's BUSID (CP210x, CH340, FTDI, or "USB JTAG/serial" for S3/C3).
   If several devices could match, ask the user which one.
4. If its state is "Not shared", sharing needs Windows admin. Ask the user to either run
   `usbipd bind --busid <BUSID>` in an admin terminal, or approve
   `powershell.exe -Command "Start-Process usbipd -Verb RunAs -ArgumentList 'bind --busid <BUSID>'"`,
   which shows a UAC prompt they click. Re-check with `usbipd.exe list`.
5. Attach it, in the background because it keeps running to re-attach after resets:
   `usbipd.exe attach --wsl --busid <BUSID> --auto-attach`
6. Verify in WSL: `ls /dev/ttyUSB* /dev/ttyACM*` and `pio device list`. Tell the user
   which port the board is on, then continue the task.

## stop
`usbipd.exe detach --busid <BUSID>`, stop the background attach, then
`rm -f "${CLAUDE_PLUGIN_DATA}/board-sessions/${CLAUDE_SESSION_ID}"`. Confirm to the user.

Never run `usbipd unbind`, and never touch other USB devices.
