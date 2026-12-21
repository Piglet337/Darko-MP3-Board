# Darko MP3 Board: tools

The Python scripts in [software/tools/](../../software/tools/). Run them from the repository root (`python software/tools/<script>.py`). What they need to run is in [required software](required-software.md).

Generated files are never edited by hand: change the source (usually `board_layout.py`, a BOM or `config.h`) and rerun the script.

## Build and test

| Script | What it does |
|---|---|
| [run_tests.py](../../software/tools/run_tests.py) | The full test run: the format check and the enclosure fit check, then the unit tests and the three ESP32 builds (`esp32s3`, `darko_pcb`, `darko_peripheral`), in the standard style and again in house style on a formatted copy. `--quick` skips the builds. See [tests](tests.md). |
| [format_code.py](../../software/tools/format_code.py) | Formats the C/C++ (clang-format with `firmware/.clang-format`) and the Python (Black). `--check` only reports; `--style house` applies the optional house style ([house-style.clang-format](../../software/tools/house-style.clang-format)). The pre-commit hook runs `--check`. |
| [copy_firmware.py](../../software/tools/copy_firmware.py) | PlatformIO post-build step (`extra_scripts` in `firmware/platformio.ini`): writes `firmware/bin/firmware.bin` for the SD card and `firmware/bin/<env>/` (bootloader, partitions, app and `flash.txt`) for flashing a blank board. |

## Drawings and documents

| Script | Writes |
|---|---|
| [board_layout.py](../../software/tools/board_layout.py) | Nothing: the one place that says where every connector, LED, button and hole is. The PCB, the enclosure and the drawings all read it. |
| [make_board_outline.py](../../software/tools/make_board_outline.py) | `hardware/pcb/design/board_outline.dxf` (for Altium) and `board_outline.svg` (dimensioned, with the placement). |
| [make_enclosure.py](../../software/tools/make_enclosure.py) | The enclosure: `hardware/enclosure/manufacturing/` (STEP, STL, OpenSCAD, overlay print file), `hardware/enclosure/engineering/drawings/`, `docs/images/renders/` and `docs/images/models/` (board and exploded-assembly STLs). `--check` runs only the fit checks. Needs CadQuery. |
| [make_mockup_prints.py](../../software/tools/make_mockup_prints.py) | `hardware/mockup/*.pdf`: the [mock-up](mockup.md) sheets at 1:1 (lid overlay, board sticker, part wraps, hardware). Needs PyMuPDF and Chrome or Edge. |
| [enclosure_drawings.py](../../software/tools/enclosure_drawings.py) | Called by `make_enclosure.py`: the dimensioned drawings, 3D views and the silkscreen overlay. |
| [make_wiring_diagrams.py](../../software/tools/make_wiring_diagrams.py) | `docs/images/schematics/`: the PCB pin and net map, and the breadboard wiring. |
| [make_design_diagrams.py](../../software/tools/make_design_diagrams.py) | `docs/images/diagrams/`: architecture, use cases, state machines, class and sequence diagrams. |
| [make_engineering.py](../../software/tools/make_engineering.py) | `docs/pages/` [bom](bom.md), [connections](connections.md), [specifications](specifications.md), [engineering](engineering.md); the combined BOM; `hardware/pcb/design/connections.csv`; the interconnect diagram. |
| [export_html.py](../../software/tools/export_html.py) | An `.html` copy next to every `.md` (git-ignored), and `docs/diagrams.html` with every drawing on one page for proofing. |
| [svgkit.py](../../software/tools/svgkit.py) | Nothing: the small SVG writer the drawing scripts share. |

After changing the board layout, refresh everything in this order:

```powershell
python software/tools/make_board_outline.py
python software/tools/make_enclosure.py
python software/tools/make_mockup_prints.py
python software/tools/make_wiring_diagrams.py
python software/tools/make_engineering.py
python software/tools/export_html.py
```

## Frozen rev A scripts (KiCad)

Altium is the master copy of the PCB from rev B on (see [pcb](pcb.md)). These scripts made the rev A KiCad board and seeded the Altium import once. They're kept for reference and need KiCad 10 and the rev A files from commit 2d0ecdc in `hardware/pcb/kicad/`.

| Script | What it did |
|---|---|
| [pcb_design.py](../../software/tools/pcb_design.py) | The circuit as data: every part and every net. |
| [make_schematic.py](../../software/tools/make_schematic.py), [make_pcb.py](../../software/tools/make_pcb.py) | The KiCad schematic and PCB. |
| [make_pcb_fab.py](../../software/tools/make_pcb_fab.py) | DRC/ERC, Gerbers, drill, BOM and pick-and-place for JLCPCB. |
| [make_altium_import.py](../../software/tools/make_altium_import.py) | The Altium import package (`hardware/pcb/import/`). |
