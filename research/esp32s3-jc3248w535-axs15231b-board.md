# ESP32-S3 3.5" AXS15231B QSPI touch board (Guition JC3248W535 class)
_Updated: 2026-11-24 · Status: adopted · Repos: esp32-projects (esp32-deck-3.5)_

## Question
Which display/touch/audio/USB approach works on an ESP32-S3-N16R8 board with a 3.5" 320x480 touch LCD, for a PlatformIO Arduino project (core 3.3.12) whose UI code draws through LovyanGFX?

## Recommendation (interim; items marked [R] are recalled/web only, [C] confirmed on the board)
- Identification [C]: factory firmware strings name `esp_lcd_new_panel_axs15231b`, `esp_lcd_touch_new_i2c_axs15231b`, `spi_bus_initialize(EXAMPLE_LCD_QSPI_HOST...)`: display and touch are both AXS15231B, display over QSPI. Board = Guition JC3248W535 class.
- Display [C]: Arduino_GFX 1.6.9 (BSD 2-clause) `Arduino_ESP32QSPI(cs45, sck47, d0 21, d1 48, d2 40, d3 39)` + `Arduino_AXS15231B(bus, GFX_NOT_DEFINED, 0, false, 320, 480)` + `Arduino_Canvas(320,480,panel)` full frame in PSRAM, backlight GPIO1 high. Builds on espressif32@8.0.0 / core 3.3.12. Hardware rotation does not work with the canvas; use canvas->setRotation(2) (software) for upright portrait [C, user-confirmed].
- LovyanGFX 1.2.36 has no Panel_AXS15231B [C: reviewer grep]; upstream thread suggests extending Panel_AMOLED (QSPI support is in Bus_SPI quad mode) [R]. Cheapest route that keeps lib/ui on LovyanGFX: draw UI into an LGFX_Sprite (320x480 RGB565, PSRAM) and flush its buffer with Arduino_GFX `draw16bitRGBBitmap(0,0,buf,320,480)`; in the preview env the sprite goes to the FB as today.
- Full-frame flush [C]: ~49-50 ms for 320x480 (about 20 fps).
- Touch [C]: I2C 0x3B on SDA4/SCL8, INT GPIO3 (idles high), 400 kHz. Write `B5 AB A5 5A 00 00 00 08`, read 8+ bytes: b0=gesture(0), b1=point count, b2/b3 = (event<<6|x_hi4), x_lo; b4/b5 = (id<<4|y_hi4), y_lo. Ignore frames with b0!=0 or b1==0 or b1>5 (bus glitch frames of all 0x45 seen).
- Display pins not recalled but verified only by the display lighting up and the user seeing the image.

## Alternatives considered
LovyanGFX custom Panel subclass (no upstream support, QSPI + AXS init sequence + full-frame quirks; high cost); Arduino_GFX everywhere (rewrites lib/ui drawing); ESP-IDF esp_lcd_axs15231b component (Espressif, maintained, but needs IDF component under Arduino).

## Evidence
- Factory backup strings (esp-idf demo "DEMO_ALLINONE" HW_1029), I2C scan: only 0x3B on 4/8.
- Arduino_GFX AXS15231B driver source (1.6.9): rotation switch writes MADCTL, default speed 32 MHz.
- Sources: https://github.com/moononournation/Arduino_GFX , https://github.com/me-processware/JC3248W535-Driver , https://www.atomic14.com/esp32/boards/guition-jc3248w535/ (quirks: full-refresh only, some batches ignore 0x2A/0x2B), https://github.com/lovyan03/LovyanGFX/discussions/663 , ESPHome axs15231 touchscreen source https://api-docs.esphome.io/axs15231__touchscreen_8cpp_source
- Core 3.3.12 `ESPUSB` has runtime `VID()/PID()/productName()/manufacturerName()` (cores/esp32/USB.h), but they only take effect before USB starts: with `ARDUINO_USB_CDC_ON_BOOT=1` the core calls `USB.begin()` before `setup()`, so they are ignored (see the USB result below).

## Risks and open questions
See the pending probe results (partial windows, 2-finger frames, speaker pins, BOOT) appended below when finished.

## Board test results (2026-11-24, all [C] = confirmed on the board unless noted)
- Touch->display rotation 2 (canvas->setRotation(2)): x' = 319 - x, y' = 479 - y. Raw range x 0..319, y 0..479 (native portrait). User confirmed the dot followed the finger at all corners.
- Touch points: the controller reports at most 2 points (n=3/4 never appeared with 3 and 4 fingers down). Frame: `B5 AB A5 5A 00 00 00 08` write, read: b0 gesture(0), b1 count, then 6 bytes per point from b2: `(ev<<6|x_hi4) x_lo (id<<4|y_hi4) y_lo seq seq`. Ignore b0!=0 or b1>5 (glitch frames of 0x45). During 2-finger drags the count drops to 1 for up to ~1.5 s and ids swap; a still 2-finger hold looked stable to the user. Debounce any "hold" logic (tolerate ~1.5 s dropouts).
- Touch INT GPIO3 idles high (never seen pulsing; polling at 5 ms works). I2C 400 kHz.
- Speaker: I2S BCLK 42, LRCK 2, DOUT 41 CONFIRMED (user heard a 4% amplitude 880 Hz tone; I2S amp with no I2C control, no ES8311). The user accepted these levels as OK for an alarm: bell pattern at 60% peak (2048 Hz + octave at half amplitude, 67 ms beeps every 125 ms, 4 ms fades, 32 kHz) and an escalation beep at 90% peak (880 Hz, 300 ms on/700 ms off). No reset, brownout or serial glitch seen in the log during either (USB powered); clipping not measurable from the log, user judged the sound OK.
- Battery pin: GPIO5 read about 2460 mV with no battery (not meaningful). No RTC (0x51), no other I2C device found besides 0x3B.
- No BOOT button/RESET reachable by the user (user statement); GPIO0 not tested at runtime.
- USB (corrected after the first esp32-deck-3.5 dev flash): with a TinyUSB build and CDC on boot (`ARDUINO_USB_MODE=0`, `ARDUINO_USB_CDC_ON_BOOT=1`), core 3.3.12 starts USB before `setup()`, so the runtime `USB.VID/PID/productName/manufacturerName` setters are ignored and the generic S3 variant enumerates as 303a:1001 with the devkit product string. Set the identity in a project-local variant instead (`board_build.variants_dir` + `board_build.variant`, a copy of the generic esp32s3 `pins_arduino.h` with `USB_VID`, `USB_PID`, `USB_MANUFACTURER`, `USB_PRODUCT`); `-DUSB_VID/-DUSB_PID` flags are overridden by the variant header. The variant fix is built but not yet verified on the board.
- usbipd gotcha: the first flash that switches the board from the built-in USB-JTAG/serial to a TinyUSB device loses the usbipd bind (state "Not shared"): one admin `usbipd bind --busid <id>` is needed again. After that, bind survived: 1200 bps reflash, force-download mode and the return to the app all re-attached by the running `--auto-attach` with no further admin step (COM number changes between app and ROM mode).
- Update mode (CDC build, [C]): (a) `pio run -t upload` with `board_upload.use_1200bps_touch = yes` and `wait_for_upload_port = yes` reflashed the running TinyUSB CDC app from WSL. (b) firmware calling `usb_persist_restart(RESTART_BOOTLOADER)` (esp32-hal-tinyusb.h; sets RTC_CNTL_FORCE_DOWNLOAD_BOOT and restarts) re-enumerated as the ROM "USB JTAG/serial" device 303a:1001 (auto-attached), `esptool --port /dev/ttyACM0 write-flash 0x0 bootloader.bin 0x8000 partitions.bin 0x10000 firmware.bin` succeeded, and esptool's own hard reset at the end booted the app again (the force-download bit does not survive it). Replug-after-force-download check: see the last line of this section.
- Display timings: full-frame flush ~49-50 ms; partial window draws (200x100 6.5 ms, 101x53 1.9 ms) were timed, but correctness of partial windows was not reported by the user (treat as unproven; use full-frame flushes).
- Replug after force-download [C]: board put in ROM download mode (esptool --after no-reset, no reset), then USB unplugged/replugged by the user: the app booted (screen on), enumerated as the TinyUSB CDC device (a Windows COM port, 303a:1001) and answered `V` with `VER cdc-v3`. So force-download via `usb_persist_restart(RESTART_BOOTLOADER)` + esptool flash + (hard reset or replug) is a proven, recoverable update path with no BOOT/RESET button. Not tested: a HID-only build (do the dev CDC+HID build first).
- Status: adopted by the reviewer on 2026-11-24 for esp32-projects (esp32-deck-3.5: LovyanGFX sprite + Arduino_GFX full-frame flush, 2-point touch with 1.5 s dropout grace, I2S levels above, update mode via `usb_persist_restart(RESTART_BOOTLOADER)`, USB identity in a project variant). No standards text proposed. Probe sketches were throwaway.
