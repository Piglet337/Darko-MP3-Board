# Darko MP3 Board: master document

An ESP32-S3 audio player. It plays the `.wav` files on a microSD card through two MAX98357A amplifiers into speakers, and through a PCM5102A DAC to a line output. It has full playback, navigation, volume and speed control, playlists and per-track settings, and installs new firmware from the microSD card. The custom PCB has 10 LED button ports, 2 digital and 2 analog audio outputs, PWR and STATUS LEDs, and a 3D-printed enclosure with a silkscreened overlay.

This page describes the project and the repository, and links every page. Every document lives in [docs/pages/](pages/); the `README.md` in each folder is a short pointer to its page here.

## Pages

| Area | Page | What's in it |
|---|---|---|
| **Using the board** | [User guide](pages/user-guide.md) | The microSD card, audio format and outputs, LED buttons, every console command and error code |
| **Hardware** | [Hardware](pages/hardware.md) | Schematic setup, pin and net map, power, board layout rules and the placement guide |
| | [PCB](pages/pcb.md) | The Altium Designer 25 project (master copy): import, DRC, images for the docs, manufacturing files |
| | [Enclosure](pages/enclosure.md) | The 3D-printed case: models, drawings, printing, hardware, assembly, overlay |
| | [Printed mock-up](pages/mockup.md) | Paper sheets at 1:1 for the 3D-printed look-alike: overlay, board sticker, part wraps, hardware |
| | [Bills of materials](pages/bom.md) | Electrical (on and off the board) and mechanical BOMs *(generated)* |
| | [Connections](pages/connections.md) | Every connector pin, the cables and mating parts, the buses *(generated)* |
| | [Specifications](pages/specifications.md) | Electrical, audio, mechanical and environmental *(generated)* |
| | [Engineering package](pages/engineering.md) | Index of every engineering file *(generated)* |
| | [Breadboard prototype](pages/breadboard.md) | The DevKitC-1 prototype and its wiring |
| | [Audio Board redesign (226MP3)](pages/audio-board.md) | 12 V, 6 slots for plug-in output cartridges (3.5 mm analog, amplifier, split mono, USB-C digital, expander, Bluetooth, Auracast), AUX in, streams and routing, Standalone / Peripheral MODE; replaces the Peripheral once approved *(proposal)* |
| | [Peripheral variant](pages/peripheral.md) | MP3_Board_Peripheral: no buttons, BrightSign over USB serial, AP-only Wi-Fi update, smallest board *(proposal)* |
| **Firmware** | [Firmware](pages/firmware.md) | IDE, environments, code layout and style, flashing, SD-card updates, build outputs |
| | [Firmware design](pages/firmware-design.md) | Features, architecture, use cases, state machines, class and sequence diagrams |
| | [Audio sources](pages/audio-sources.md) | With a BrightSign: play it there, upload to the card, or a pre-loaded card *(options, not built yet)* |
| | [DarkoMP3Board library](pages/darko-mp3-board-library.md) | The player logic, module by module |
| | [Required libraries](pages/required-libraries.md) | What PlatformIO installs for the build |
| | [Tests](pages/tests.md) | The unit tests and the full test run |
| | [TDD workflow](pages/tdd-workflow.md) | How features are built test-first |
| **Software** | [Required software](pages/required-software.md) | What a computer needs, and `setup.ps1` |
| | [Tools](pages/tools.md) | Every script in `software/tools/`: what it reads and writes |
| **Everything** | [All diagrams on one page](diagrams.html) | Every drawing at full size, for proofing (`python software/tools/export_html.py`; git-ignored) |

## Repository layout

```
README.md                 the front page: a pointer to this document
setup.ps1                 sets up a freshly cloned computer (see Required software)
hardware/
  [BOM] Combined ...csv   PCB and enclosure BOMs in one file (generated)
  enclosure/
    [BOM] Enclosure ...csv  everything off the PCB: enclosure, cables, buttons, speakers
    engineering/          drawings and artwork (the authored and dimensioned files)
    manufacturing/        STEP, STL, OpenSCAD and the overlay print file, for the printer
  mockup/                 paper sheets (PDF) at 1:1 for the 3D-printed mock-up
  pcb/
    [BOM] PCB ...csv      parts on the board
    design/               the Altium project: schematic, PCB, libraries, board outline
    manufacturing/        Gerbers, drill, BOM and pick-and-place, for the board house
firmware/                 the PlatformIO project (open this folder in VS Code)
  platformio.ini
  Darko_MP3_Firmware_Source/  ESP32 glue: SD, I2S, LEDs, SD-card update, main
  lib/DarkoMP3Board/      the player logic, unit-tested on the PC
  tests/                  the unit tests
  bin/                    build outputs: SD-card image and flash set (git-ignored)
software/
  tools/                  Python scripts: tests, formatting, drawings, documents
  githooks/               the pre-commit format check
  pyproject.toml          Black settings
docs/
  MASTER.md               this page
  pages/                  every document
  images/                 diagrams, schematics, renders, 3D models (STL)
```

Generated files are never edited by hand: [Tools](pages/tools.md) says which script writes each one. The PCB is designed in Altium; connector, LED, button and hole positions come from `software/tools/board_layout.py`, because the enclosure is built from the same numbers.

## Overview

### Board outline
[![Board outline: 100 x 75 mm with corner notches, four M3 holes, placement of all connectors](../hardware/pcb/design/board_outline.svg)](../hardware/pcb/design/board_outline.svg)

*Original: [board_outline.svg](../hardware/pcb/design/board_outline.svg), drawn by [make_board_outline.py](../software/tools/make_board_outline.py)*

### Enclosure
[![Enclosure 3D views](images/renders/enclosure_3d.svg)](images/renders/enclosure_3d.svg)

*Original: [enclosure_3d.svg](images/renders/enclosure_3d.svg), drawn by [make_enclosure.py](../software/tools/make_enclosure.py)*

A two-part PLA box, 106 × 81 × 24 mm. The ten button plugs go in from above through a solid connector block in the lid; the audio outputs, USB-C and microSD are reached through the walls. It has pinholes for BOOT and RESET, windows for the PWR and STATUS LEDs, and a silkscreened overlay. Details: [Enclosure](pages/enclosure.md).

### 3D models
Open these on GitHub to turn them in its 3D viewer:
- [darko_board.stl](images/models/darko_board.stl): the board, with a block for every part at least 1.5 mm tall (the rest is on the [mock-up](pages/mockup.md)'s board sticker)
- [darko_assembly_exploded.stl](images/models/darko_assembly_exploded.stl): the bottom tray, the board and the lid, exploded upward
- Print files for the two enclosure parts: [darko_enclosure_bottom.stl](../hardware/enclosure/manufacturing/darko_enclosure_bottom.stl), [darko_enclosure_top.stl](../hardware/enclosure/manufacturing/darko_enclosure_top.stl) (the top is flipped lid-down for printing)

All four are drawn by [make_enclosure.py](../software/tools/make_enclosure.py) from the same model as the STEP files.

### Schematic wiring
[![Schematic wiring for the custom PCB](images/schematics/schematic_wiring.svg)](images/schematics/schematic_wiring.svg)

*Original: [schematic_wiring.svg](images/schematics/schematic_wiring.svg), drawn by [make_wiring_diagrams.py](../software/tools/make_wiring_diagrams.py)*

The pin and net table is in [Hardware](pages/hardware.md#pin--net-map).

### Use cases
[![Use cases](images/diagrams/use_cases.svg)](images/diagrams/use_cases.svg)

*Original: [use_cases.svg](images/diagrams/use_cases.svg), drawn by [make_design_diagrams.py](../software/tools/make_design_diagrams.py)*
