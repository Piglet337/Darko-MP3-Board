# Handoff: Darko MP3 Board

Context for continuing this project in a new Claude Code session (work account). Written 2026-12-14.
Paste the prompt at the end into the new session.

## Where things are

- **Repo:** `C:\Users\ebanning\git\Darko_MP3_Board`, branch `firmware-objects-errors-hardware`. The working
  tree is clean. **No remote is set up and nothing has been pushed.**
- **Git identity:** Ethan Banning / ethan.banning@darkoinc.com (already in git config).
- **GitHub account for any push:** `Ethan-B-Darko`.
- **Commits on the branch**, newest first:

| Commit | What |
|---|---|
| `2d0ecdc` | KiCad schematic, routed PCB and fab outputs (rev A) |
| `5c4c122` | Board layout and overlay rework; engineering package (BOMs, connections, specs) |
| `dba4339` | `.gitattributes` to pin line endings |
| `7d85326` | 3D-printed enclosure, status LEDs, shared board layout |
| `01761af` | Player objects, error system, 10 button ports, 4 audio outputs |

## The project

- **What it is:** an ESP32-S3 WAV player (Darko is the company). It plays WAVs from a microSD card (16 GB)
  through 10 LED button ports and 4 audio outputs: 2 MAX98357A speaker amps and a PCM5102A line out
  (3.5 mm jack + header). It has a serial console, error codes, and firmware update from the SD card.
- **Firmware:** PlatformIO / Arduino-ESP32, in `src/` and `lib/DarkoMP3Board/`. Pins live in `src/config.h`.
- **Firmware design:** `docs/DESIGN.md`.
- **Hardware:** `hardware/` (Altium notes and the BOM), `hardware/engineering/enclosure/` (PLA box, overlay),
  `hardware/engineering/` (BOMs, connections, specs), `hardware/pcb/` (KiCad project and fab files).

## Conventions

- **Tests:** `python tools/run_tests.py` runs the format check, the enclosure fit check, 199 unit tests in two
  code styles, and the esp32s3 + darko_pcb builds. Everything passed at `2d0ecdc`.
- **Formatting:** `python tools/format_code.py` (clang-format, and Black at line length 120).
- **Commits:** only when asked. End messages with the co-author line. Don't push unless asked.
- **Generated files:** everything generated comes from scripts, so never hand-edit outputs:

| Change | Edit | Then run |
|---|---|---|
| Placement | `tools/board_layout.py` | `make_board_outline.py`, `make_enclosure.py`, `make_engineering.py`, `export_html.py` |
| Circuit | `tools/pcb_design.py` | `make_pcb.py` (see below) |
| Overlay labels/logo | `tools/enclosure_drawings.py` | `make_enclosure.py` |

## PCB (rev A): state and how to rebuild

Rev A is generated and committed. DRC shows 0 violations and 0 unrouted connections, the schematic/PCB
parity check is clean, and ERC shows 0 errors. **Not ordered yet.** Ordering steps and the review checklist
are in `hardware/pcb/README.md`.

Toolchain, installed per-user on this PC:

| Tool | Location |
|---|---|
| KiCad 10.0.8 | `%LOCALAPPDATA%\Programs\KiCad\10.0` |
| Java 21 and Java 25 (Eclipse Temurin) | `C:\Program Files\Eclipse Adoptium\` (Freerouting needs 25) |
| Freerouting 2.6.0 | `%USERPROFILE%\tools\freerouting\freerouting-2.6.0.jar` |

Run with KiCad's Python:

```
"%LOCALAPPDATA%\Programs\KiCad\10.0\bin\python.exe" tools\make_pcb.py --route     # place + autoroute, ~13 min
"%LOCALAPPDATA%\Programs\KiCad\10.0\bin\python.exe" tools\make_pcb.py --fab       # DRC/ERC, Gerbers, BOM, CPL
"%LOCALAPPDATA%\Programs\KiCad\10.0\bin\python.exe" tools\make_pcb.py --reimport  # rebuild from last .ses, no re-route
```

The fab files are in `hardware/pcb/fab/`:
- `darko_mp3_gerbers.zip`
- `bom_jlcpcb.csv` and `cpl_jlcpcb.csv` (board coordinates, origin at the bottom-left)
- review files: the schematic and layout PDFs, SVG renders, and a STEP model

### Open items before ordering

1. **LCSC part numbers are blank.** An automated LCSC/JLCPCB search was blocked. Match by MPN in JLCPCB's BOM
   tool, or fill in `lcsc=` in `tools/pcb_design.py` and rerun `--fab`. The BOM comment is the bare value
   (for example "10u"), so take ratings from `hardware/pcb/Darko_MP3_Board_PCB_BOM.csv`.
2. **Check every part's rotation** in JLCPCB's placement preview.
3. **Antenna keep-out:** the ESP32 footprint's 15 mm keep-out is trimmed so J5 (the 3.5 mm jack) sits about
   5 mm from the antenna. That's acceptable only because the firmware uses no Wi-Fi or Bluetooth.
4. **Speaker channels:** R9/R31 are 1 MΩ, so both speakers play mono (L+R)/2. Use other values for stereo.
5. **Human review:** nobody has reviewed the layout yet, and footprints haven't been checked against
   datasheets (USB4105, Molex 104031, SJ-3523-SMT, JST XH/PH, TS-1187A).
6. **Altium import is untested.** It's unknown whether AD25 accepts KiCad 10 files.

## Other placeholders

- **Overlay logo:** put the official Darko logo SVG at `hardware/engineering/enclosure/artwork/darko_logo.svg`, then
  rerun `make_enclosure.py`.
- **Overlay part number and date:** `PART_NUMBER` (`20-3000-####_V#_#`) and `MFG_DATE` (`MFGDT: MM-YYYY`)
  in `tools/enclosure_drawings.py`. The engineering package uses `PART_NUMBER` in `tools/make_engineering.py`.

## Next

The user's plan: order the PCB (after the review above), then **switch back to firmware/software work**
while the boards ship.

## Prompt for the new session

```
Continue the Darko MP3 Board project in C:\Users\ebanning\git\Darko_MP3_Board (branch
firmware-objects-errors-hardware). Read HANDOFF.md first: it has the current state, conventions,
toolchain and open items. The rev A PCB is generated and committed but not ordered. Next I want to
[order the PCB / work on the firmware].
```
