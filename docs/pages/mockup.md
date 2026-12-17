# Darko MP3 Board: printed mock-up

A look-alike of the finished product: the 3D-printed enclosure with the 3D-printed board model inside, dressed with paper. Print the sheets below at 1:1, cut them out and glue them on (glue stick or spray mount, or print on sticker paper).

| What to 3D print | File |
|---|---|
| Bottom tray and top | [darko_enclosure_bottom.stl](../../hardware/enclosure/manufacturing/darko_enclosure_bottom.stl), [darko_enclosure_top.stl](../../hardware/enclosure/manufacturing/darko_enclosure_top.stl) (see [enclosure](enclosure.md#printing-pla)) |
| Board | [darko_board.stl](../images/models/darko_board.stl): the 100 × 75 × 1.6 mm board with a block for every part at least 1.5 mm tall: the connectors, the ESP32-S3 module and the BOOT/RESET switches |

## Paper sheets

All of them are in [hardware/mockup/](../../hardware/mockup/), US Letter (they fit A4 too). Print at **100 % / Actual size**, not "Fit to page": every page has a 50 mm bar to check with a ruler. Cut along the solid lines; everything **pink** is cut out.

| Sheet | What it is | How to use it |
|---|---|---|
| [darko_mockup_lid_overlay.pdf](../../hardware/mockup/darko_mockup_lid_overlay.pdf) | The lid overlay artwork ([silkscreen_overlay.svg](../../hardware/enclosure/manufacturing/silkscreen_overlay.svg)), two copies | Cut the outline, the ten pink button openings and the pink BOOT/RESET pinholes. Cut out the PWR/STATUS windows or leave them. Glue it into the recess on top of the lid. |
| [darko_mockup_board_sticker.pdf](../../hardware/mockup/darko_mockup_board_sticker.pdf) | Page 1, the board's top side: the traces, ground pours and vias, colour-coded by net group (key below the stickers), the exposed pads, white silkscreen, and every part the board model leaves out (resistors, capacitors, the small ICs, transistors and LEDs, in their real sizes and colours). Page 2, the bottom side (traces, pours, vias and the through-hole pins, mirrored as seen from below) and strips for the board's edges. Two copies of each. Page 3: J2 (microSD) underside detail. Pages 4–5: U1 top and bottom detail. Each has overlay cards and an enlarged view | Top: cut the outline and the pink holes and block windows, slide it down over the blocks and glue it on. Bottom: cut out, cut the pink holes, glue it under the board. Edges: cut the 1.6 mm strips and glue each round the edge it's named for (front, back, left, right, and the eight notch edges). |
| [darko_mockup_part_wraps.pdf](../../hardware/mockup/darko_mockup_part_wraps.pdf) | A coloured, labelled fold-around wrap for each of the 19 blocks: top view in the middle, a side on each edge, the mating face with its opening (USB-C, microSD slot, jack, JST contacts) drawn on | Cut the solid outline, fold on the dashed lines and glue it round the block. For a top label only, cut along the dashed lines instead. |
| [darko_mockup_hardware.pdf](../../hardware/mockup/darko_mockup_hardware.pdf) | Case screws (M3 × 18 socket head), board screws (M3 × 6 pan head), heat-set inserts, rubber feet and velcro strips at 1:1, with spares | Stick each one where the real part goes: the case screws in the corner counterbores underneath, the board screws on H1–H4, the feet in their recesses, the velcro between the keyholes. |
| [darko_mockup_all.pdf](../../hardware/mockup/darko_mockup_all.pdf) | All four in one file | |

## Copper colours

The traces, vias and pours on both board stickers are coloured by what they carry, so a circuit can be followed from part to part. The key is printed under the top stickers. The bottom sticker uses the same colours, and adds an x-ray of the top side:

- **Solid white outlines:** the big top-side parts (connectors, module, switches) above this side.
- **Dashed coloured lines:** where a trace vias up under one of those parts and runs on the top side under it, the dashed line follows it to the edge of the part (on the top sticker that copper is under a cut-out window).
- **Coloured squares:** where a trace ends on a pin, in the trace's colour. A through-hole pin is marked when a trace on either side ends on it, since the pin goes through the board.
- **Coloured circles:** vias, in the colour of their net.

On the top sticker, a pad that a trace ends on is filled in the trace's colour (through-hole pins too, whichever side the trace is on); every other exposed pad is shiny silver. The button switch (`BTNn`), button LED (`LEDn`, `LEDn gate`, `LEDn K`) and microSD (`SD …`) lines are easy to mix up, so their longer runs carry small name tags in the trace's colour, repeated along each net, on both stickers.

**J2 underside detail** (page 3 of the board-sticker PDF): under the microSD socket the SD lines bunch up in one colour, so this page shows that corner of the bottom side with every net in its own colour and labelled (dashed: on the top side). Cut out one of the two 1:1 overlay cards and lay it on the bottom sticker (white box over J2's outline, black line on the board edge, label tab past the edge); lift it off to see the sticker again. A 4× enlarged copy is there for reading.

**U1 top and bottom detail** (pages 4 and 5): U1 has about 35 nets round it, too many for leader lines, so each net there gets its own colour and a numbered marker on its trace, and a numbered key on the card names it (white: 3V3, grey: GND). The top card shows U1's pads in their net's colour and has a pink U1 window to cut out, so it drops over the U1 block; the bottom card goes over U1's white x-ray outline, with top-side traces dashed. Each page has two 1:1 cards and a 4× view.

A **board key** beside the stickers shows each piece: resistors, capacitors, the ferrite bead, LEDs, transistors and ICs, pads, through-hole pins, vias, trace ends, the ground pour, keep-out areas with no copper fill (bare board, e.g. the antenna end), cut-outs, and on the bottom page the x-ray outline and dashes.

| Colour | Group | Nets | Connects |
|---|---|---|---|
| Red | 5 VDC rail | `VBUS` | USB-C J1 → U4, LDO U3, amplifiers U2/U5, the button LEDs (header pin 3) |
| Orange | 3V3 rail | `+3V3` | LDO U3 → ESP32 U1, DAC U6, microSD J2, pull-ups |
| Blue | GND rail | `GND` | every part, and the pours on both sides |
| Cyan | Micro SD card | `SD_CS`, `SD_SCK`, `SD_MOSI`, `SD_MISO`, `SD_DAT1/2` | microSD J2 ↔ U1 (SPI), pull-ups R4-R8 |
| Magenta | Line out | `DAC_L/R`, `LINE_L/R`, DAC rails, `XSMT` | DAC U6 → R32/R33 → 3.5 mm jack J5 |
| Light pink | LGR | the `LINE_L/R` branch to J6 | the L G R header J6; where the jack and the header share a trace it's magenta with a light pink core |
| Green | SPK L | `SPKL±`, `SD_MODE_L` | amplifier U2 → J3 |
| Teal | SPK R | `SPKR±`, `SD_MODE_R` | amplifier U5 → J4 |
| White | Status LEDs | `PWR_LED`, `STATUS`, `STATUS_LED` | POWER: 3V3 → R10 → D1; STATUS: U1 → R35 → D2 |
| Grey | SW (Boot, Reset) | `BOOT`, `EN` | BOOT SW2 → U1; RESET SW3 → U1 EN (R3, C5) |
| Yellow | LED buttons: switch | `BTN1`-`BTN10` | U1 GPIO (3V3 pull-up) → header pin 1; the button closes it to pin 2, GND |
| Pale yellow | LED buttons: LED | `LEDn`, `LEDn_G`, `LEDn_K` | U1 → R11-R20 → MOSFET Q1-Q10; the drain is header pin 4 (LED −) |
| Lavender | Microcontroller | `USB_DP/DN`, `CC1/2`, `I2S_*` | ESP32-S3 U1: USB data via U4, CC to R1/R2, I2S to U6, U2, U5 |

A button port has two loops. **Switch:** U1 → yellow `BTNn` → header pin 1 → button → pin 2 → blue GND. **LED:** red 5 V → pin 3 → LED → pin 4 → MOSFET Qn → GND, with Qn switched by the pale-yellow line from U1.

The groups are `NET_GROUPS` in [make_mockup_prints.py](../../software/tools/make_mockup_prints.py); `LINE_L`/`LINE_R` are split between Line out and LGR by following the route from R32/R33 to each connector.

## How it's made

[make_mockup_prints.py](../../software/tools/make_mockup_prints.py) draws every page as SVG in millimetres and prints it to PDF with headless Chrome (or Edge), then measures the scale bar in each PDF. The positions come from the same sources as everything else: [board_layout.py](../../software/tools/board_layout.py) for the board, the blocks and the enclosure, and [pcb_design.py](../../software/tools/pcb_design.py) for the small parts (the PCB seed; Altium is the master, so a part moved there shows in its old place until the seed is updated). Which parts are blocks and which are printed is set by `MODEL_MIN_HEIGHT` in `board_layout.py`. The traces, pours, vias and pads come from the routed rev A board, `hardware/pcb/darko_mp3.kicad_pcb` at commit 2d0ecdc, read from git history (Altium was seeded from it; touch-ups made in Altium since don't show until the script reads the Altium output instead).

```powershell
python software/tools/make_enclosure.py       # first, if the board layout or the overlay changed (writes the STLs and the overlay)
python software/tools/make_mockup_prints.py   # the PDFs (needs: pip install pymupdf, and Chrome or Edge)
```
