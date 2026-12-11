# Darko MP3 Board: PCB (revision A)

The KiCad schematic and board for the Darko MP3 Board, generated from the design data, plus everything a fab
needs to build and assemble it. **Revision A is a first prototype: review it before ordering (checklist below).**

| File | What it is |
|---|---|
| `darko_mp3.kicad_pro` / `.kicad_sch` / `.kicad_pcb` | KiCad 10 project: schematic (one A2 sheet), routed 2-layer board |
| `fab/darko_mp3_gerbers.zip` | Gerbers + Excellon drill, ready to upload |
| `fab/bom_jlcpcb.csv` | Assembly BOM (Comment, Designator, Footprint, LCSC Part #, MPN) |
| `fab/cpl_jlcpcb.csv` | Pick-and-place (Designator, Mid X, Mid Y, Layer, Rotation) |
| `fab/darko_mp3_schematic.pdf` | Schematic for review |
| `fab/darko_mp3_layout.pdf`, `fab/board_top.svg`, `fab/board_bottom.svg` | Layout plots for review |
| `fab/darko_mp3_pcba.step` | 3D model of the assembled board (where KiCad has models) |

## How it's made

Nothing here is drawn by hand. Edit the sources and regenerate:

- [tools/pcb_design.py](../../tools/pcb_design.py): every part (symbol, footprint, value, MPN, LCSC number) and every net.
  It checks the button, I2S, SD and status-LED GPIOs against [src/config.h](../../src/config.h).
- [tools/board_layout.py](../../tools/board_layout.py): placement of the connectors, module and lid-facing parts (shared with the enclosure).
- [tools/make_schematic.py](../../tools/make_schematic.py): writes the schematic (each pin carries a net label).
- [tools/make_pcb.py](../../tools/make_pcb.py): outline, placement, rules, GND pours, antenna keep-out, autorouting
  (Freerouting), GND stitching, then DRC/ERC and the fab files ([tools/make_pcb_fab.py](../../tools/make_pcb_fab.py)).

Run with KiCad's Python (needs KiCad 10, Java 25 and Freerouting 2.6 in `%USERPROFILE%\tools\freerouting`):

```
"%LOCALAPPDATA%\Programs\KiCad\10.0\bin\python.exe" tools\make_pcb.py --route   # place + autoroute (~13 min)
"%LOCALAPPDATA%\Programs\KiCad\10.0\bin\python.exe" tools\make_pcb.py --fab     # DRC, ERC, Gerbers, BOM, CPL
```

`--reimport` rebuilds the board and re-imports the last routing session without routing again.

## Board

| | |
|---|---|
| Size | 100 × 75 mm, 8.5 mm corner notches, R1 corners, 4 × M3 plated holes |
| Stack-up | 2 layers, 1.6 mm FR-4, 1 oz copper; GND pour on both layers, stitched |
| Rules | 0.2 mm clearance, 0.25 mm signal tracks (0.15 mm necks at fine-pitch pins), 0.5–0.8 mm power tracks, 0.6/0.3 mm vias |
| Fab capability needed | 0.15 mm track/space, 0.2 mm drill (ESP32 thermal vias): JLCPCB / PCBWay standard |

## Ordering (JLCPCB, PCB + assembly)

1. Upload `fab/darko_mp3_gerbers.zip`. Choose 2 layers, 1.6 mm, HASL lead-free or ENIG, any mask colour, 5 boards.
2. Turn on **PCB Assembly**, top side, then upload `fab/bom_jlcpcb.csv` and `fab/cpl_jlcpcb.csv`.
3. Match parts. The `LCSC Part #` column is still blank: let the tool match by MPN, or search LCSC by MPN and fill
   `lcsc=` in `tools/pcb_design.py`, then rerun `--fab`. Generic passives match the "basic" library.
4. **Check every part's rotation in JLCPCB's placement preview** (pin 1 of U1, U2, U5, U6, U3, U4, the
   MOSFETs, LEDs and connectors): KiCad and JLCPCB don't always agree on zero rotation. Correct any in the tool.
5. Through-hole JST headers (J3, J4, J6, J7–J16) need THT assembly; or leave them off and hand-solder them.

## Review checklist before ordering

- [ ] Open `darko_mp3.kicad_pcb` in KiCad, run DRC (expect only silkscreen notes), look at every net in the 3D view.
- [ ] Antenna: the module footprint's 15 mm keep-out is trimmed so J5 (3.5 mm jack) sits about 5 mm from the
      antenna. Fine while the firmware uses no Wi-Fi/Bluetooth; revisit before adding either.
- [ ] Footprints against datasheets: USB4105-GF-A, Molex 104031-0811, SJ-3523-SMT, JST XH/PH, TS-1187A.
- [ ] MAX98357A SD_MODE: R9 and R31 are 1 MΩ to VBUS, so both speakers play (L+R)/2. For stereo, change
      them (datasheet SD_MODE table).
- [ ] USB-C: CC1/CC2 5.1 k pull-downs, D+/D− pairs through U4.
- [ ] Silkscreen: references are small (0.8 mm); fine for assembly, hard to read by eye.

## Altium

Altium Designer has a KiCad importer (File » Import Wizard), but check that your AD version accepts
KiCad 10 files. If it doesn't, order revision A from these files and port the design to Altium for revision B.
