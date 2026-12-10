# Darko MP3 Board

An ESP32-S3 MP3 player. It plays one `.mp3` from a microSD card through a MAX98357A I2S amplifier into a small speaker. One button restarts or stops playback, and new firmware is installed from the microSD card.

| Area | Where |
|---|---|
| Firmware (PlatformIO) | `platformio.ini`, `src/` |
| Schematic / layout (Altium AD25) | [hardware/README.md](hardware/README.md), [hardware/BOM.csv](hardware/BOM.csv) |
| Board outline | `hardware/board_outline.dxf` (from `tools/make_board_outline.py`) |
| Diagrams | `docs/images/` (from `tools/make_wiring_diagrams.py` and `tools/make_board_outline.py`) |
| HTML copies of the docs | `python tools/export_html.py` writes a `.html` next to every `.md` (git-ignored; needs `pip install markdown`) |

## Board outline (proposed)
![Board outline: 60 x 40 mm, four M3 holes, proposed placement](docs/images/board_outline.svg)

## Schematic wiring (custom PCB)
![Schematic wiring for the custom PCB](docs/images/schematic_wiring.svg)

See [hardware/README.md](hardware/README.md) for the Altium setup and the full pin and net table.

## Using the board
1. Format the 16 GB microSD card as **FAT32**.
2. Copy one `.mp3` file to the **root** of the card. If there are several, the alphabetically first one plays.
3. Insert the card, connect the speaker and power the board over USB-C.
4. **Short press** the button: play from the beginning (restarts if already playing).
   **Hold for 1 s:** stop.

## Firmware

### IDE setup
1. Install **VS Code** and the **PlatformIO IDE** extension (`platformio.platformio-ide`; VS Code suggests it when you open this folder).
2. Open this folder in VS Code. On the first build, PlatformIO downloads the ESP32 toolchain and libraries automatically.

Command-line alternative (`pip install platformio`):
```powershell
pio run
```

### Environments
| Env | Target | Serial log |
|---|---|---|
| `esp32s3` (default) | ESP32-S3-DevKitC-1 breadboard prototype | UART port (115200) |
| `darko_pcb` | Darko custom PCB | native USB CDC |

### Libraries (installed automatically from `platformio.ini`)
| Library | Version | Purpose |
|---|---|---|
| Arduino-ESP32 core (via `espressif32` platform) | 6.9.0 / core 2.0.17 | SD, SPI, Update (OTA), I2S |
| `earlephilhower/ESP8266Audio` | 1.9.7 | MP3 decoding and I2S output |

### First flash (USB, once per board)
```powershell
pio run -e esp32s3 -t upload
```
On the custom PCB, if the upload doesn't start, hold **BOOT**, tap **RESET**, then release BOOT.

### Updating firmware from the microSD card
1. `pio run` writes `release/firmware.bin`.
2. Copy it to the **root** of the SD card as `firmware.bin`.
3. Insert the card and power-cycle the board. At boot the board flashes the image, renames the file to `firmware.bin.applied` and reboots into the new version. The version is printed on the serial log.

If the image is invalid, it's renamed to `firmware.bin.failed` and the old firmware keeps running. If the card is write-protected, the update is skipped. A power cut mid-update leaves `firmware.bin.inprogress` and the old firmware still boots; rename the file back to `firmware.bin` to retry.

To bump the version, edit `FW_VERSION` in `platformio.ini`.

## Breadboard prototype wiring (ESP32-S3-DevKitC-1)
![Breadboard prototype wiring](docs/images/breadboard_wiring.svg)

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
| Push button | one side | GPIO7 |
| | other side | GND |

If you change a pin or the board size, re-run `python tools/make_wiring_diagrams.py` and `python tools/make_board_outline.py` to update the images.

The pins are defined in [src/config.h](src/config.h). The volume (`VOLUME`) and autoplay-on-boot (`AUTOPLAY_ON_BOOT`) settings are there too.
