# ESP32-S3 BLE touchpad (BLE HID mouse with on-device gestures), Wi-Fi off
_Updated: 2026-11-12 · Status: adopted · Repos: esp32 projects (new "touchpad" project)_

## Question
Turn a 2.8" ESP32-S3 touch board (ILI9341 240x320, FT6336G capacitive touch on I2C, up to 2 points, BLE 5 only) into a Bluetooth LE touchpad for any computer. Decided by the user: BLE only; the board is a BLE HID **mouse** (relative X/Y, 3 buttons, vertical wheel, horizontal pan / AC Pan), all gesture recognition in firmware, NOT a Windows Precision Touchpad. Required gestures: 1-finger move, tap = left click, 2-finger tap = right click, 2-finger scroll (vertical and horizontal), long press then move = left-click drag. Targets: Windows, Linux, macOS, Android, iPad. Wi-Fi is not used at all. USB-C stays as USB-Serial/JTAG (flashing and log). (A USB HID mode was considered and dropped by the user.)
Stack: PlatformIO, Arduino, `platform = espressif32@8.0.0` (arduino-esp32 3.3.12 in the installed package).

## Recommendation
1. **Library: NimBLE-Arduino 2.5.2 (h2zero, Apache-2.0)**, using its `NimBLEHIDDevice` helper with a **custom report map written by us** (about 150 lines of firmware, no mouse library). Pin `h2zero/NimBLE-Arduino@2.5.2` next to `platform = espressif32@8.0.0`. Reasons: actively released (2.3.8 Mar, 2.4.0 Mar, 2.5.0 Apr, 2.5.1 Jul, 2.5.2 Oct 2026), fixes for arduino-esp32 >= 3.3.7 crash on init already in (2.3.8, 2.5.1), `NimBLEHIDDevice` already supports input, output and **feature** report characteristics (needed for the Resolution Multiplier), bonding in NVS, LE Secure Connections, small flash/RAM. Compile-verified (see Evidence).
   - Do not use T-vK/ESP32-BLE-Mouse: last tagged release 0.3.1 (Oct 2020), Bluedroid based, 54 open issues, README itself says macOS/iOS "not stable"; fixed descriptor without Resolution Multiplier.
   - Fallback / reference code: `hijelhub/HijelHID_BLEMouse` 0.1.0 (Mar 2026, Apache-2.0, NimBLE >= 2.3.8, tested on arduino-esp32 3.3.7; claims testing on iOS 26 with AssistiveTouch, Android 16, macOS 13, Windows 11, Ubuntu 22.04). Single maintainer, 23 commits, 8-bit wheel only, no Resolution Multiplier, descriptor not customisable. Good to read, not to depend on.
2. **Descriptor: one Mouse application collection, Report ID 1**: 3 buttons + 5 padding bits, X, Y (8-bit relative, -127..127), Wheel and AC Pan. 5-byte input report: `[buttons, dx, dy, wheel, pan]`. **Phase 1 ships the 69-byte descriptor with no feature report and detent-only scrolling** (user decision). Phase 2 (hi-res, later) swaps in the 135-byte descriptor with a Resolution Multiplier feature item per axis; every host must then forget and re-pair the device. Do not ship the 135-byte descriptor while sending detent values: Linux (kernel commit 2dc702c9) writes the maximum multiplier whenever the feature exists, and Windows does the same for hi-res mice, so detent values would scroll 1/120 of a notch. Windows caches descriptors: after any descriptor change remove and re-pair the device on every host.
3. **Firmware layout (one firmware, no extras)**: a touch task (I2C poll, gesture state machine) and the NimBLE stack. The display is used (user decision, for the bond-clear countdown): LovyanGFX drives the panel and backlight only, with the repo's existing config (compile-verified beside NimBLE). Touch is read directly with `Wire` (one 13-byte burst from register 0x02, see quirks) and is not attached to LovyanGFX (no `setTouch`), because LovyanGFX `getTouch()` ignores the event flag and does up to 6 I2C reads per call (see Evidence). The direct `Wire` read is not spiked; it is a trivial transaction. Remove the touch block from the LGFX config so it does not fight `Wire` for pins 15/16.
4. **Wi-Fi: never touch it.** Do not include `WiFi.h`, and do not call `WiFi.mode(WIFI_OFF)` (it links the whole Wi-Fi/lwIP stack: measured +534 KB flash, +19 KB static RAM, see Evidence). Arduino core does not start Wi-Fi on its own.

### Per-OS support (read the confidence column)
| Host | Pointer + buttons | Vertical wheel | AC Pan (horizontal) | Resolution Multiplier (smooth scroll) | Notes / confidence |
| :- | :- | :- | :- | :- | :- |
| Windows 10/11 | yes | yes | yes (Windows 10+; app dependent) | honoured since Windows Vista (wheel; documented by MS for hi-res mice) | HijelHID reports Windows 11 working. Descriptor cached per device, re-pair after changes. High confidence for wheel; multiplier on BLE untested here. |
| Linux (BlueZ + hid-input) | yes | yes | yes | yes, kernel 5.0+ (commit 2dc702c9, REL_WHEEL_HI_RES / REL_HWHEEL_HI_RES for Wheel and AC Pan) | High confidence (source). Kernel sets the multiplier to its max when present. |
| macOS | yes | yes | expected yes | not documented; assume ignored | Reports of BLE HID mouse scroll quirks (tiny steps) from other projects; HijelHID says "scroll may need tuning". Medium confidence, must test. |
| Android (9+) | yes | yes | yes in apps that handle horizontal scroll | inferred: uses Linux hid-input via uhid, may honour it | Medium; test. |
| iOS / iPadOS | only with AssistiveTouch on (Settings, Accessibility, Touch, AssistiveTouch) | yes | app dependent | assume ignored | HijelHID reports iOS 26.3 working with AssistiveTouch; pointer sizing/speed set in AssistiveTouch. Medium. |

Phase 2 note: with the 135-byte descriptor, Windows and Linux write the maximum multiplier on their own, so the firmware must then send 1/120-detent units to them; a host that never writes the feature leaves the default (0 = one unit per detent). Track the written value per connection and reset it to 0 on connect and disconnect. Phase 1 has no multiplier at all.

### HID report descriptor (verified to parse with hid-tools `hid-decode`, no errors, 135 bytes)
```
05 01 09 02 A1 01 85 01 09 01 A1 00            Generic Desktop, Mouse, App coll, Report ID 1, Pointer, Phys coll
05 09 19 01 29 03 15 00 25 01 95 03 75 01 81 02  3 buttons
95 01 75 05 81 03                              5 bit padding
05 01 09 30 09 31 15 81 25 7F 75 08 95 02 81 06  X, Y relative 8-bit
A1 02                                          Logical coll (vertical)
 09 48 15 00 25 01 35 01 45 78 75 02 95 01 B1 02  Resolution Multiplier feature, 2 bit, logical 0..1 = physical 1..120
 35 00 45 00 75 06 B1 03                       pad 6 bit (feature, const)
 09 38 15 81 25 7F 75 08 95 01 81 06           Wheel
C0
A1 02                                          Logical coll (horizontal)
 05 01 09 48 15 00 25 01 35 01 45 78 75 02 95 01 B1 02   Resolution Multiplier (same form)
 35 00 45 00 75 06 B1 03
 05 0C 0A 38 02 15 81 25 7F 75 08 95 01 81 06  Consumer page, AC Pan
C0
C0 C0
```
Feature report (ID 1) is 2 bytes: byte 0 low 2 bits = vertical multiplier, byte 1 low 2 bits = horizontal. The 135-byte descriptor above is **phase 2 only**. **Phase 1 descriptor (69 bytes, verified with hid-decode)**, no feature report:
```
05 01 09 02 A1 01 85 01 09 01 A1 00
05 09 19 01 29 03 15 00 25 01 95 03 75 01 81 02 95 01 75 05 81 03
05 01 09 30 09 31 09 38 15 81 25 7F 75 08 95 03 81 06
05 0C 0A 38 02 15 81 25 7F 75 08 95 01 81 06
C0 C0
```
(X, Y and Wheel share one Input item of count 3; AC Pan follows on the Consumer page.) Wheel sign: positive = scroll up (content moves down); AC Pan positive = right. No scroll-direction flag: host OS settings already invert mouse scrolling.

NimBLE setup that compiled: `NimBLEDevice::setSecurityAuth(true, false, true)` (bond, no MITM = Just Works, Secure Connections); `NimBLEHIDDevice` with `setReportMap`, `setPnp`, `setHidInfo(0x00,0x01)`, `getInputReport(1)`, `getFeatureReport(1)->setCallbacks(...)`, `setBatteryLevel`; advertising with HID service UUID and appearance `HID_MOUSE` (0x03C2); on connect `updateConnParams(handle, 6, 9, 0, 400)` (7.5 to 11.25 ms interval, latency 0); `advertiseOnDisconnect(true)` for reconnect. Apple's accessory guidelines want Interval Min >= 15 ms (11.25 ms for HID) and Min + 15 ms <= Max, so 6..9 may be refused or adjusted on Apple hosts; harmless, the host keeps its own interval (information only). Bonds persist in NVS.
- **Bond clear (user decision)**: the BOOT-button clear was declined. Instead, **holding 2 fingers still for 10 s** runs `NimBLEDevice::deleteAllBonds()`, disconnects and re-advertises. An on-screen countdown (LovyanGFX) runs for the last seconds; lifting a finger cancels it; centroid movement past the 12 px scroll threshold turns the touch into a normal scroll. This recovers from a stale bond on either side.
- **Bond limit**: NimBLE-Arduino 2.5.2 `nimconfig.h` defaults `CONFIG_BT_NIMBLE_MAX_BONDS` to 3 (verified; the prebuilt core sdkconfig also says 3), fewer than the 5 target hosts. On overflow the default store status callback is `ble_store_util_status_rr` (in `NimBLEDevice.cpp`), the round-robin handler that evicts the oldest bond, so the least recently paired host must re-pair. It can be raised with `-DCONFIG_BT_NIMBLE_MAX_BONDS=<n>` (the header uses `#ifndef`); not spiked, check NVS usage if raised.

### Gesture state machine (starting values, all tunable on hardware)
Panel is about 43 x 57 mm for 240 x 320 px, so about 5.6 px/mm. Process at a fixed 100 Hz tick (10 ms), coordinates after rotation.
- **Per-finger tracking by touch ID** (FT6336 reports a 4-bit ID per point), not by array slot. Debounce presence by 2 consecutive frames to hide ghost/stale second points on lift. Reject single-frame jumps larger than about 60 px (point merge/split).
- **States**: IDLE, ONE_PENDING (finger down, not yet moved), MOVE, DRAG_PENDING/DRAG, TWO_PENDING, SCROLL, WAIT_ALL_UP.
- **1-finger move**: stay in ONE_PENDING until travel from the down point exceeds the slop (about 8 px, 1.4 mm); then enter MOVE and release the accumulated delta (no lost motion). Dead-band of 1 px on frame-to-frame jitter (FT6336 coordinates wander 1-2 px). Fractional accumulators for dx, dy so slow motion is not quantised away; clamp per report to +-127 and carry the remainder.
- **Tap = left click**: finger up with duration <= 200 ms and travel <= slop: send button down, hold the button for 2 ticks (20 ms), then up. Single report with down and up together is dropped by some hosts; always two reports.
- **Long press then move = drag**: in ONE_PENDING, if the finger stays within the slop for 450 ms (range 400-500), send left-button down (DRAG). Moves are sent as normal motion with the button held; the button releases (after a final report) only when the finger lifts. Lift without moving is then just a click. Do not release on a short signal drop: require 2 empty frames (20 ms).
- **2-finger tap = right click**: second finger arrives within 120 ms of the first (stagger window) and the fingers are >= 30 px apart (below that the controller merges them); both lift within 250 ms of the first touch-down, each moved <= 10 px: send right-button down/up on the lift of the second finger. A 1-finger move that already passed the slop cancels the candidate.
- **2-finger scroll**: use the centroid delta. Lock the axis once centroid travel exceeds about 12 px: lock to the dominant axis when |major| >= 1.5 x |minor|, else keep undecided until it is. Axis stays locked until fewer than 2 fingers remain, and then enter WAIT_ALL_UP (the leftover finger must not move the cursor until all fingers lift). Convert: one detent per about 24 px (about 4 mm) in phase 1; in phase 2, with the multiplier enabled by the host, send hi-res units (1 unit = 1/120 detent; about 5 units per px) with the same accumulator. Optional kinetic scroll: not required, skip.
- **Acceleration**: gain = base (about 2.0 at low speed, because a 43 mm pad drives a large screen) rising with finger speed, e.g. `g = base * (1 + min(v / 600 px/s, 2))`, capped at about 6. Velocity from a 3-frame average. This is a tuning knob; ship with a simple curve and iterate by hand.
- **FT6336 quirks**: (a) do not use the on-chip gesture register (0x01), it is unreliable/unsupported on many FT6x36 firmwares; compute everything from raw points. (b) Two fingers close together (< about 30 px) can merge into one point or produce a drifting ghost; handle count dropping 2 to 1 mid-scroll as "stay in SCROLL", not as a new finger. (c) Read event flag (top 2 bits of the X high byte: 0 down, 1 up, 2 contact) plus ID and the number of points from register 0x02 in a single burst; do not rely on INT level alone. (d) Edge coordinates and palm touches: ignore points within a few px of the edge for starting a gesture.
- **Poll vs INT**: INT (GPIO 17) is level-style in polling mode (low while touched, as LovyanGFX uses it: it returns 0 when INT is high). Recommended: falling-edge interrupt wakes a task from idle, then run the 10 ms tick while any finger is down (plus a few ticks after lift); idle costs nothing. If INT misbehaves, plain 100 Hz polling works (a 13-byte read at 400 kHz is under 0.5 ms). FT6336 internal report period (register 0x88) is not known on this board; measure it (test plan) and raise it if the chip allows.
- **Report rate**: send at most one report per tick (10 ms), coalescing deltas; skip the notify when `getValue`/queue is busy rather than queueing stale motion. Connection interval 7.5-11.25 ms requested; hosts decide (iOS/macOS often enforce 15 ms, so expect 60-66 Hz there; Windows and Linux usually grant what is asked). Real BLE rate must be measured.

## Alternatives considered
- **ESP32-BLE-Mouse (T-vK) or forks**: simplest API but stale (2020), Bluedroid, fixed 8-bit descriptor; forks (leollo98 "Precision Scroll" 1.1.0, kokofixcomputers ESP32BLECombo 0.1.0) not evaluated in depth. Rejected: we need our own descriptor anyway.
- **HijelHID_BLEMouse 0.1.0**: closest ready library on NimBLE, good reference; too young and fixed descriptor. Kept as fallback.
- **Bluedroid (arduino-esp32 BLE) with a custom descriptor**: works but about 100 KB more RAM and more flash; no reason here.
- **Windows Precision Touchpad / digitizer**: excluded by the user.
- **USB HID alongside BLE**: considered, dropped by the user.

## Evidence
- Standards read: `standards/core.md`, `embedded.md` (pin `platform`, no secrets in git, CI builds `pio run`, flashing only locally). Existing notes: `xiaozhi-esp32-lcdwiki-es3c28p.md` (same board, pin map confirmed), `esp32s3-rtsp-cctv-viewer.md`.
- NimBLE-Arduino releases (2.3.8, 2.4.0, 2.5.0, 2.5.1, 2.5.2): https://github.com/h2zero/NimBLE-Arduino/releases ; PlatformIO registry shows 2.5.2 published 2026-10-25 (`pio pkg search NimBLE-Arduino`). 2.4.0 deprecated `NimBLEHIDDevice::startServices()` (services start with the server).
- T-vK: https://github.com/T-vK/ESP32-BLE-Mouse (33 commits, 54 open issues, no releases on GitHub, "macOS and iOS not stable"); registry 0.3.1 from 2020.
- HijelHID: https://github.com/HijelHub/HijelHID_BLEMouse (Apache-2.0, NimBLE >= 2.3.8, arduino-esp32 3.3.7, 125 Hz default, Just Works bonding, Windows caches descriptor, iOS needs AssistiveTouch).
- Linux Resolution Multiplier: commit "HID: input: use the Resolution Multiplier for high-resolution scrolling" (2dc702c9) https://git.kernel.org/pub/scm/linux/kernel/git/torvalds/linux.git/commit/?id=2dc702c991e3774af9d7ce410eef410ca9e2357e ; covers Wheel and AC Pan; hi-res value = raw * 120 / multiplier. Microsoft's original guidance is the old MSDN page "gg487477" (the Learn URL I tried returned 404, so Windows behaviour is from secondary sources and HijelHID's report, not verified).
- Other BLE HID mouse scroll problems on macOS (Nordic DevZone, Apple Developer Forums): https://devzone.nordicsemi.com/f/nordic-q-a/73180/how-to-add-feature-report-in-hid-mouse-example , https://developer.apple.com/forums/thread/676876 (no confirmed fix seen).
- Prior art for gestures on small ESP touch screens: https://github.com/clackups/touch-gamepad (ESP32-S3, 1/2-finger taps over BLE, GT911), https://hackster.io/ssbaker/building-a-touchscreen-mouse-with-shortcuts-013e9a (touch screen mouse on T-vK, scroll is the known pain point). No FT6336 + BLE mouse + 2-finger scroll project found.
- Descriptor check: `uv venv; uv pip install hid-tools` (0.12) then `hid-decode` on both variants: parsed cleanly (135 and 69 bytes).
- **Compile spike** (scratchpad, not in repo): `platform = espressif32@8.0.0`, board esp32-s3-devkitc-1, `qio_opi`, 16 MB, `h2zero/NimBLE-Arduino@2.5.2` + `lovyan03/LovyanGFX@1.2.36`, the repo's display config, HID server with the 135-byte descriptor, input report, feature report callbacks, bonding, `getTouch(tp,2)`: `pio run` SUCCESS, RAM 11.3% (37 KB), flash 14.5% (953 KB). Never flashed.
- **Wi-Fi spike**: same project plus `#include <WiFi.h>` and `WiFi.mode(WIFI_OFF)` in `setup()`: RAM 17.1% (55.9 KB), flash 22.7% (1.49 MB) = +19 KB RAM, +534 KB flash. Without it, `nm` of the ELF shows no `esp_wifi_init`/`esp_netif`/lwIP symbols; only `esp_wifi_*_power_domain_*` and `wifi_bt_common_module_*` (shared BT/Wi-Fi power helpers) and the `coex_*` functions are linked, from the prebuilt controller libs. Neither NimBLE-Arduino 2.5.2 nor LovyanGFX 1.2.36 pulls Wi-Fi in (its `library.properties` has no dependency).
- Prebuilt Arduino libs (`framework-arduinoespressif32-esp32s3-libs/sdkconfig`) have `CONFIG_ESP_WIFI_ENABLED=y`, `CONFIG_SW_COEXIST_ENABLE=y`, `CONFIG_BT_NIMBLE_ENABLED=y`: Wi-Fi cannot be compiled out with build flags; the only way to leave it out is to never reference it. Removing it from the IDF config would need a custom core build (pioarduino/IDF component), not worth it here.
- LovyanGFX 1.2.36 `Touch_FT5x06.inl` (read from the repo's `.pio/libdeps`): reads register 0x02, up to 5 points, 6 bytes each, reports X, Y and ID per point but ignores the event flag; reads twice and retries up to 5 times until two reads match; returns 0 while INT is high; sets INT polling mode (reg 0xA4 = 0). Good enough for a first test, too heavy for a 100 Hz loop.
- Board facts: `initial_setup/es3c28p_board.md` of the esp32 projects repo (touch I2C 0x38, SDA 16, SCL 15, INT 17, RST 18, BOOT = GPIO 0, RGB LED 42, backlight 45).

### Wi-Fi off: what it means in practice
- Rule: never include `WiFi.h`/`WiFi.*`, no `WiFiClient`, no ArduinoOTA, no web server, no NTP. Arduino `initArduino()` does not start Wi-Fi; the radio stays off and the Wi-Fi driver is not initialised. BT-only is then the default state, no call needed.
- `WiFi.mode(WIFI_OFF)` is harmful here: it costs +534 KB flash and +19 KB RAM (measured) just to turn off something already off.
- Saves: flash and RAM as above (the numbers are for referencing `WiFi.h`, i.e. what you avoid). Power: with the Wi-Fi driver never initialised there is no Wi-Fi power draw; I did not measure current, so the saving is not quantified. BLE stability: no Wi-Fi/BLE coexistence arbitration, so no radio time-slicing (Wi-Fi scans and traffic otherwise delay BLE connection events and add latency jitter); the BT controller still links `coex_*` code from the prebuilt libs, but it has nothing to arbitrate. A bonus: no Wi-Fi credentials, so no `secrets.h` needed (standards: no secrets in git stay trivially satisfied).
- Check: `nm firmware.elf | grep esp_wifi_init` should be empty; a one-off manual check, not a CI gate (user declined the CI guard).

## Risks and open questions
- Phase 2 (hi-res) risk: the Resolution Multiplier is honoured by Windows/Linux (documented/source) and unknown on macOS/iOS/Android over BLE; the firmware must track the written value (default 0 = detents). Do not ship phase 2 without testing each host, and expect a re-pair on every host.
- BLE connection interval on iOS/macOS (15 ms minimum typical) limits the update rate to about 66 Hz there; measure.
- FT6336 raw update rate and 2-finger quality on this board are unknown (test plan below). If the chip tops out near 60 Hz, there is little point in a faster tick.
- Two-finger separation below about 30 px: merge/ghost behaviour unverified; thresholds above are starting values.
- Windows caches the descriptor; Android/iOS can cache GATT; every descriptor change needs "forget device" on hosts (and on the board: `deleteAllBonds()`).
- iOS mouse needs AssistiveTouch enabled, and pointer behaviour is configured there, not by us.
- Power: no battery/deep-sleep design (keep simple); BLE with 7.5-11 ms interval and no sleep draws a lot. Consider a longer connection interval after 5 s idle (HijelHID does this) as a later improvement.
- The display is used only for the bond-clear countdown and a dim backlight; no touch trail (CPU cost, not requested).
- What would change the recommendation: NimBLE 2.5.2 failing on hardware with 3.3.12 (fall back to 2.3.9 or HijelHID), a host that rejects the feature-report collections (drop to the 69-byte descriptor), or poor FT6336 2-finger tracking (then 2-finger gestures need larger separation thresholds or a different touch handling).

## Minimal hardware test plan (needs the user's approval to flash; not done)
Throwaway firmware in a new project folder, never over mjpeg-viewer; the old firmware is overwritten (the viewer can be reflashed later from its repo).
1. **Touch rate and 2-finger tracking, no BLE**: read register 0x02..0x0D with `Wire` at 400 kHz, log over USB serial (hwcdc) one line per change: `t_us, n, id0, x0, y0, flag0, id1, x1, y1, flag1`. Run a 10 s freehand scroll with 1 finger, then 2 fingers parallel (about 15 mm apart), then pinching to touch and apart, then lifting one finger at a time. Check: effective sample rate (median and p95 of the interval between changed samples), IDs stay stable, count 2 to 1 transitions on merge, ghost points on lift, jitter on a resting finger (std dev in px), INT level vs touch (log INT too). Try register 0x88 values to see whether the rate rises.
2. **BLE rate and bonding**: advertise as the HID mouse, send a 100 Hz sine-wave motion script while no finger is needed, count received reports per second on a host (Linux `evtest` or `hid-recorder`, Windows mouse test page / pointer trail, `btmon` for the connection interval). Do it on one host per OS. Check reconnect after host sleep, board reset and Bluetooth off/on, and re-pairing after `deleteAllBonds()`.
3. **Gestures per OS** using the full state machine with serial logging of the state: tap, 2-finger tap, drag (450 ms), vertical and horizontal 2-finger scroll, in a text editor and a browser, on Windows, Linux, macOS, Android, iPad. Test the multiplier both ways (host writes 1, host does not write) and log the feature report writes.
4. **Wi-Fi check (one-off, manual)**: `nm firmware.elf | grep esp_wifi_init` should be empty. Not enforced in CI (user declined).

## Proposed standards text (for `standards/embedded.md`, reviewer decides)
- BLE HID devices on ESP32-S3: NimBLE-Arduino (pinned, e.g. `h2zero/NimBLE-Arduino@2.5.2`) with a project-owned HID report map; no Bluedroid and no unmaintained ESP32-BLE-* forks. Bonding on, Just Works only for non-sensitive input devices; provide a way to clear bonds.
- BLE-only firmware never includes `WiFi.h` and never calls `WiFi.mode(WIFI_OFF)`.

Status of this text: the note is adopted, but this section is **not** added to `embedded.md` for now (that needs a release and the user has not asked), as with `go-icmp-ping-distroless.md`.
