# Darko MP3 Board

An ESP32-S3 audio player. It plays the `.wav` files on a microSD card through a MAX98357A I2S amplifier into a small speaker. It has full playback, navigation, volume and speed control, and new firmware is installed from the microSD card. The custom PCB has 10 LED button ports, 2 digital and 2 analog audio outputs, PWR and STATUS LEDs, and a 3D-printed enclosure.

| Area | Where |
|---|---|
| Firmware (PlatformIO) | `platformio.ini`, `src/` (ESP32 glue), `lib/DarkoMP3Board/` (player logic, unit-tested) |
| Unit tests | `test/` (run on the PC: `pio test -e native`) |
| Schematic / layout (Altium AD25) | [hardware/README.md](hardware/README.md), [PCB BOM](hardware/pcb/Darko_MP3_Board_PCB_BOM.csv), [combined BOM](hardware/Darko_MP3_Board_Combined_BOM.csv) |
| Engineering package (BOMs, connections, specifications, interconnect) | [hardware/engineering/README.md](hardware/engineering/README.md) |
| Schematic and PCB: Altium project (master copy) | [hardware/pcb/README.md](hardware/pcb/README.md) |
| Board outline | `hardware/engineering/board_outline.dxf` (from `tools/make_board_outline.py`; placement in `tools/board_layout.py`) |
| Enclosure (STEP, STL, OpenSCAD, drawings, overlay) | [hardware/engineering/enclosure/README.md](hardware/engineering/enclosure/README.md) (from `tools/make_enclosure.py`; needs `pip install cadquery`) |
| Design (features, use cases, state machines, class diagrams) | [docs/DESIGN.md](docs/DESIGN.md) (diagrams from `tools/make_design_diagrams.py`) |
| Diagrams | `docs/images/` (from `tools/make_wiring_diagrams.py`, `tools/make_design_diagrams.py`, `tools/make_board_outline.py` and `tools/make_enclosure.py`) |
| HTML copies of the docs | `python tools/export_html.py` writes a `.html` next to every `.md`, and `docs/diagrams.html` with every diagram on one page for proofing (git-ignored; needs `pip install markdown`) |

## Setting up a new computer

After cloning, run this once from the project folder:

```powershell
powershell -ExecutionPolicy Bypass -File .\setup.ps1
```

[setup.ps1](setup.ps1) checks every requirement and offers to install what's missing:
- **Required:** Git, Python 3.10+, PlatformIO, Black, Markdown, WinLibs GCC for the unit tests, clang-format 23.
- **Optional:** CadQuery, VS Code with the PlatformIO extension, KiCad 10.

It then enables the pre-commit hook and long paths, downloads the PlatformIO toolchains, and runs the full test run, which builds `release\firmware.bin`. Altium Designer 25 is licensed and installed by hand.

Options:
- `-CheckOnly` reports what's installed and what's missing, and changes nothing.
- `-Quick` runs the unit tests without the firmware builds.
- `-SkipTests` sets everything up but doesn't run the tests.
- `-Yes` installs without asking.

## Board outline (proposed)
[![Board outline: 100 x 75 mm with corner notches, four M3 holes, proposed placement of all connectors](docs/images/board_outline.svg)](docs/images/board_outline.svg)

*Original: [board_outline.svg](docs/images/board_outline.svg), drawn by [make_board_outline.py](tools/make_board_outline.py)*

## Enclosure
[![Enclosure 3D views](docs/images/enclosure/enclosure_3d.svg)](docs/images/enclosure/enclosure_3d.svg)

*Original: [enclosure_3d.svg](docs/images/enclosure/enclosure_3d.svg), drawn by [make_enclosure.py](tools/make_enclosure.py)*

A two-part PLA box, 106 × 81 × 24 mm. The ten button plugs go in from above through a solid connector block in the lid; the audio outputs, USB-C and microSD are reached through the walls. It has pinholes for BOOT and RESET, windows for the PWR and STATUS LEDs, and a silkscreened overlay. Drawings, print and assembly notes: [hardware/engineering/enclosure/README.md](hardware/engineering/enclosure/README.md).

## Schematic wiring (custom PCB)
[![Schematic wiring for the custom PCB](docs/images/schematic_wiring.svg)](docs/images/schematic_wiring.svg)

*Original: [schematic_wiring.svg](docs/images/schematic_wiring.svg), drawn by [make_wiring_diagrams.py](tools/make_wiring_diagrams.py)*

See [hardware/README.md](hardware/README.md) for the Altium setup and the full pin and net table.

## Using the board
1. Format the 16 GB microSD card as **FAT32**.
2. Copy the `.wav` files to the **root** of the card. Folders, hidden files (including macOS `._` files) and other file types are ignored. See [Audio format](#audio-format-wav-only) for converting other audio.
3. Optional playlists: every `.m3u` file in the root is a playlist, with one file name per line. Lines starting with `#` are ignored, and listed files that aren't on the card are skipped. Playlist 0 (`all`) always holds every track in alphabetical order; the `.m3u` playlists are numbered 1, 2, … in file-name order and play in their listed order. The board starts on `playlist.m3u` if it exists, otherwise on playlist 0. Switch with `playlists` / `playlist <id|name>` on the console.
4. Optional per-track settings: a `tracks.ini` in the root overrides volume, speed and skip amount for individual tracks:
   ```
   # [file name] then <volume|speed|skip>_<min|max|step|default> = value
   [Loud Song.wav]
   volume_default = 40
   volume_max = 80
   volume_step = 2
   [Slow intro.wav]
   speed_default = 0.8
   ```
   `step` can also be written `increment` or `interval`. A track's `default` sets its starting level while it plays; the next track without one goes back to the listener's level. Min/max/step overrides apply only while that track plays. Mistakes are reported on the serial console with their line numbers.
4. Insert the card, connect the speaker and power the board over USB-C.

[![Use cases](docs/images/design/use_cases.svg)](docs/images/design/use_cases.svg)

*Original: [use_cases.svg](docs/images/design/use_cases.svg), drawn by [make_design_diagrams.py](tools/make_design_diagrams.py)*

### Audio format: WAV only
The board plays uncompressed **WAV** files (`.wav` or `.wave`): PCM, 8/16/24/32-bit, any sample rate the amplifier accepts (8–96 kHz), mono, stereo or more channels. Other files are ignored. A WAV it can't play (for example a compressed one) is skipped, and the console says why (`ok: playing b.wav (skipped: cannot play a.wav: compressed WAV (format 0x0055); save it as PCM)`).

To convert other audio, export it as 16-bit PCM WAV (44.1 kHz is a good default) from Audacity or similar, or use `ffmpeg -i song.mp3 -acodec pcm_s16le -ar 44100 song.wav`. A 16 GB card holds about 24 hours of 44.1 kHz 16-bit stereo.

### Audio outputs
The custom PCB has four audio outputs on one I2S bus, all playing at once:
- **2 digital:** two MAX98357A amplifiers drive speakers on `SPK1` (left) and `SPK2` (right), 3.2 W each.
- **2 analog:** a PCM5102A DAC gives left and right at line level on a 3.5 mm jack (`LINE`) and a 3-pin header, for powered speakers or an external amplifier.

Choose **mono** or **stereo** with `output mono` or `output stereo` (default `stereo`). In mono every output plays (L+R)/2. Fit only the outputs a build needs; see [hardware/README.md](hardware/README.md#audio-outputs-2-digital-2-analog-mono-or-stereo). On the breadboard prototype, one MAX98357A gives mono and two give stereo. Multichannel WAV files (for example 5.1) are downmixed to the chosen output without clipping.

### LED buttons
The board supports up to 10 LED buttons (4-pin JST ports p1–p10; p10 only on the custom PCB). Each one has a **press** action and a **hold** action, set in [src/config.h](src/config.h). Any action from the table below can be assigned: `play restart pause resume toggle stop next prev random fwd back skip_up skip_down skip_reset vol_up vol_down vol_reset speed_up speed_down speed_reset`.

| Port | Press | Hold |
|---|---|---|
| p1 | restart | stop |
| p2 | play/pause (`toggle`) | stop |
| p3 | next | next |
| p4 | previous | previous |
| p5 | skip forward | skip forward |
| p6 | skip back | skip back |
| p7 | volume up | volume up |
| p8 | volume down | volume down |

**Button events.** Each switch is debounced (30 ms) and reports four things:
- **press:** the switch went down.
- **hold:** it has been down for the hold time (1 s). The **hold action** runs now, once.
- **release:** it came back up, with how long it was held. If that was before the hold time, the **press action** runs now.
- **held time:** how long it has been down, measured from the first contact, so the debounce delay isn't counted.

Every event is printed on the serial console (`[button] p1 press`, `[button] p1 hold`, `[button] p1 release after 1240 ms (held)`), and `buttons` shows each switch's state (`switch pressed 820 ms`, `switch pressed 1300 ms, holding`, `switch released (last press 250 ms)`). The debounce and hold times are `DEBOUNCE_MS` and `LONG_PRESS_MS` in [src/config.h](src/config.h).

All LEDs are on at 50% at boot. The pins for each port are in [hardware/README.md](hardware/README.md#led-button-ports).

[![Button state machine: press, hold, release](docs/images/design/state_button.svg)](docs/images/design/state_button.svg)

*Original: [state_button.svg](docs/images/design/state_button.svg), drawn by [make_design_diagrams.py](tools/make_design_diagrams.py)*

[![LED state machine](docs/images/design/state_led.svg)](docs/images/design/state_led.svg)

*Original: [state_led.svg](docs/images/design/state_led.svg), drawn by [make_design_diagrams.py](tools/make_design_diagrams.py)*

### Serial console
Every feature is available from a serial terminal at 115200 baud (`pio device monitor`). Type `help` to list the commands.

| Feature | Commands |
|---|---|
| Playback | `play` (start, or resume when paused) · `restart` · `pause` · `resume` · `toggle` · `stop` |
| Track navigation | `next` · `prev` · `select 3` or `select song name.wav` · `random` · `list` |
| Play order (current playlist) | `order alpha` · `order preset` (the `.m3u` order) · `order shuffle` |
| Skip within track | `fwd` · `back` |
| Skip amount (seconds) | `skip up` · `skip down` · `skip reset` · `skip set 15` · `skip min 1` · `skip max 300` · `skip step 5` · `skip default 10` |
| Volume (%) | `vol up` · `vol down` · `vol reset` · `vol 40` · `vol set 40` · `vol min 0` · `vol max 100` · `vol step 5` · `vol default 25` |
| Speed (×) | `speed up` · `speed down` · `speed reset` · `speed set 1.25` · `speed min/max/step/default <v>` |
| When a track ends | `mode stop` (go idle) · `mode loop` (until stopped) · `mode loop 3` (play 3 times in total) · `mode next` (next in the play order) |
| Options | `wrap on/off` (in `next` mode, go back to the first track after the last) · `volreset on/off` (reset volume to default when a track ends) |
| Speaker output | `output` (show) · `output mono` · `output stereo` |
| Tracks and playlists | `track` or `track 3` (length, alphabetical index, overrides) · `playlists` · `playlist 2` or `playlist party` |
| Info | `status` · `list` (with lengths) · `errors` / `errors clear` · `rescan` (re-read the card) · `help` |
| Buttons | `buttons` (ports, pins, functions, switch state and held time, LED state) |
| LED on/off | `led <buttons> on` · `led <buttons> off` · `led <buttons> status` |
| LED toggles | `led <buttons> toggle` (on/off) · `toggle maxoff` (max/off) · `toggle maxmin` (max/min) |
| LED brightness (%) | `led <buttons> bright up/down/reset` · `bright 40` · `bright set/min/max/step/default <v>` |
| LED patterns | `led <buttons> pattern pulse` (or `blink`, `bounce`, `flicker`, a custom name, or its ID number) |
| Pattern sync | `led <buttons> sync on` (default: all LEDs on a pattern follow one global clock, so an LED that leaves and comes back is back in step) · `sync off` (the pattern restarts from its beginning whenever it's set on that LED) |
| Patterns | `patterns` (list) · `pattern <name\|id>` (show) · `pattern <name\|id> <parameters>` (change, or create a new one if the name is new) |

**Choosing buttons:** `<buttons>` is one or more of these, comma-separated without spaces:
- `all`
- a port: `p3`, `port3`, or a range `p1-4`
- a GPIO (switch or LED pin): `gpio7`, `g15`
- a function label: `play`, `next`, `vol_up` …
- a group: `playback`, `navigation` (= `intertrack` + `intratrack`), `intertrack`, `intratrack`, `adjustment` (= `volume` + `speed`), `volume`, `speed`

For example: `led p1,volume,gpio39 pattern pulse`.

**Pattern parameters** (`pattern <name|id> key value …`). Each cycle runs rise → high → fall → low. High is the LED's max brightness and low is its min.

| Parameter | Meaning |
|---|---|
| `rise <ms>` · `fall <ms>` | fade-in / fade-out time |
| `high <ms>` · `low <ms>` | time at max / min brightness |
| `ramps in` / `ramps out` | whether `high`/`low` include the rise/fall time (`in`) or come on top of it (`out`, default) |
| `shape <s>` · `rise-shape <s>` · `fall-shape <s>` | `linear`, `ease-in` (exponential), `ease-out` (R-curve), `ease-in-out` (S-curve), `bounce` |
| `period <ms>` *or* `freq <hz>` | cycle length. If you also give times, they must add up to it, or the change is cancelled with an error. Given alone, the existing times are scaled to fit. Without one, the period is the sum of the times. |
| `type wave` / `type flicker` | `flicker` shows random levels, each held for a random time between `low` and `high` ms |

Built-in patterns: `1 pulse` (1 s S-curve up and down), `2 blink` (1 Hz), `3 bounce` (ease-out rise, bouncing fall), `4 flicker`. A new name creates a custom pattern, numbered from 5. For example, `pattern heartbeat rise 80 high 40 fall 300 low 580 shape ease-out`.

Button, LED and pattern changes made from the console aren't saved and reset at the next boot.

**Errors:** every problem the board hits is printed on the serial console as `[error] E203 unsupported WAV format: song.wav (audio)`, counted, and kept (the last 16) for the `errors` command. Codes are grouped by area (hundreds digit) and are defined in [error.h](lib/DarkoMP3Board/src/error.h) / [error.cpp](lib/DarkoMP3Board/src/error.cpp):

| Code | Area | Severity | Meaning |
|---|---|---|---|
| E101 | SD card | error | no microSD card, or it can't be read |
| E102 | SD card | error | microSD card is read-only |
| E103 | SD card | warning | cannot open file |
| E201 | Audio | warning | not a WAV file |
| E202 | Audio | warning | compressed WAV; save it as PCM |
| E203 | Audio | warning | unsupported WAV format |
| E204 | Audio | warning | damaged WAV header |
| E205 | Audio | error | I2S audio driver failed to start |
| E301 | Settings | warning | expected [track name] or setting = value |
| E302 | Settings | warning | setting before any [track name] |
| E303 | Settings | warning | unknown setting |
| E304 | Settings | warning | setting needs a number |
| E401 | Leds | warning | no LED PWM channel left |
| E501 | Update | error | firmware image is empty |
| E502 | Update | error | cannot start firmware update |
| E503 | Update | error | firmware image was not completely written |
| E504 | Update | error | firmware image is invalid |

[![Player state machine](docs/images/design/state_player.svg)](docs/images/design/state_player.svg)

*Original: [state_player.svg](docs/images/design/state_player.svg), drawn by [make_design_diagrams.py](tools/make_design_diagrams.py)*

[![End-of-track (completion) sub-state machine](docs/images/design/state_completion.svg)](docs/images/design/state_completion.svg)

*Original: [state_completion.svg](docs/images/design/state_completion.svg), drawn by [make_design_diagrams.py](tools/make_design_diagrams.py)*

**How navigation behaves:** `next`, `prev`, `select` and `random` start the new track if something is playing or paused. When the player is stopped, they only move the selection; `play` then starts it.

**Defaults** (set in [src/config.h](src/config.h)): volume 25% (0–100, step 5), speed 1.0× (0.5–2.0, step 0.1), skip 10 s (1–300, step 5), end-of-track mode `stop`, wrap on. Changes made from the console are not saved and reset at the next boot.

**Known limitations:**
- Speed changes the playback rate, so the pitch rises and falls with it (no time-stretching).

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
| `native` | Unit tests on the PC | — |

### Code layout
- `lib/DarkoMP3Board/`: all player logic as plain C++ with no Arduino dependencies, so it compiles and is tested on the PC: one file per object: `error` (error codes, definitions and the `Error` object), `error_log` (error handling: recent errors, count, handler), `track` (one .wav: name, length, alphabetical index, overrides), `track_settings` (per-track overrides, `tracks.ini`), `playlist` (ID, name, track list, playback method, selection), `library` (all playlists: every track + one per `.m3u`), `adjustable` (volume/speed/skip settings), `player_modes` (play state, loop modes), `player_info` (snapshot of the current track, playlist, settings and loop mode), `player_controller` (playback, navigation, end-of-track modes, track overrides), `opt` (optional values), `audio_format` (WAV headers, sample conversion, timing), `speaker_layout` (mono/stereo output and downmixing), `button_detector` (debounce; press, hold, release, held time), `buttons` (actions, groups, button selection), `led_shape` (fade shapes), `led_pattern` (one pattern: ID, name, timing), `led_pattern_library` (built-in and custom patterns), `led_controller` (per-LED brightness, toggles, patterns, sync) and `commands` (serial console).
- `src/`: ESP32 glue: `esp32_backend` (WAV from SD to the I2S driver: volume, speed, mono/stereo, seeking, position), `sd_update` and `main`.

[![Architecture](docs/images/design/architecture.svg)](docs/images/design/architecture.svg)

*Original: [architecture.svg](docs/images/design/architecture.svg), drawn by [make_design_diagrams.py](tools/make_design_diagrams.py)*

[![Class diagram overview](docs/images/design/class_overview.svg)](docs/images/design/class_overview.svg)

*Original: [class_overview.svg](docs/images/design/class_overview.svg), drawn by [make_design_diagrams.py](tools/make_design_diagrams.py)*

[![Boot and main loop state machine](docs/images/design/state_boot.svg)](docs/images/design/state_boot.svg)

*Original: [state_boot.svg](docs/images/design/state_boot.svg), drawn by [make_design_diagrams.py](tools/make_design_diagrams.py)*

### Code style
The default is standard C++ formatting: clang-format with [.clang-format](.clang-format) (LLVM style, 4-space indent, 120 columns). It's what VS Code applies on **Shift+Alt+F** (C/C++ extension), and what the formatter script applies by default:

```
python tools/format_code.py          # rewrite files (standard style)
python tools/format_code.py --check  # list files that need it (exit 1 if any)
```

The script finds the clang-format bundled with the VS Code C/C++ extension (or set `CLANG_FORMAT`) and also trims trailing whitespace and adds a final newline to text files. Committed code is in the standard style.

#### Optional house style
`python tools/format_code.py --style house` (add `--check` to only report) applies the house style instead: clang-format with [tools/house-style.clang-format](tools/house-style.clang-format), then the rules clang-format can't express. It's optional: running the default formatter (or Shift+Alt+F) puts a file back to the standard style. These rules apply only to house style. The naming, unit-comment and declaration-grouping conventions below them are followed by hand in either style:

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
- **Pins and buttons** ([src/config.h](src/config.h)): `GPIO_#` (GPIO number), `PIN_#` (ESP32-S3-WROOM-1 module pin), `BUTTON_#` / `LED_#` / `LED_BUTTON_#` (silkscreen port p#: its switch, its LED, both), `VOLUME_UP_BUTTON` / `VOLUME_UP_LED` / `VOLUME_UP_LED_BUTTON` (by function), and groups such as `VOLUME_LED_BUTTONS`.
- **Comments:** `// comment` at the end of a line or as a one-line lead-in, `/* comment */` in the middle of code, and multi-line comments as:
  ```
  /* Header
   * Body
   *   indented body (2 spaces per level)
   * Footer */
  ```

### Unit tests (test-driven)
`python tools/run_tests.py` is the full test run: the format check, then the unit tests and both ESP32 builds in the standard style and again in house style (on a formatted copy). `--quick` skips the builds. A pre-commit hook (`.githooks/pre-commit`; enable once per clone with `git config core.hooksPath .githooks`) blocks commits that aren't formatted.

Features are built test-first. Write the failing test in `test/test_<module>/`, then make it pass. The tests run on the PC and need a host GCC. On Windows, install WinLibs (`winget install BrechtSanders.WinLibs.POSIX.UCRT`) and add its `mingw64\bin` folder to PATH:
```powershell
pio test -e native
```

### Libraries (installed automatically from `platformio.ini`)
| Library | Version | Purpose |
|---|---|---|
| Arduino-ESP32 core (via `espressif32` platform) | 6.9.0 / core 2.0.17 | SD, SPI, Update (OTA), I2S driver, LEDC PWM. No other libraries are needed. |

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

[![Firmware update from the card](docs/images/design/state_update.svg)](docs/images/design/state_update.svg)

*Original: [state_update.svg](docs/images/design/state_update.svg), drawn by [make_design_diagrams.py](tools/make_design_diagrams.py)*

To bump the version, edit `FW_VERSION` in `platformio.ini`.

## Breadboard prototype wiring (ESP32-S3-DevKitC-1)
[![Breadboard prototype wiring](docs/images/breadboard_wiring.svg)](docs/images/breadboard_wiring.svg)

*Original: [breadboard_wiring.svg](docs/images/breadboard_wiring.svg), drawn by [make_wiring_diagrams.py](tools/make_wiring_diagrams.py)*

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

Ports p2–p8 wire the same way with their own pins, listed in [hardware/README.md](hardware/README.md#led-button-ports).

If you change a pin or the board size, re-run `python tools/make_wiring_diagrams.py` and `python tools/make_board_outline.py` to update the images.

The pins are defined in [src/config.h](src/config.h), along with the button table, the volume, speed, skip and LED brightness ranges, and `AUTOPLAY_ON_BOOT`.
