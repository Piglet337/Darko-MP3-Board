# Darko MP3 Board: breadboard prototype (ESP32-S3-DevKitC-1)

The first prototype, before the custom PCB: a DevKitC-1 on a breadboard (`pio run -e esp32s3`).

[![Breadboard prototype wiring](../images/schematics/breadboard_wiring.svg)](../images/schematics/breadboard_wiring.svg)

*Original: [breadboard_wiring.svg](../images/schematics/breadboard_wiring.svg), drawn by [make_wiring_diagrams.py](../../software/tools/make_wiring_diagrams.py)*

| Module | Pin | ESP32-S3 |
|---|---|---|
| MAX98357A | VIN | 5V |
| | GND | GND |
| | BCLK | GPIO4 |
| | LRC | GPIO5 |
| | DIN | GPIO6 |
| | +/- | Speaker (4–8 Ω) |
| microSD breakout (SPI, 3.3 V) | VCC | 3V3 |
| | GND | GND |
| | CS | GPIO10 |
| | MOSI | GPIO11 |
| | SCK | GPIO12 |
| | MISO | GPIO13 |
| LED button p1 | SW | GPIO7 |
| | GND | GND |
| | LED+ | 5V |
| | LED− | N-MOSFET drain (source to GND; gate to GPIO15 through 100 Ω, 100 kΩ gate to GND) |

Ports p2–p8 wire the same way with their own pins, listed in [hardware.md](hardware.md#led-button-ports).

If you change a pin or the board size, re-run `python software/tools/make_wiring_diagrams.py` and `python software/tools/make_board_outline.py` to update the images.

The pins are defined in [config.h](../../firmware/Darko_MP3_Firmware_Source/config.h), along with the button table, the volume, speed, skip and LED brightness ranges, and `AUTOPLAY_ON_BOOT`.
