# ESP32-S3 (Arduino core 3.x): runtime BLE on/off, Wi-Fi on/off, non-blocking MJPEG camera
_Updated: 2026-11-13 · Status: adopted (esp32-deck design; on-air behaviour unproven) · Repos: esp32-projects, esp32-deck_

## Question
A combined firmware (ESP32-S3, 8 MB OPI PSRAM, espressif32@8.0.0 = Arduino 3.3.x / IDF 5.5.5, NimBLE-Arduino 2.5.2, LovyanGFX 1.2.36) wants BLE HID only on one UI tab, Wi-Fi only for a camera tab and a daily SNTP sync, I2S alarm audio, and a camera that never blocks the main loop.

## Recommendation
1. BLE OFF = full stack down: `disconnect peers; delete HID wrapper; NimBLEDevice::deinit(true)`. ON = rebuild everything: `init`, `setSecurityAuth(true,false,true)`, `createServer`, new `NimBLEHIDDevice`, advertising data, `server->start()`, accept-list policy. Reason (source): `init()` resets `ble_hs_cfg.sm_*` (security must be set again every time); with `deinit(false)` the `NimBLEServer::m_gattsStarted` flag stays true, so `server->start()` after re-init returns early and the HID/battery/DIS services are never registered in the fresh host. `deinit(true)` deletes server (and its services), advertising and scan objects, so a rebuild is clean. Bonds live in NVS (`ble_store_config`, NVS namespace survives deinit) and are re-read at `init`. "Stop advertising + keep stack up" works too, and is the fallback if cycling proves flaky, but keeps the controller and host heap resident and does not satisfy "radio off".
2. Wi-Fi: `WiFi.persistent(false)` once at boot; ON `WiFi.mode(WIFI_STA); WiFi.begin(...)`; OFF `WiFi.disconnect(true,false); WiFi.mode(WIFI_OFF)`. Core source: `mode(WIFI_OFF)` runs `esp_wifi_stop()` + `esp_wifi_deinit()` (wifiLowLevelDeinit), so buffers are freed and repeating is the normal supported path. Prefer never having both radios up: sequence tab change as "stop A completely, then start B".
3. Reconnect "5 tries": one try = one timed filtered advertising window `adv->start(8000)` at the fast interval (20-30 ms), 8 s (about 4 host scan cycles at 2 s; tune on air; 5 x 8 s = 40 s total), counted in `setAdvertisingCompleteCallback` (fires when the timed advert ends, not when a connection happens; check `getConnectedCount()` first). After the 5th, set `openMode`: `adv->stop(); setScanFilter(false,false); start(0)`; bond and accept list untouched. A successful new pairing replaces the single bond (NimBLE repeat-pairing handler) and the next policy re-apply uses the new `getBondedAddress(0)`. Keep `advertiseOnDisconnect(false)` and restart manually via the same `startWindow()` from `onDisconnect` (reset tries to 0), otherwise the library restarts unfiltered advertising behind the policy. Accept-list is RAM only: call `whiteListAdd(getBondedAddress(0))` after every `init`. Callback runs on the NimBLE host task: set flags / restart advertising only. Still unproven on air (RPA resolution, see the adopted accept-list note).
4. Camera: FreeRTOS worker pinned to core 0, priority 1 (below Wi-Fi/lwIP/BT, so the loop on core 1 with touch/I2S feed is unaffected; blocks on socket reads so IDLE0 watchdog is safe), owns the WiFiClient and does connect (1.5 s), head read, body read, JPEG decode into a PSRAM sprite. Only the loop touches `lcd` (SPI). Handoff = lock-free triple buffer of three 320x240x16 PSRAM sprites (450 KB): worker draws into `back`, publishes via `mid.exchange(back|fresh)`; loop, when `mid` is fresh, `mid.exchange(front)` then `buf[front]->pushSprite(&lcd,0,0)`. Sprite `drawJpg` is memory-only (LGFX_Sprite has no bus; decoder state is local: 3900 B malloc pool), so a decode in the worker does not contend for SPI. Stop: loop sets `stop=true` and carries on; worker checks it between reads (short read timeouts, 100-200 ms), closes the client, clears `running`, `vTaskDelete(nullptr)`. Loop polls `cam::idle()` (non-blocking) before `WiFi.mode(WIFI_OFF)` or restarting. Alarm: call `requestStop()` then ring; Wi-Fi off follows when idle (worst case about the 1.5 s connect timeout; rule "no Wi-Fi while ringing" is met within that window, so say so in the design).
   Over the non-blocking state machine: JPEG decode (tens of ms per frame) and DNS/connect cannot be sliced, so the loop would still stall; the task is simpler to reason about.

## Alternatives considered
- BLE `deinit(false)` + reuse objects: broken services after re-init (see 1).
- BLE stack always up, advertising stopped: simplest and no re-init risk; costs the resident memory and radio coexistence with Wi-Fi permanently.
- Camera as single-loop non-blocking state machine: needs `connect` via raw lwIP non-blocking sockets (WiFiClient::connect blocks), and decode still blocks ~tens of ms; rejected.
- Decode in the loop, only network in the worker: fewer buffers but loop stalls per frame.

## Evidence
- Source read: NimBLE-Arduino 2.5.2 `NimBLEDevice.cpp` (`init` lines ~894-1020, `deinit` ~1029), `NimBLEServer.cpp` (`start`, `~NimBLEServer`), `NimBLEAdvertising.h` (`start(duration,dirAddr)`, `setAdvertisingCompleteCallback`, `setScanFilter`), `nimble_port.c` (`nimble_port_deinit` does `esp_bt_controller_disable`+`deinit`, so the controller is released too), `NimBLEHIDDevice.cpp`.
- Arduino core 3.3.x: `libraries/WiFi/src/WiFiGeneric.cpp` (`mode`, `espWiFiStop`, `wifiLowLevelInit/Deinit`), `cores/esp32/esp32-hal-misc.c` (BT memory is released at boot unless BLE is linked in; NimBLE's `btStarted()` reference prevents that; a build without NimBLE linked cannot enable BLE later).
- sdkconfig (qio_opi, IDF v5.5.5): `CONFIG_ESP_COEX_SW_COEXIST_ENABLE=1` (software coexistence is on), NimBLE and BT controller pinned to core 0, `BT_NIMBLE_MEM_ALLOC_MODE_INTERNAL` (host heap in internal RAM, not PSRAM), `ARDUINO_RUNNING_CORE=1`, `ESP_TASK_WDT_CHECK_IDLE_TASK_CPU0=1`, WiFi static RX buffers 8.
- LovyanGFX 1.2.36 `LGFXBase::draw_jpg`: local decoder, malloc pool, no global state; `LGFX_Sprite::setPsram(bool)`.
- Spike (scratchpad `.../scratchpad/deck-radio-spike`, compile-only): BLE on()/off() with the calls above, Wi-Fi on/off, triple-buffer camera task with 3 PSRAM sprites. `pio run` espressif32@8.0.0: SUCCESS, RAM 17.0 %, flash 21.9 % (1437511 B). All API signatures compile.

## Risks and open questions (nothing flashed)
- Unmeasured: heap leak per BLE init/deinit cycle, RAM cost with both stacks up, whether `deinit(true)` + `init` repeats cleanly on this core. Add a boot-time/test-tab diagnostic: log `heap_caps_get_free_size(MALLOC_CAP_INTERNAL)` before and after 20 on/off cycles; acceptable if drift is under a few hundred bytes. Typical expectation (not measured): BLE stack tens of KB internal heap, Wi-Fi tens of KB; avoid both up except for a short handover.
- Possible upstream leaks in NimBLE-Arduino across deinit (check its issue tracker before relying; fallback = stop advertising + keep stack up).
- `NimBLEDevice::init` busy-waits for sync with no timeout; call it from the loop only when nothing time-critical (alarm ringing) is active, or accept a short stall.
- Accept list: see "Correction: accept list after re-init" below (re-adding after init is NOT enough).
- I2S: independent DMA, no known conflict with Wi-Fi or BLE on/off; just never let the camera worker run on core 1 at priority >= loop, and stop the camera before ringing. Wi-Fi power-save modem sleep vs coexist is not tested.
- Camera `connect` is not interruptible by `stop`; worst-case stop latency about 1.5 s.
- Triple-buffer indexing is sketched, not exercised; unit-test on host (native env) before use.

## Adoption scope (reviewer decision, 2026-11-13)
Adopted: the recommendations 1-4 above.
NOT adopted:
- The 20-cycle heap test mode: only a heap/PSRAM printf after each radio switch.
- "Restart waiting for the camera" (restart gated on `cam::idle()`).
- A "BLE always on" fallback in code: README risk note only.

## Correction: accept list after re-init (reviewer, verified in source 2026-11-13)
NimBLE-Arduino 2.5.2 keeps a static copy `NimBLEDevice::m_whiteList` (NimBLEDevice.cpp:101) that `deinit()` does not clear, while the controller list is lost with the controller. `whiteListAdd()` (NimBLEDevice.cpp:728) only calls `ble_gap_wl_set` when `onWhiteList(address)` is false, so after a deinit/init cycle a plain `whiteListAdd(bonded)` is a no-op and the controller list stays empty (a filtered advert would then match no one). Rule: before every advertising start with the accept-list policy (and after every `init`), rebuild both copies:
`while (NimBLEDevice::getWhiteListCount()) NimBLEDevice::whiteListRemove(NimBLEDevice::getWhiteListAddress(0));` then `NimBLEDevice::whiteListAdd(NimBLEDevice::getBondedAddress(0));` (advertising stopped). Removing the last entry calls `ble_gap_wl_set` with zero entries; check its return on the board. The same applies to the adopted accept-list note's "rebuild after every advertising restart" rule. The spike's `applyPolicy` lacked the clear loop and is superseded by this.
