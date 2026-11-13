# XiaoZhi firmware on a 2.8" ESP32-S3 ILI9341 + ES8311 board (lcdwiki ES3C28P class), 180 degree rotation
_Updated: 2026-11-11 · Status: adopted · Repos: esp32 projects (throwaway test)_

## Question
Is there a XiaoZhi (github.com/78/xiaozhi-esp32) board definition for the lcdwiki ES3C28P 2.8" board, and what is the minimal change to rotate the display 180 degrees? Is the toolchain present?

## Recommendation
Use the upstream board `freenove-esp32s3-display-2.8-lcd` (Kconfig `BOARD_TYPE_Freenove_ESP32S3_DISPLAY_2_8_LCD`). Its README says it is likely the same hardware design as lcdwiki ES3C28P. Pins match the lcdwiki pin table and schematic (see Evidence). Rotate by setting DISPLAY_MIRROR_X and DISPLAY_MIRROR_Y to true in that board's config.h (SWAP_XY stays true). That board's touch code only detects taps (no coordinates), so touch needs no change. `lcdwiki-es3c35p` is the 3.5" ST77922 board, not this one.
Build needs ESP-IDF >= 6.0.1 (release/v6.1 branch recommended; 5.x unsupported as of upstream commit 0769926, 2026-11-11).

## Alternatives considered
- lcdwiki-es3c35p: wrong panel (ST77922 QSPI), pins differ. No.
- New custom board dir: unnecessary, existing one matches.
- Other 2.8" boards (quandong esp32-s3-spi-2.8, spotpear): different pins, not checked in detail.

## Evidence
- Upstream: main/boards/freenove-esp32s3-display-2.8-lcd/{config.h,*.cc,ReadMe.md}; README.md "Development Environment" for IDF version.
- lcdwiki page https://www.lcdwiki.com/2.8inch_ESP32-S3_Display : MOSI11 SCK12 CS10 DC46 MISO13, BL45 (high on), I2C SDA16 SCL15, CTP INT17 RST18, I2S MCLK4 BCLK5 WS7 DIN6 DOUT8, PA/audio enable IO1 (low=on), BOOT IO0, RGB LED IO42. No XiaoZhi download on that page.
- Schematic https://www.lcdwiki.com/res/ES3C28P/2.8inch_ESP32-S3_Display_Schematic.pdf (text via ghostscript txtwrite): ES8311 I2C addr 0x18, LCD_RS=IO46, BAT_ADC=GPIO9 (matches ADC_CHANNEL_8 in board code), CTP_INT/RST=GPIO17/18, AUDIO_EN on IO1.
- Board config.h matches all of the above; panel is ILI9341 via esp_lcd_ili9341, 320x240 landscape (SWAP_XY true), invert color true, BGR.
- Touch: board code reads FT6336 at 0x38 reg 0x02, uses only touched/not-touched (single tap toggles chat, double tap listens, long press 3 s = wifi config). Coordinates unused.
- Rotation diff: DISPLAY_MIRROR_X/Y false -> true (patch saved in the session scratchpad).
- Toolchain: no idf.py, IDF_PATH, ~/esp, ~/.espressif; no cmake or ninja; Python 3.13 and 3.14 present; 934 GB free; network reachable (git ls-remote release/v6.1 = f0114250...).

## Risks and open questions
- IDF 6.1 compatibility with system Python 3.14 not verified; install size estimate (several GB: IDF clone with submodules plus xtensa toolchain plus managed components) is an estimate, not measured.
- Flash size: board dir has no explicit 16MB setting; confirm partition table/flash size defaults at build.
- Not flashed or built yet; display/audio behaviour on the actual board unverified. Touch RST (IO18) is not driven by the board code.
- Freenove code may differ from ES3C28P in minor ways (LED IO42 and battery divider match).

## Spike result (2026-11-11, update)
- ESP-IDF release/v6.1 (v6.1.0) cloned shallow with submodules (~770 MB) plus tools (~4.8 GB in ~/.espressif; needs apt cmake, ninja-build, libusb, ccache; python env built on Python 3.14 worked).
- `python scripts/build.py freenove-esp32s3-display-2.8-lcd` built OK: 16MB flash, partitions/v2/16m.csv (ota_0/ota_1 0x3f0000, assets 8M), xiaozhi.bin 2.66 MB.
- `idf.py -p <port> flash` OK. Boot log: ILI9341 panel created, ES8311 codec initialised, 8 MB PSRAM, no errors; fresh device enters Wi-Fi config AP (SSID Xiaozhi-xxxx, 192.168.4.1).
- Not verified by log: rotation appearance, touch at 0x38 (board code logs nothing), voice chat.
