# Darko MP3 Board: Altium project

From rev B on, **the Altium project is the master copy of the board.** The rev A KiCad files (in git history at commit 2d0ecdc) and
the scripts that wrote them (`software/tools/pcb_design.py`, `software/tools/make_pcb.py`) are frozen: they seed the import once.

Connector, LED and button positions must stay where `software/tools/board_layout.py` puts them, because the enclosure
cutouts come from the same file. If one has to move, change `board_layout.py` to match and rerun
`make_board_outline.py`, `make_enclosure.py`, `make_engineering.py` and `export_html.py`.

The project is in [hardware/pcb/design/](../../hardware/pcb/design/); the files for the board house go in
[hardware/pcb/manufacturing/](../../hardware/pcb/manufacturing/) (see [Manufacturing files](#manufacturing-files-hardwarepcbmanufacturing)).
Local layout notes (git-ignored): `hardware/pcb/design/PCB_CONTROLS.md`.

## The import package: `import/` (generated, not committed)

Written by `python software/tools/make_altium_import.py`, which also checks it with KiCad's `kicad-cli`. Altium Designer 25
imports KiCad 8 syntax. The rev A board is KiCad 10, so the script rewrites it.

| File | What | In the compiled design |
|---|---|---|
| `darko_mp3.kicad_pro` / `darko_mp3.kicad_sch` | **Master C**: one sheet symbol per group. This is the top sheet. The lines between the blocks show which nets join which groups; they are drawings, not wires. Each block lists its nets inside its edge. | yes |
| `Power`, `MCU`, `MicroSD`, `LineOut`, `Speakers`, `ButtonPorts`, `MountingHoles` `.kicad_sch` | One page per group. Parts on the page are wired; nets that leave the page end in a port that connects **by name** to the same port on the other pages. GND, +3V3 and VBUS use power ports. | yes |
| `darko_mp3.kicad_pcb` | The routed rev A board in KiCad 8 syntax: KiCad 8 layer numbers (only F.Cu and B.Cu are copper), a numbered net table, net names without KiCad's `/` prefix, and footprints linked to the group sheets. The GND pours take the exact board outline and carry no fill, so Altium pours them fresh. | yes |
| `docs/Master_A.kicad_sch` | All groups on one page: wired inside each group, net labels between groups | documentation (compile mask) |
| `docs/Master_B.kicad_sch` | All groups on one page, a net label on every pin | documentation (compile mask) |

Every part shows a **Friendly Name** parameter (for example "Micro SD card mount"), its designator (J2) and its
value or model (104031-0811). The friendly name is also in Description. Local nets carry net labels with their
names (CC1, EN, AVDD and so on), so Altium doesn't auto-name them.

The script's checks: the netlist of each schematic must equal `pcb_design.nets()`, and a DRC with schematic parity on
the PCB (after refilling the pours) must show 0 unconnected pads and nothing new beyond rev A's silkscreen warnings.

The wires are machine-drawn: electrically right, not pretty. Tidy them in Altium. One net the router couldn't wire,
XSMT on the Line out page (U6 pin 17 to R34), is joined by two XSMT net labels instead.

**Why there are no sheet entries:** AD25's KiCad importer stacks every sheet entry at the top of its sheet symbol,
which joins them all into one net. So the pages connect through their ports by name (Global net scope), and Master C
only draws the connections. Every local net name in the design is unique, so Global scope can't merge two nets by
accident.

## Importing into Altium Designer 25

1. Close any earlier import of this project in Altium and delete its files (`hardware\pcb\design`, all but `board_outline.*` and `connections.csv`), so
   the old sheet entries don't come back.
2. **File » Import Wizard » KiCad Design Files**. Add `hardware\pcb\import\darko_mp3.kicad_pro` and set the output
   folder to `hardware\pcb\design`. This brings in Master C, the seven group sheets and the PCB. The wizard
   puts them in an `Imported darko_mp3` subfolder: move its contents up into `hardware\pcb\design`.
3. **Project » Project Options » Options**: set **Net Identifier Scope** to **Global (Netlabels and ports global)**.
4. **Footprint library:** open `darko_mp3.PcbDoc`, run **Design » Make PCB Library**, save it as `darko_mp3.PcbLib` in
   the project folder and add it to the project. Without it, parts whose footprints aren't in an installed library
   (U2–U6) report *Footprint … cannot be found*.
5. **Project » Validate PCB Project**. Expect no errors. Warnings you can ignore: *Cross References are incomplete*
   (sheet numbering) and floating net labels on Master A/B once they're masked.
6. **Board shape:** the KiCad edge (`Edge.Cuts`) arrives as lines and arcs on a mechanical layer, while the board
   shape stays Altium's default rectangle. First check the Layers panel (`L`): **Signal Layers** must list only
   F.Cu and B.Cu, with silk, mask and paste under the component layer pairs. If F.Mask, F.SilkS or Edge.Cuts show
   up as signal layers, the import is from an older package: regenerate it and import again. In the PCB:
   1. Press `L` and find the layer the edge landed on (named Edge.Cuts or Mechanical 1). Make it the current layer,
      then **Shift + S** to show only that layer.
   2. Box-select the whole outline: 12 lines and 12 corner/notch arcs.
   3. **Design » Board Shape » Define Board Shape from Selected Objects** (`D, S, D`). The board is 100 × 75 mm.
   4. **Tools » Polygon Pours » Repour All** (`T, G, A`) to refill the GND pours.
7. **Rules** (`D, R`). Check them against rev A and set any that didn't come across:

   | Rule | Value |
   |---|---|
   | Clearance | 0.2 mm (fab minimum 0.15 mm) |
   | Width, default (Altium's own rule is 0.254 mm for min, preferred and max: change it) | min 0.15, preferred 0.25, max 1.0 mm |
   | Width, `InNet('GND')`, `InNet('+3V3')` | 0.5 mm |
   | Width, speaker nets `SPKL+`, `SPKL-`, `SPKR+`, `SPKR-` | 0.6 mm |
   | Width, `InNet('VBUS')` | 0.8 mm |
   | Via style | 0.6 mm / 0.3 mm hole by default; 0.8 / 0.4 on the wide nets |
   | Board-edge clearance | 0.3 mm |
   | Hole size, maximum (Altium's default is 2.54 mm; the M3 holes are 3.2 mm) | 3.5 mm |

8. **Design » Update PCB Document** should list only parameter changes (Friendly Name, Description). If it wants
   to add or remove components or move pads to other nets, stop: the link between sheets and footprints is off.
9. **Tools » Design Rule Check** (`T, D`). The DRC stops at 500 violations, so fix rule values first. Two fixes
   on the board itself, both done on 2026-12-14:
   - Move the GND via next to J1's shield slot from (56.539, 49.7) to (56.70, 49.60): it was 0.17 mm from the slot's
     drill, under the 0.254 mm hole-to-hole minimum. KiCad's check missed it.
   - 24 silkscreen lines of U1 (antenna end), J5, J6, J3 and J4 cross the top edge because those parts overhang it
     by design. They're waived in the PCB Rules and Violations panel (the fab clips silk at the edge); trimming the
     footprints in darko_mp3.PcbLib is the tidier fix. Drag the designators H3, H4, J2 and J5 inside the outline.

   Result: 0 warnings, 0 rule violations, 24 waived.
10. **Documentation masters:** run the Import Wizard again on `docs\Master_A.kicad_sch` and `docs\Master_B.kicad_sch`
   with the same output folder, then right-click the project → **Add Existing to Project**. On each one, use
   **Place » Directives » Compile Mask** and drag it over the whole sheet so it never compiles. If Validate
   then reports *Multiple Top-Level Documents*, set that check to **No Report** under **Project Options » Error
   Reporting**.
11. Save the project and commit `hardware\pcb\design` (the History, Previews and Project Outputs folders are
   git-ignored).

## Images for the docs (`docs/images/schematics/`, `docs/images/renders/`)

`docs/images/` holds every drawing the docs use. The schematic and layout images come from Altium, so export them
again after each layout change. Use these file names, so the links in the docs keep working:

| File | What | How (in Altium) |
|---|---|---|
| `schematic.pdf` | Every schematic sheet: Master C, then the group pages | **File » Smart PDF** → current project → tick the SchDocs only → output to `docs\images\schematics\schematic.pdf`. Leave *Open PDF* and *Save settings* unticked. |
| `layout.pdf` | Assembly drawings: top and bottom copper, silkscreen and the outline | **File » Smart PDF** → tick `darko_mp3.PcbDoc` only → on the PCB Printout page keep *Top LayerAssembly Drawing* and *Bottom LayerAssembly Drawing* (or add one printout per copper layer) → `docs\images\schematics\layout.pdf` |
| `renders\board_top.png`, `renders\board_bottom.png` | 2D view of each side | In the PcbDoc, `L`: show the top (or bottom) copper, silk and mask and the outline. Press `Z, A` to fit, then **File » Export » PNG** (or a screenshot cropped to the board) |
| `renders\board_3d_top.png`, `renders\board_3d_bottom.png` | 3D render of each side | Press `3`, then `0` for the top view. `V, B` flips to the bottom. **File » Export » PNG** |

Then link them where the docs need them, for example the board section of [MASTER.md](../MASTER.md).

## Manufacturing files (`hardware/pcb/manufacturing/`)

Everything the board house (JLCPCB) needs, generated from the Altium project. Regenerate after every layout change
and commit them with it, so the files in the repository always match the PcbDoc.

1. **File » New » Output Job File**, save it as `hardware\pcb\design\darko_mp3.OutJob` and add it to the project.
2. Add the outputs: **Fabrication Outputs » Gerber Files** (RS-274X, 4:4 mm, every used layer and the board
   outline), **NC Drill Files** (Excellon, plated and non-plated separate), **Assembly Outputs » Generates pick and
   place files** (CSV, mm) and **Report Outputs » Bill of Materials** (CSV).
3. Set the output container's folder to `hardware\pcb\manufacturing` (Release Managed off), then **Generate Content**.
4. Zip the Gerber and drill files as `darko_mp3_gerbers.zip` in the same folder: that is the file JLCPCB takes.
   The BOM and pick-and-place files go with it for assembly, once the LCSC part numbers are filled in.

## Open items carried over from rev A

Still open: LCSC part numbers, rotations in JLCPCB's preview, the trimmed antenna keep-out near J5, the mono
speaker resistors (R9/R31) and a datasheet check of the connector footprints. Nothing is ordered yet.
