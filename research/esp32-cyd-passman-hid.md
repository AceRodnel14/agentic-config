# ESP32 CYD (classic ESP32, 4 MB, no PSRAM): two-mode BLE-HID keyboard + WiFi upload portal, compile spike
_Updated: 2026-11-14 · Status: adopted (with reviewer corrections; verified on a CYD2USB board 2026-11-14, see On-board results) · Repos: esp32-projects (passman-phystool-hid)_

## Question
Single firmware on an ESP32-2432S028R "CYD" (ESP32-D0WD-V3 rev 3.1, 4 MB flash, no PSRAM, ILI9341-or-ST7789 320x240 on HSPI, XPT2046 touch on its own SPI). Two modes switched by `esp_restart()` + an NVS flag: Upload (WiFi SoftAP WPA2 max 1 client + DNSServer captive portal + WebServer, BLE off) and Use (NimBLE HID keyboard + LovyanGFX hand-drawn UI, WiFi never started). Data in LittleFS, ArduinoJson v7 chunked parse. Passkey-display pairing, one bond.

## Reviewer corrections (adopted, supersede conflicting text below)
1. The spike's accept-list lines (main.cpp 69/71) are superseded: no connect filter on classic ESP32. Single bond is enforced by `MYNEWT_VAL_BLE_STORE_MAX_BONDS=1`, `CONFIG_BT_NIMBLE_MAX_CONNECTIONS=1`, an NVS `bt/locked` flag, a store status callback returning `BLE_HS_ESTORE_CAP` on overflow (no round-robin eviction), and an identity check in `onAuthenticationComplete`.
2. Touch calibration is hardcoded in `config.h`, not NVS (a reflash wipes NVS); ignore the "store in NVS" hints below.
3. Host-name read is dropped; central and observer roles are disabled (`-DCONFIG_BT_NIMBLE_ROLE_CENTRAL_DISABLED -DCONFIG_BT_NIMBLE_ROLE_OBSERVER_DISABLED`, ~45 KB flash saved). `getClient` is not used.
4. The proposed embedded.md text at the end waits for the on-air reconnect result.

## Recommendation
1. **Pins**: `espressif32@8.0.0` (Arduino 3.3.x, IDF 5.5.5), `LovyanGFX@1.2.36`, `NimBLE-Arduino@2.5.2`, **`ArduinoJson@7.4.3`** (newest 7.x in the PlatformIO registry, released 2026-03-02; 7.3.2 / 7.2.2 are later backports of older lines).
2. **Partitions** (no OTA). The binary with both modes is 1.72-1.76 MB, so the default 1.25 MB slot and a 1.5 MB slot do not fit (first build: 1,746,583 B > 1,572,864 B):
```
# Name,   Type, SubType, Offset,  Size
nvs,      data, nvs,     0x9000,  0x5000     # 20 KB: one bond + prefs
phy_init, data, phy,     0xe000,  0x1000
factory,  app,  factory, 0x10000, 0x1E0000   # 1,966,080 B; build uses 1,763,311 (89.7 %)
littlefs, data, spiffs,  0x1F0000,0x210000   # 2.06 MB data (subtype stays "spiffs" for Arduino LittleFS)
```
   `board_build.partitions = partitions.csv`, `board_build.filesystem = littlefs`. Ends exactly at 0x400000. No otadata (no OTA).
3. **Do not use the connect accept list on this chip** (see Q2): classic ESP32 has host-based privacy, the controller cannot resolve RPAs, so Windows/macOS/iOS/Android hosts would not match an identity address on the list and would be locked out. The adopted S3 accept-list design does not carry over. Use the MITM passkey (DisplayOnly) as the hijack guard: a new pairing needs the 6-digit passkey shown only on the board's screen. Keep the fast-then-slow advertising intervals (chip independent).
4. **Non-ASCII labels**: coordinator decision, ASCII only, non-ASCII shown as `?`, documented as a flash-size limitation. Not researched.
5. Flags: `-DMYNEWT_VAL_BLE_STORE_MAX_BONDS=1` (honoured), optional `-DCONFIG_BT_NIMBLE_MAX_CONNECTIONS=1`. Disabling central+observer (`-DCONFIG_BT_NIMBLE_ROLE_CENTRAL_DISABLED -DCONFIG_BT_NIMBLE_ROLE_OBSERVER_DISABLED`) saves ~45 KB flash but removes `NimBLEServer::getClient` (host-name read); not needed, flash suffices.

## Alternatives considered
- Smaller NimBLE (central off): -45 KB flash; only if the host-name display is dropped.
- Accept-list filtering: rejected on classic ESP32. A host-side check (drop any peer whose resolved identity is not the bond) depends on host RPA resolution after connect, unproven; passkey gating is simpler.
- LVGL / full-screen sprite: excluded by the user (320x240x16 = 150 KB without PSRAM).

## Evidence
### Build spike (compile only; nothing flashed)
Scratchpad throwaway `spike-cyd/` (platformio.ini, partitions.csv, src/main.cpp ~110 lines): both modes in one binary (SoftAP + DNSServer + WebServer upload handler writing LittleFS, chunked ArduinoJson read, NimBLE HID with DisplayOnly pairing, LGFX ILI9341 + XPT2046 on two SPI hosts, `lcd.qrcode`). `pio run`, espressif32@8.0.0, board esp32dev:
- default flags, slot 0x180000: Flash 1,746,583 B = 111 % (link size check failed); RAM 61,128 B (18.7 % of 327,680).
- slot 0x1E0000, central+observer off, max conn 1: Flash 1,718,891 B (87.4 %), RAM 60,648 B.
- final (central on, `getClient(ci)->getValue(0x1800,0x2A00)`, `esp_bt_controller_mem_release` call): Flash 1,763,311 B (89.7 % of 1,966,080), RAM 60,664 B static (.data+.bss).
- Flash split (linker map, kept sections, approx.): NimBLE host ~330 KB + btdm controller 141 KB; WiFi stack (net80211 179K, pp 73K, wpa_supplicant 65K, lwip 139K, mbedtls 80K) ~600 KB; Arduino core 82 KB; WebServer 52 KB; LovyanGFX ~100 KB incl. `qrcode()` (~2.4 KB); LittleFS 29 KB; app 92 KB; ArduinoJson small.
- Compile-time facts (`#pragma message`, `static_assert`): `MYNEWT_VAL_BLE_HOST_BASED_PRIVACY=1`; `MYNEWT_VAL_BLE_LL_CFG_FEAT_LL_PRIVACY=1` (macro only); `MYNEWT_VAL_BLE_STORE_MAX_BONDS==1` passes while `CONFIG_BT_NIMBLE_MAX_BONDS` stays 3.
- **Free heap per mode: not measured** (no board). Basis: 327,680 B DRAM minus ~61 KB static = ~266 KB before allocator/IRAM split; rule of thumb (not measured here) NimBLE peripheral + controller ~50-70 KB and WiFi AP ~50-70 KB of internal heap, giving an estimate of ~170-200 KB free in Use mode and ~180-200 KB in Upload mode; far above need (no sprite, one streamed upload in small chunks, one JSON folder object at a time). Print `ESP.getFreeHeap()` and `ESP.getMaxAllocHeap()` after each mode init on first flash to replace the estimate. Arduino core already releases BT-classic memory at boot when classic is unused; BLE controller memory stays reserved because NimBLE is linked, so in Upload mode call `esp_bt_controller_mem_release(ESP_BT_MODE_BLE)` before starting WiFi (compiles; runtime effect unverified; safe by design since the mode switch is a reboot).

### Q2 NimBLE on classic ESP32 (source reading + compile)
- The classic prebuilt `sdkconfig.h` (`framework-arduinoespressif32-esp32-libs/qio_qspi/include`) has no NimBLE macros (Bluedroid + BT classic only); NimBLE-Arduino's `nimconfig.h` supplies defaults.
- `-DMYNEWT_VAL_BLE_STORE_MAX_BONDS=1` is **honoured** (`esp_nimble_cfg.h` defines it only `#ifndef`; static_assert passes; ELF `ble_store_config_our_secs` / `peer_secs` are 0x58 = 88 B each, one entry). `-DCONFIG_BT_NIMBLE_MAX_BONDS` stays ignored as on S3 (the existing deck note); use the MYNEWT macro.
- Privacy: `esp_nimble_cfg.h:897` sets `BLE_HOST_BASED_PRIVACY = ROLE_CENTRAL || ROLE_PERIPHERAL` for `CONFIG_IDF_TARGET_ESP32`, and `NimBLEDevice::setOwnAddrType` comments "esp32 controller does not support RPA". `LL_PRIVACY` is 1 only so `init` still requests the peer ID key (IRK). The controller accept list compares the initiator address with stored identity addresses and cannot resolve a host RPA, so a bonded RPA host cannot connect through `setScanFilter(false,true)`. (`ble_gap_wl_set` also returns ENOTSUP if own-RPA host privacy is switched on.) Without the filter a bonded RPA host reconnects the normal way (host resolves identity via stored IRK after connecting): standard for ESP32 keyboards, still to be confirmed on air.
- Passkey display (compiled): `NimBLEDevice::setSecurityAuth(true,true,true)`, `setSecurityIOCap(BLE_HS_IO_DISPLAY_ONLY)`, `NimBLEServerCallbacks::onPassKeyDisplay()` returns the key. It is consulted only while the static passkey is the default 123456 (`NimBLEServer.cpp:666-675`), so do not call `setSecurityPasskey`. It runs on the NimBLE host task: store the number, draw it from the UI loop. `onAuthenticationComplete(NimBLEConnInfo&)` to drop a link that did not encrypt. `onConfirmPassKey` is numeric comparison only.
- Host name: `NimBLEServer::getClient(const NimBLEConnInfo&)` exists only with `CONFIG_BT_NIMBLE_ROLE_CENTRAL` (header guard). `NimBLEClient::getValue(NimBLEUUID((uint16_t)0x1800), NimBLEUUID((uint16_t)0x2A00))` compiles. Call connect/read from the main loop after `onConnect` (a blocking GATT call inside a host-task callback would deadlock). Unproven on air: Windows/Android should expose the GAP name, iOS often hides it; fall back to the identity address `ci.getIdAddress()` or a generic label.

### Q3 ArduinoJson v7 chunked parse (host spike, ArduinoJson 7.4.3, g++ -std=c++17)
Minimal Arduino-`Stream` stand-in with Arduino `findUntil` semantics (consumes through the match; stops at the terminator), `ARDUINOJSON_ENABLE_ARDUINO_STREAM=1`:
```
f.find("\"folders\":[");
do { JsonDocument d; deserializeJson(d, f, DeserializationOption::Filter(filter)); ... }
while (f.findUntil(",", "]"));
```
Result: `folder Work items=2 first=a`, `folder Home é] items=1 first=c`, `folder Last items=0`, `folders parsed=3` (a `]` inside a string and a `\u` escape are fine). The Stream reader of ArduinoJson reads one byte at a time with `readBytes(&c,1)` and never over-reads past the object, which makes the loop valid. The real `fs::File` is an Arduino `Stream`, so the code applies, but it was **not run on a real LittleFS File**. Caveats: at EOF Stream timed reads wait `setTimeout` (default 1000 ms), so call `f.setTimeout(20)`; `StaticJsonDocument` is gone in v7, use `JsonDocument` (heap); per-folder memory is bounded by the filter and one folder; the ArduinoJson filter doc page https://arduinojson.org/v7/example/filter/ covers `Filter` only, the chunked loop is the project's own composition.

### Q4 Captive portal
- iOS Captive Network Assistant: Apple DTS (accepted answer): camera from CNA is blocked because iOS restricts camera use from non-frontmost processes; `<input type=file capture>` opens only the photo library; the same page works in full Safari. https://developer.apple.com/forums/thread/835720 . A plain `<input type=file>` in CNA is **not documented**: test on a real iPhone.
- Android: no primary source found on file inputs in the captive-portal login browser. Unverified.
- Decision: show on the board screen the URL (`http://<AP IP>/`) and a WiFi QR (`WIFI:T:WPA;S:<ssid>;P:<pass>;;` via `lcd.qrcode`), and a line on the page "if the file picker does not open, open this address in Safari/Chrome". Use one `multipart/form-data` POST (or `fetch` with a raw `File` body); no drag/drop or capture.
- Redirect: ESP-IDF's captive portal example (wildcard DNS to the AP IP, HTTP redirected to the portal root, HTTPS not redirected, DHCP option 114 / RFC 8910 advertising the portal URI) https://github.com/espressif/esp-idf/blob/master/examples/protocols/http_server/captive_portal/README.md . Implement `DNSServer.start(53,"*",apIP)` and `onNotFound` -> 302 to `http://<apIP>/` for any Host; this covers the probes without a list: iOS/macOS `captive.apple.com/hotspot-detect.html`, Android `connectivitycheck.gstatic.com/generate_204` (also `www.google.com/gen_204`, `connectivitycheck.android.com`), Windows `www.msftconnecttest.com/connecttest.txt`, Firefox `detectportal.firefox.com/canonical.html` (probe URLs from general knowledge, not fetched from a primary page here). Do not return the expected "success" body for probes unless the OS should treat the network as normal.

### Q5 LovyanGFX 1.2.36 on the CYD
- Compiled config: `Panel_ILI9341`, `Bus_SPI` `spi_host=HSPI_HOST` SCLK14 MOSI13 MISO12 DC2, panel `pin_cs=15`, `pin_rst=-1`, 240x320 native, `Light_PWM pin_bl=21`, `Touch_XPT2046` with `spi_host=VSPI_HOST`, SCLK25 MOSI32 MISO39 CS33 INT36, `bus_shared=false` for both, touch `freq=1000000`, x/y_min 300, x/y_max 3900 as a starting point (calibrate on first flash, store in NVS), `setRotation(1)` for 320x240. `lcd.getTouch(&x,&y)`.
- `lcd.qrcode(const char*, x, y, width, version, margin)` **is available** (`LGFXBase.hpp:926`, links, ~2.4 KB).
- Variants: `Panel_ILI9341_2` (different init: power/VCOM/frame-rate/gamma) is in `Panel_ILI9341.hpp` (confirmed by reading it); `Panel_ST7789` and `Panel_ST7789P3` exist. Reports: the two-USB CYD revision needs colour inversion and may carry an ST7789 (sources disagree) https://www.github.com/moononournation/Arduino_GFX/discussions/414 ; backlight is GPIO21, shared with header P3; display, touch and SD each use a different SPI bus https://github.com/witnessmenow/ESP32-Cheap-Yellow-Display/blob/main/TROUBLESHOOTING.md . First-flash identification: (1) show red/green/blue bars: negative colours -> `invert=true`; only red/blue swapped -> `rgb_order=true`; (2) right colours but washed out -> `Panel_ILI9341_2`; (3) no image or offset -> `Panel_ST7789` (+ invert); (4) optionally log `lcd.readCommand(0x04,0,4)` (ID values differ per chip; unverified on this board, keep `freq_read` at 16 MHz or lower).
- GPIO12 (MISO) and GPIO2 (DC) are strapping pins: fine as wired on the CYD, but nothing may pull them hard at boot.

## On-board results (2026-11-14)
- Board was the CYD2USB (micro-USB + USB-C) with an **ST7789**, not an ILI9341. The ILI9341 config showed a mirrored, transposed/clipped picture. Working: `Panel_ST7789`, `invert=false`, panel `offset_rotation` 0, `setRotation(1)` gives 320x240.
- Touch XPT2046: raw x runs top-to-bottom, raw y left-to-right; x 450-3650, y 350-3720; touch `offset_rotation` 4.
- Free heap (measured): Upload mode ~169.9 KB free / 110.6 KB max alloc; Use mode ~164.5 KB free / 110.6 KB max alloc (estimate above was 170-200 KB; slightly lower for Use mode).
- No accept list on classic ESP32 is confirmed fine on air: a bonded Windows PC (RPA) reconnects after BT off/on and after a board reboot; a second device is refused while bonded (bt/locked policy); Reset bonding locks the old PC out.
- Captive portal: Android did not auto-open the portal (URL/QR fallback works; probe requests were not logged, cause unknown); iPhone untested.
- Build note: after build-flag changes pio sometimes fails in the `ar` step for NimBLE (missing .o); `pio run -t clean` fixes it.

## Risks and open questions
(Written before the board test; the On-board results above settle panel, touch, heap, pairing and bonded reconnect on Windows.)
- Not run on hardware: heap numbers, panel type, touch calibration, passkey pairing and bonded reconnect on Windows/macOS/iOS/Android, `getClient` name read, `File` EOF timeout.
- Binary uses ~90 % of the app slot; a toolchain or NimBLE bump may push it up. CI `pio run` already fails on overflow. Levers: disable central (-45 KB), shrink littlefs slot.
- Fixed SoftAP password must not be in git; generate per boot or per flash and show on screen/QR.
- iOS CNA / Android login browser file-picker behaviour: test; fallback is the on-screen URL/QR to a normal browser.
- Build-ID wipe on reflash not exercised.

## Proposed standards text (adopted into `standards/embedded.md` 2026-11-14 with corrections: 2 MB app slot, app-level bond lock, verified on Windows only)
"Classic ESP32 (unlike S3/C3) has no controller-level RPA resolution: do not restrict bonded BLE hosts with the accept list; use MITM passkey pairing and `MYNEWT_VAL_BLE_STORE_MAX_BONDS` (the CONFIG macro is ignored). Firmware linking both WiFi and NimBLE needs about a 1.8-1.9 MB app slot: use a custom no-OTA `partitions.csv`."
