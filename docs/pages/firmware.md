# Darko MP3 Board: firmware

The ESP32-S3 firmware: a PlatformIO project in [firmware/](../../firmware/). The player logic is the [DarkoMP3Board library](darko-mp3-board-library.md), unit-tested on the PC ([tests](tests.md)); the libraries it needs are in [required libraries](required-libraries.md).

## IDE setup
1. Install **VS Code** and the **PlatformIO IDE** extension (`platformio.platformio-ide`; VS Code suggests it when you open the `firmware/` folder).
2. Open the `firmware/` folder in VS Code (not the repository root: PlatformIO needs `platformio.ini` at the top). On the first build, PlatformIO downloads the ESP32 toolchain and libraries automatically.

Command-line alternative (`pip install platformio`), from the `firmware/` folder:
```powershell
cd firmware
pio run
```
From the repository root, add `-d firmware` to any `pio` command instead.

## Environments
| Env | Target | Serial log |
|---|---|---|
| `esp32s3` (default) | ESP32-S3-DevKitC-1 breadboard prototype | UART port (115200) |
| `darko_pcb` | Darko custom PCB | native USB CDC |
| `darko_peripheral` | [MP3_Board_Peripheral](peripheral.md): no buttons, BrightSign over USB serial | native USB CDC (never blocks) |
| `native` | Unit tests on the PC | — |

## Code layout
- `firmware/lib/DarkoMP3Board/`: all player logic as plain C++ with no Arduino dependencies, so it compiles and is tested on the PC: one file per object: `error` (error codes, definitions and the `Error` object), `error_log` (error handling: recent errors, count, handler), `track` (one .wav: name, length, alphabetical index, overrides), `track_settings` (per-track overrides, `tracks.ini`), `playlist` (ID, name, track list, playback method, selection), `library` (all playlists: every track + one per `.m3u`), `adjustable` (volume/speed/skip settings), `player_modes` (play state, loop modes), `player_info` (snapshot of the current track, playlist, settings and loop mode), `player_controller` (playback, navigation, end-of-track modes, track overrides), `opt` (optional values), `audio_format` (WAV headers, sample conversion, timing), `speaker_layout` (mono/stereo output and downmixing), `button_detector` (debounce; press, hold, release, held time), `buttons` (actions, groups, button selection), `led_shape` (fade shapes), `led_pattern` (one pattern: ID, name, timing), `led_pattern_library` (built-in and custom patterns), `led_controller` (per-LED brightness, toggles, patterns, sync) and `commands` (serial console).
- `firmware/Darko_MP3_Firmware_Source/`: ESP32 glue: `esp32_backend` (WAV from SD to the I2S driver: volume, speed, mono/stereo, seeking, position), `sd_update` and `main`.

[![Architecture](../images/diagrams/architecture.svg)](../images/diagrams/architecture.svg)

*Original: [architecture.svg](../images/diagrams/architecture.svg), drawn by [make_design_diagrams.py](../../software/tools/make_design_diagrams.py)*

[![Class diagram overview](../images/diagrams/class_overview.svg)](../images/diagrams/class_overview.svg)

*Original: [class_overview.svg](../images/diagrams/class_overview.svg), drawn by [make_design_diagrams.py](../../software/tools/make_design_diagrams.py)*

[![Boot and main loop state machine](../images/diagrams/state_boot.svg)](../images/diagrams/state_boot.svg)

*Original: [state_boot.svg](../images/diagrams/state_boot.svg), drawn by [make_design_diagrams.py](../../software/tools/make_design_diagrams.py)*

## Code style
The default is standard C++ formatting: clang-format with [firmware/.clang-format](../../firmware/.clang-format) (LLVM style, 4-space indent, 120 columns). It's what VS Code applies on **Shift+Alt+F** (C/C++ extension), and what the formatter script applies by default:

```
python software/tools/format_code.py          # rewrite files (standard style)
python software/tools/format_code.py --check  # list files that need it (exit 1 if any)
```

The script finds the clang-format bundled with the VS Code C/C++ extension (or set `CLANG_FORMAT`) and also trims trailing whitespace and adds a final newline to text files. Committed code is in the standard style.

### Optional house style
`python software/tools/format_code.py --style house` (add `--check` to only report) applies the house style instead: clang-format with [software/tools/house-style.clang-format](../../software/tools/house-style.clang-format), then the rules clang-format can't express. It's optional: running the default formatter (or Shift+Alt+F) puts a file back to the standard style. These rules apply only to house style. The naming, unit-comment and declaration-grouping conventions below them are followed by hand in either style:

- **Whitespace:** tab indent, tab width 4 (spaces only for alignment), no trailing whitespace, every file ends with a newline (both styles).
- **File header:** `// <file name>`, blank line, a description comment, blank line, then the `#` directives.
- **Guard clauses on one line:** `if (c) return x;` or `if (c) {doThing(); return x;}`. The default path follows, then its `return`.
- **Switch cases on one line:** `case A: return x;` or `case B: {doThing(); return x;}`. `default:` is a block: the label, then one statement per line.
- **Aligned blocks:** consecutive guards and cases line up their conditions, statements and returns. Consecutive declarations, assignments and macros line up. Brace tables line up in columns: numbers right-aligned, everything else left-aligned, commas in a column.
- **Sections:** every block (function, `if`, loop, lambda, ...) starts with a blank line after its opening brace, and a blank line separates each run of statements of one kind from the next: guards, variables (declarations and assignments), execution (calls), modification (`++`, `+=`), branches (`if` / loops / `switch` blocks), exits (`return`). Nested blocks are split the same way. Statements are never reordered, so a kind can appear more than once.
- **One-line functions:** consecutive one-line functions (`float up() { return set(value_ + step_); }`) line up their `{ body }` in one column.
- **Object declarations:** with two or more constructor arguments, one argument per line, starting 4 columns after the object name, and `);` on its own line (`.cpp` files):
  ```
  darko::PlayerController player(
                              audio,
                              library.at(0),
                              hardwareRandom,
                              playerSettings()
  );
  ```
- **Declarations:** one per line (`int a = 1, b = 2;` and `a = b = 0;` are split). In a block, declarations of the same type sit together. A value with a unit says it in an end-of-line comment (`// ms`, `// %`, `// Hz`, `// x`). The formatter splits declarations; grouping and units are by hand, because reordering struct fields can change brace initialisation.
- **Pins and buttons** ([config.h](../../firmware/Darko_MP3_Firmware_Source/config.h)): `GPIO_#` (GPIO number), `PIN_#` (ESP32-S3-WROOM-1 module pin), `BUTTON_#` / `LED_#` / `LED_BUTTON_#` (silkscreen port p#: its switch, its LED, both), `VOLUME_UP_BUTTON` / `VOLUME_UP_LED` / `VOLUME_UP_LED_BUTTON` (by function), and groups such as `VOLUME_LED_BUTTONS`.
- **Comments:** `// comment` at the end of a line or as a one-line lead-in, `/* comment */` in the middle of code, and multi-line comments as:
  ```
  /* Header
   * Body
   *   indented body (2 spaces per level)
   * Footer */
  ```

## First flash (USB, once per board)
```powershell
pio run -e darko_pcb -t upload
```
Use `-e esp32s3` for the breadboard prototype.
On the custom PCB, if the upload doesn't start, hold **BOOT**, tap **RESET**, then release BOOT.

## Updating firmware from the microSD card
1. `pio run` writes `firmware/bin/firmware.bin` (the last environment built).
2. Copy it to the **root** of the SD card as `firmware.bin`.
3. Insert the card and power-cycle the board. At boot the board flashes the image, renames the file to `firmware.bin.applied` and reboots into the new version. The version is printed on the serial log.

If the image is invalid, it's renamed to `firmware.bin.failed` and the old firmware keeps running. If the card is write-protected, the update is skipped. A power cut mid-update leaves `firmware.bin.inprogress` and the old firmware still boots; rename the file back to `firmware.bin` to retry.

[![Firmware update from the card](../images/diagrams/state_update.svg)](../images/diagrams/state_update.svg)

*Original: [state_update.svg](../images/diagrams/state_update.svg), drawn by [make_design_diagrams.py](../../software/tools/make_design_diagrams.py)*

To bump the version, edit `FW_VERSION` in `firmware/platformio.ini`.

## Build outputs (`firmware/bin/`, git-ignored)

Every build writes these ([copy_firmware.py](../../software/tools/copy_firmware.py)):

| File | For |
|---|---|
| `firmware/bin/firmware.bin` | Updating a board from the microSD card (above) |
| `firmware/bin/<env>/bootloader.bin`, `partitions.bin`, `boot_app0.bin`, `firmware.bin` | Flashing a blank board over USB, for example at the manufacturer |
| `firmware/bin/<env>/flash.txt` | The flash offsets and the `esptool.py write_flash` command for those files |

For a production run, send the `firmware/bin/darko_pcb/` folder: `flash.txt` has the one command that programs a board.
