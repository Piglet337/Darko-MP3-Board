# Darko MP3 Board: printed mock-up

A look-alike of the finished product: the 3D-printed enclosure with the 3D-printed board model inside, dressed with paper. Print the sheets below at 1:1, cut them out and glue them on (glue stick or spray mount, or print on sticker paper).

| What to 3D print | File |
|---|---|
| Bottom tray and top | [darko_enclosure_bottom.stl](../../hardware/enclosure/manufacturing/darko_enclosure_bottom.stl), [darko_enclosure_top.stl](../../hardware/enclosure/manufacturing/darko_enclosure_top.stl) (see [enclosure](enclosure.md#printing-pla)) |
| Board | [darko_board.stl](../images/models/darko_board.stl): the 100 × 75 × 1.6 mm board with a block for every part at least 1.5 mm tall: the connectors, the ESP32-S3 module and the BOOT/RESET switches |

## Paper sheets

All of them are in [hardware/mockup/](../../hardware/mockup/), US Letter (they fit A4 too). Print at **100 % / Actual size**, not "Fit to page": every page has a 50 mm bar to check with a ruler.

| Sheet | What it is | How to use it |
|---|---|---|
| [darko_mockup_lid_overlay.pdf](../../hardware/mockup/darko_mockup_lid_overlay.pdf) | The lid overlay artwork ([silkscreen_overlay.svg](../../hardware/enclosure/manufacturing/silkscreen_overlay.svg)), two copies | Cut the outline and the ten button openings (thin red lines). Cut out the PWR/STATUS windows or leave them. Glue it into the recess on top of the lid. |
| [darko_mockup_board_sticker.pdf](../../hardware/mockup/darko_mockup_board_sticker.pdf) | The board's top side: green solder mask, white silkscreen, mounting-hole pads, and every part the board model leaves out (resistors, capacitors, the small ICs, transistors and LEDs, in their real sizes and colours); two copies | Cut the outline, the four holes and the hatched windows, slide it down over the blocks and glue it to the board. |
| [darko_mockup_part_wraps.pdf](../../hardware/mockup/darko_mockup_part_wraps.pdf) | A coloured, labelled fold-around wrap for each of the 19 blocks: top view in the middle, a side on each edge, the mating face with its opening (USB-C, microSD slot, jack, JST contacts) drawn on | Cut the solid outline, fold on the dashed lines and glue it round the block. For a top label only, cut along the dashed lines instead. |
| [darko_mockup_hardware.pdf](../../hardware/mockup/darko_mockup_hardware.pdf) | Case screws (M3 × 18 socket head), board screws (M3 × 6 pan head), heat-set inserts, rubber feet and velcro strips at 1:1, with spares | Stick each one where the real part goes: the case screws in the corner counterbores underneath, the board screws on H1–H4, the feet in their recesses, the velcro between the keyholes. |
| [darko_mockup_all.pdf](../../hardware/mockup/darko_mockup_all.pdf) | All four in one file | |

## How it's made

[make_mockup_prints.py](../../software/tools/make_mockup_prints.py) draws every page as SVG in millimetres and prints it to PDF with headless Chrome (or Edge), then measures the scale bar in each PDF. The positions come from the same sources as everything else: [board_layout.py](../../software/tools/board_layout.py) for the board, the blocks and the enclosure, and [pcb_design.py](../../software/tools/pcb_design.py) for the small parts (the PCB seed; Altium is the master, so a part moved there shows in its old place until the seed is updated). Which parts are blocks and which are printed is set by `MODEL_MIN_HEIGHT` in `board_layout.py`.

```powershell
python software/tools/make_enclosure.py       # first, if the board layout or the overlay changed (writes the STLs and the overlay)
python software/tools/make_mockup_prints.py   # the PDFs (needs: pip install pymupdf, and Chrome or Edge)
```
