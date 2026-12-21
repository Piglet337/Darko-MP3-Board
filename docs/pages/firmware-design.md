# Darko MP3 Board: design

Diagrams are generated: `python software/tools/make_design_diagrams.py` (design) and `python software/tools/make_wiring_diagrams.py` (wiring).

## Features and capabilities

- **Playback:** PCM `.wav` files from the microSD card root (mono or stereo, 8/16/24/32-bit). Play, pause, resume, stop, restart. Skip forward and back within a track.
- **Navigation:** next, previous, select by number, random track. Optional wrap at the ends of the playlist.
- **Playlists:** playlist 0 holds every track. Each `.m3u` file on the card adds a playlist. Play order can be alphabetical, preset (the `.m3u` order) or shuffled.
- **End-of-track modes:** stop, loop forever, loop N times, or go to the next track. Volume can optionally reset when a track completes.
- **Settings:** volume, speed and skip amount, each with a min, max, step and default. `tracks.ini` can override them per track.
- **Audio outputs:** 2 digital (two MAX98357A speaker amps) and 2 analog (PCM5102A line out, 3.5 mm jack and header), all mono or stereo.
- **LED buttons (p1–p10, the most without resistor-ID expansion):** debounced press, hold and release. Each button has a press action and a hold action. The LEDs can be on, off, max or min, or run a pattern (wave or flicker, synced or free-running), with adjustable brightness.
- **Status LEDs:** red PWR (on whenever 3.3 V is up) and green STATUS (on while the firmware runs, blinking for 3 s after an error).
- **Enclosure:** two-part PLA box, 106 × 81 × 24 mm, with the button plugs going in from above through a solid connector block in the lid, the audio outputs, USB-C and microSD through the walls, BOOT/RESET pinholes, LED windows, a silkscreened overlay, rubber feet, a velcro area and keyhole slots ([enclosure.md](enclosure.md)).
- **Serial console:** playback, playlist, track, LED, pattern, button and error commands (see the [user guide](user-guide.md)).
- **Errors:** numbered error codes (E1xx SD card, E2xx audio, E3xx settings, E4xx LEDs, E5xx update). Errors are kept in a log of recent errors, printed on the console and listed by `errors`.
- **Firmware update from the card:** put `firmware.bin` in the card root. It's written to the spare OTA slot and the file is renamed `.applied` or `.failed`.
- **Quality:** 204 unit tests on the PC. `python software/tools/run_tests.py` runs the format check, then tests and ESP32 builds in both code styles. A pre-commit hook checks formatting.

## Architecture
[![Architecture](../images/diagrams/architecture.svg)](../images/diagrams/architecture.svg)

*Original: [architecture.svg](../images/diagrams/architecture.svg), drawn by [make_design_diagrams.py](../../software/tools/make_design_diagrams.py)*

## Use cases
[![Use cases](../images/diagrams/use_cases.svg)](../images/diagrams/use_cases.svg)

*Original: [use_cases.svg](../images/diagrams/use_cases.svg), drawn by [make_design_diagrams.py](../../software/tools/make_design_diagrams.py)*

## State machines
### Board: boot and main loop
[![Board state machine](../images/diagrams/state_boot.svg)](../images/diagrams/state_boot.svg)

*Original: [state_boot.svg](../images/diagrams/state_boot.svg), drawn by [make_design_diagrams.py](../../software/tools/make_design_diagrams.py)*

#### Sub-state machine: scan card
[![Scan card](../images/diagrams/state_scan.svg)](../images/diagrams/state_scan.svg)

*Original: [state_scan.svg](../images/diagrams/state_scan.svg), drawn by [make_design_diagrams.py](../../software/tools/make_design_diagrams.py)*

#### Sub-state machine: firmware update
[![Firmware update](../images/diagrams/state_update.svg)](../images/diagrams/state_update.svg)

*Original: [state_update.svg](../images/diagrams/state_update.svg), drawn by [make_design_diagrams.py](../../software/tools/make_design_diagrams.py)*

### Player
[![Player state machine](../images/diagrams/state_player.svg)](../images/diagrams/state_player.svg)

*Original: [state_player.svg](../images/diagrams/state_player.svg), drawn by [make_design_diagrams.py](../../software/tools/make_design_diagrams.py)*

#### Sub-state machine: open track
[![Open track](../images/diagrams/state_open_track.svg)](../images/diagrams/state_open_track.svg)

*Original: [state_open_track.svg](../images/diagrams/state_open_track.svg), drawn by [make_design_diagrams.py](../../software/tools/make_design_diagrams.py)*

#### Sub-state machine: completion
[![Completion](../images/diagrams/state_completion.svg)](../images/diagrams/state_completion.svg)

*Original: [state_completion.svg](../images/diagrams/state_completion.svg), drawn by [make_design_diagrams.py](../../software/tools/make_design_diagrams.py)*

### Button
[![Button state machine](../images/diagrams/state_button.svg)](../images/diagrams/state_button.svg)

*Original: [state_button.svg](../images/diagrams/state_button.svg), drawn by [make_design_diagrams.py](../../software/tools/make_design_diagrams.py)*

### LED
[![LED state machine](../images/diagrams/state_led.svg)](../images/diagrams/state_led.svg)

*Original: [state_led.svg](../images/diagrams/state_led.svg), drawn by [make_design_diagrams.py](../../software/tools/make_design_diagrams.py)*

## Class diagrams
### Overview
[![Class overview](../images/diagrams/class_overview.svg)](../images/diagrams/class_overview.svg)

*Original: [class_overview.svg](../images/diagrams/class_overview.svg), drawn by [make_design_diagrams.py](../../software/tools/make_design_diagrams.py)*

### Player
[![Player classes](../images/diagrams/class_player.svg)](../images/diagrams/class_player.svg)

*Original: [class_player.svg](../images/diagrams/class_player.svg), drawn by [make_design_diagrams.py](../../software/tools/make_design_diagrams.py)*

### Library, playlists and tracks
[![Library classes](../images/diagrams/class_library.svg)](../images/diagrams/class_library.svg)

*Original: [class_library.svg](../images/diagrams/class_library.svg), drawn by [make_design_diagrams.py](../../software/tools/make_design_diagrams.py)*

### Buttons and LEDs
[![Button and LED classes](../images/diagrams/class_buttons_leds.svg)](../images/diagrams/class_buttons_leds.svg)

*Original: [class_buttons_leds.svg](../images/diagrams/class_buttons_leds.svg), drawn by [make_design_diagrams.py](../../software/tools/make_design_diagrams.py)*

### Errors and console
[![Error and console classes](../images/diagrams/class_errors_console.svg)](../images/diagrams/class_errors_console.svg)

*Original: [class_errors_console.svg](../images/diagrams/class_errors_console.svg), drawn by [make_design_diagrams.py](../../software/tools/make_design_diagrams.py)*

## Sequence: a button press skips to the next track
[![Button Next sequence](../images/diagrams/sequence_button_next.svg)](../images/diagrams/sequence_button_next.svg)

*Original: [sequence_button_next.svg](../images/diagrams/sequence_button_next.svg), drawn by [make_design_diagrams.py](../../software/tools/make_design_diagrams.py)*

## Wiring, board outline and enclosure
[![Schematic wiring](../images/schematics/schematic_wiring.svg)](../images/schematics/schematic_wiring.svg)

*Original: [schematic_wiring.svg](../images/schematics/schematic_wiring.svg), drawn by [make_wiring_diagrams.py](../../software/tools/make_wiring_diagrams.py)*

[![Breadboard wiring](../images/schematics/breadboard_wiring.svg)](../images/schematics/breadboard_wiring.svg)

*Original: [breadboard_wiring.svg](../images/schematics/breadboard_wiring.svg), drawn by [make_wiring_diagrams.py](../../software/tools/make_wiring_diagrams.py)*

[![Board outline](../../hardware/pcb/design/board_outline.svg)](../../hardware/pcb/design/board_outline.svg)

*Original: [board_outline.svg](../../hardware/pcb/design/board_outline.svg), drawn by [make_board_outline.py](../../software/tools/make_board_outline.py)*

[![Enclosure: top and walls](../../hardware/enclosure/engineering/drawings/enclosure_views.svg)](../../hardware/enclosure/engineering/drawings/enclosure_views.svg)

*Original: [enclosure_views.svg](../../hardware/enclosure/engineering/drawings/enclosure_views.svg), drawn by [make_enclosure.py](../../software/tools/make_enclosure.py)*
