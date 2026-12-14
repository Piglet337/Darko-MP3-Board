"""Engineering package: electrical and mechanical BOMs, connections table, specifications and the
interconnect diagram, generated from the design sources so they always agree with them.

Sources: the PCB and enclosure BOMs (parts), software/tools/board_layout.py (placement), software/tools/make_enclosure.py (enclosure),
the pin map below (kept in step with docs/pages/hardware.md and firmware/Darko_MP3_Firmware_Source/config.h).

Writes docs/pages/{bom,connections,specifications,engineering}.md, the combined BOM, hardware/pcb/design/connections.csv
and docs/images/diagrams/interconnect.svg.
Run:  python software/tools/make_engineering.py            (mass of the printed parts needs: pip install cadquery)
"""

import csv
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import board_layout as L  # noqa: E402
import make_enclosure as E  # noqa: E402
from svgkit import INK, MUTED, Svg  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "docs" / "pages"  # the generated pages
IMG = ROOT / "docs" / "images" / "diagrams"
CONNECTIONS_CSV = ROOT / "hardware" / "pcb" / "design" / "connections.csv"
PCB_BOM = ROOT / "hardware" / "pcb" / "[BOM] PCB - Darko MP3 Board.csv"  # parts on the board
ENCLOSURE_BOM = (
    ROOT / "hardware" / "enclosure" / "[BOM] Enclosure - Darko MP3 Board.csv"
)  # everything else: cables, buttons, speakers, enclosure
COMBINED_BOM = (
    ROOT / "hardware" / "[BOM] Combined PCB + Enclosure - Darko MP3 Board.csv"
)  # generated: the two above in one file

REVISION = "A (preliminary)"
PART_NUMBER = "20-3000-####"  # placeholder until assigned (see the overlay's PART_NUMBER)
PLA_DENSITY = 1.24  # g/cm^3
MECHANICAL = ("ENC", "OVL", "LP", "INS", "SCR", "FT")
OFF_BOARD = ("LS", "P1-P10", "BTN")

# ---- Pin map (from docs/pages/hardware.md and firmware/Darko_MP3_Firmware_Source/config.h) --------------------------------------------

# Button ports: (port, connector, switch GPIO, LED GPIO, MOSFET, label, press action, hold action)
PORTS = [
    (1, "J7", 7, 15, "Q1", "PLAY", "restart", "stop"),
    (2, "J8", 16, 17, "Q2", "PAUSE", "play / pause", "stop"),
    (3, "J9", 18, 8, "Q3", "NEXT", "next track", "-"),
    (4, "J10", 9, 14, "Q4", "PREV", "previous track", "-"),
    (5, "J11", 21, 47, "Q5", "FWD", "skip forward", "-"),
    (6, "J12", 39, 40, "Q6", "BACK", "skip back", "-"),
    (7, "J13", 41, 42, "Q7", "VOL+", "volume up", "-"),
    (8, "J14", 1, 2, "Q8", "VOL−", "volume down", "-"),
    (9, "J15", 38, 48, "Q9", "RAND", "random track", "-"),
    (10, "J16", 44, 43, "Q10", "STOP", "stop", "-"),
]


def connections():
    """Every pin of every connector: (ref, connector, pin, signal, net, direction, connects to, notes)."""
    rows = []
    usb = [
        (
            "A4, A9, B4, B9",
            "VBUS",
            "VBUS",
            "power in",
            "U3 LDO in, U2/U5 VDD, button LED+",
            "5 V from the USB-C supply",
        ),
        ("A1, A12, B1, B12, shell", "GND", "GND", "-", "GND plane", ""),
        ("A5", "CC1", "CC1", "-", "R1 5.1 k to GND", "Sink (Rd): the source turns on 5 V"),
        ("B5", "CC2", "CC2", "-", "R2 5.1 k to GND", ""),
        ("A6, B6", "D+", "USB_DP", "bidir", "U4 ESD → U1 GPIO20", "USB 2.0 full speed: console, upload"),
        ("A7, B7", "D−", "USB_DN", "bidir", "U4 ESD → U1 GPIO19", "90 Ω differential, short"),
        ("A8, B8", "SBU1, SBU2", "-", "-", "not connected", ""),
    ]
    for pin, sig, net, d, to, note in usb:
        rows.append(("J1", "USB-C", pin, sig, net, d, to, note))
    sd = [
        ("1", "DAT2", "SD_DAT2", "-", "R6 10 k to 3V3", "unused, pulled up"),
        ("2", "CD/DAT3", "SD_CS", "in", "U1 GPIO10, R8 10 k to 3V3", "SPI chip select"),
        ("3", "CMD", "SD_MOSI", "in", "U1 GPIO11, R4 10 k to 3V3", "SPI data in"),
        ("4", "VDD", "3V3", "power", "3V3, C8 10 µF + C9 100 nF", ""),
        ("5", "CLK", "SD_SCK", "in", "U1 GPIO12", "SPI clock"),
        ("6", "VSS", "GND", "-", "GND", ""),
        ("7", "DAT0", "SD_MISO", "out", "U1 GPIO13, R5 10 k to 3V3", "SPI data out"),
        ("8", "DAT1", "SD_DAT1", "-", "R7 10 k to 3V3", "unused, pulled up"),
    ]
    for pin, sig, net, d, to, note in sd:
        rows.append(("J2", "microSD", pin, sig, net, d, to, note))
    for ref, amp, side in (("J3", "U2", "left / mono"), ("J4", "U5", "right / mono")):
        rows.append((ref, f"SPK {side.split()[0][0].upper()}", "1", "SPK+", f"{ref}_P", "out", f"{amp} OUTP", side))
        rows.append(
            (ref, f"SPK {side.split()[0][0].upper()}", "2", "SPK−", f"{ref}_N", "out", f"{amp} OUTN", "BTL: not GND")
        )
    for pin, sig, net, to in (
        ("Tip", "L", "LINE_L", "U6 OUTL via R32 470 Ω / C19 2.2 nF"),
        ("Ring", "R", "LINE_R", "U6 OUTR via R33 470 Ω / C20 2.2 nF"),
        ("Sleeve", "GND", "GND", "GND"),
    ):
        rows.append(("J5", "LINE OUT (3.5 mm)", pin, sig, net, "out" if sig != "GND" else "-", to, "line level"))
    for pin, sig, net, to in (
        ("1", "L", "LINE_L", "same as J5 tip"),
        ("2", "GND", "GND", "GND"),
        ("3", "R", "LINE_R", "same as J5 ring"),
    ):
        rows.append(("J6", "L G R", pin, sig, net, "out" if sig != "GND" else "-", to, "line level"))
    for port, ref, sw, led, q, label, _, _ in PORTS:
        name = f"button {port}"
        rows += [
            (ref, name, "1", "SW", f"BTN{port}", "in", f"U1 GPIO{sw} (internal pull-up)", "switch closes to GND"),
            (ref, name, "2", "GND", "GND", "-", "GND", ""),
            (ref, name, "3", "LED+", "VBUS", "power", "VBUS (5 V)", "LED supply"),
            (ref, name, "4", "LED−", f"LED{port}_K", "out", f"{q} drain (gate: U1 GPIO{led})", "low-side switched"),
        ]
    return rows


# Cables and mating parts outside the board
HARNESS = [
    (
        "J1",
        "USB-C cable to a 5 V USB-C supply",
        "USB-C plug",
        "Supply ≥ 5 V / 2 A (3 A for both amplifiers at full " "power with every button LED on)",
        "Also the serial console and firmware upload from a PC",
    ),
    ("J2", "microSD card", "microSDHC, FAT32, up to 32 GB (16 GB tested size)", "-", "Push-push socket"),
    (
        "J3, J4",
        "Speaker lead, 2 wires",
        "JST PHR-2 housing + SPH-002T-P0.5S crimps",
        "22–26 AWG, twisted pair",
        "Passive speaker 4–8 Ω, ≥ 2 W",
    ),
    ("J5", "3.5 mm stereo (TRS) cable", "3.5 mm TRS plug", "Shielded", "Powered speakers, amplifier or mixer"),
    ("J6", "Line-out lead, 3 wires", "JST XHP-3 housing + SXH-001T-P0.6 crimps", "24–28 AWG, shielded pair", ""),
    (
        "J7–J16",
        "Button lead, 4 wires, > 1 ft",
        "JST XHP-4 housing + SXH-001T-P0.6 crimps",
        "22–28 AWG",
        "LED push button, 5 V LED with built-in resistor",
    ),
]

# ---- BOMs -----------------------------------------------------------------------------------------


def read_bom():
    rows = []
    for path in (PCB_BOM, ENCLOSURE_BOM):
        with path.open(encoding="utf-8", newline="") as f:
            rows += list(csv.DictReader(f))
    return rows


def is_mechanical(row):
    return row["Designator"].startswith(MECHANICAL)


def printed_mass():
    """Mass of the two printed parts in grams (solid PLA), or None without CadQuery."""
    try:
        bottom, top = E.to_cq(E.bottom_model()), E.to_cq(E.top_model())
    except Exception:  # noqa: BLE001 - CadQuery missing or failing: leave the column blank
        return None
    return {"ENC1": bottom.Volume() / 1000 * PLA_DENSITY, "ENC2": top.Volume() / 1000 * PLA_DENSITY}


def electrical_bom(rows):
    out = []
    pcb = {
        "Designator": "PCB1",
        "Qty": "1",
        "Description": f"Bare PCB, {L.WIDTH:g} x {L.HEIGHT:g} x {L.THICKNESS:g} mm, FR-4, 2-layer, 1 oz, ENIG, "
        "black solder mask, white silkscreen",
        "Manufacturer": "PCB fab",
        "MPN": f"{PART_NUMBER} (PCB)",
        "Package / Footprint": "hardware/pcb/design/board_outline.dxf",
        "Notes": f"8.5 mm corner notches, 4x M3 holes {', '.join(f'{r} ({x:g}, {y:g})' for r, x, y in L.HOLES)}",
    }
    for row in [pcb] + [r for r in rows if not is_mechanical(r)]:
        where = "Off-board" if row["Designator"].startswith(OFF_BOARD) else "On-board"
        out.append({"Item": len(out) + 1, **row, "Placement": where})
    return out


def mechanical_bom(rows):
    mass = printed_mass()
    out = []
    for row in [r for r in rows if is_mechanical(r)]:
        grams = mass.get(row["Designator"]) if mass else None
        out.append({"Item": len(out) + 1, **row, "Mass (g, solid)": f"{grams:.0f}" if grams else ""})
    out.append(
        {
            "Item": len(out) + 1,
            "Designator": "VEL1",
            "Qty": "1",
            "Description": "Hook-and-loop strip pair, adhesive, optional (fix the box in place)",
            "Manufacturer": "3M",
            "MPN": "Dual Lock SJ3550 (or similar)",
            "Package / Footprint": "up to 38 x 53 mm",
            "Notes": "In the marked area on the underside, between the keyholes",
            "Mass (g, solid)": "",
        }
    )
    return out


def write_csv(path, rows):
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def md_table(head, rows):
    esc = [[str(c).replace("|", "\\|").replace("\n", " ") for c in r] for r in rows]
    return "\n".join(
        ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)] + ["| " + " | ".join(r) + " |" for r in esc]
    )


# ---- Interconnect diagram -----------------------------------------------------------------------------


def interconnect_svg():
    s = Svg(1180, 760)
    s.text(30, 40, "Darko MP3 Board: system interconnect", size=20, weight="bold")
    s.text(
        30,
        62,
        "Everything that plugs into the board, with connector, mating part and cable · generated by "
        "software/tools/make_engineering.py",
        size=12,
        color=MUTED,
    )
    bx, by, bw, bh = 420, 150, 340, 430
    s.rect(bx, by, bw, bh, fill="#ecfdf5", stroke="#047857", width=2.5, rx=10)
    s.text(bx + bw / 2, by + 34, "Darko MP3 Board", size=18, anchor="middle", weight="bold")
    s.text(bx + bw / 2, by + 54, f"{E.OW:g} × {E.OH:g} × {E.OZ:g} mm enclosure", size=12, anchor="middle", color=MUTED)
    inner = [
        "U1 ESP32-S3-WROOM-1 (Wi-Fi, USB)",
        "U2 / U5 MAX98357A 3.2 W class D",
        "U6 PCM5102A stereo DAC",
        "U3 3.3 V LDO · U4 USB ESD",
        "Q1–Q10 button LED switches",
        "D1 PWR · D2 STATUS · SW2 BOOT · SW3 RESET",
    ]
    for k, t in enumerate(inner):
        s.text(bx + 22, by + 96 + k * 24, t, size=12)

    def link(y, side, ref, conn, ext, ext_sub, color):
        x0 = bx if side == "left" else bx + bw
        x1 = 60 if side == "left" else 1120
        ex = x1 if side == "left" else x1 - 250
        s.rect(ex, y - 26, 250, 52, fill="#ffffff", stroke=color, width=1.8, rx=6)
        s.text(ex + 125, y - 6, ext, size=13, anchor="middle", weight="bold")
        s.text(ex + 125, y + 13, ext_sub, size=11, anchor="middle", color=MUTED)
        a, b = (ex + 250, x0) if side == "left" else (x0, ex)
        s.line(a, y, b, y, color=color, width=3)
        tx = (a + b) / 2
        s.text(tx, y - 8, ref, size=12, anchor="middle", weight="bold", color=color)
        s.text(tx, y + 18, conn, size=11, anchor="middle", color=MUTED)

    blue, green, amber, purple = "#2563eb", "#059669", "#d97706", "#7c3aed"
    link(200, "left", "J1 USB-C", "5 V in · USB 2.0", "USB-C supply / PC", "5 V ≥ 2 A · console, upload", blue)
    link(290, "left", "J2 microSD", "push-push socket", "microSD card", "WAV files, playlists, firmware.bin", blue)
    link(380, "left", "SW2 / SW3", "lid pinholes", "Paper clip", "BOOT · RESET", MUTED)
    link(470, "left", "D1 / D2", "lid windows", "Light pipes", "PWR red · STATUS green", MUTED)
    link(200, "right", "J5 LINE OUT", "3.5 mm TRS", "Powered speakers / amp", "2.1 V RMS line level, L + R", green)
    link(290, "right", "J6 L G R", "JST XH 3-pin", "Amplifier / mixer input", "line level, XHP-3 lead", green)
    link(380, "right", "J3 SPK L", "JST PH 2-pin", "Passive speaker L", "4–8 Ω, ≥ 2 W, PHR-2 lead", amber)
    link(470, "right", "J4 SPK R", "JST PH 2-pin", "Passive speaker R", "4–8 Ω, ≥ 2 W, PHR-2 lead", amber)
    # Buttons below, on a bus
    s.line(bx + bw / 2, by + bh, bx + bw / 2, 620, color=purple, width=3)
    s.line(145 + 35, 620, 145 + 9 * 92 + 35, 620, color=purple, width=3)
    s.text(
        bx + bw / 2 + 10,
        605,
        "J7–J16 (lid connector block) · JST XH 4-pin · XHP-4 leads",
        size=12,
        weight="bold",
        color=purple,
    )
    for k in range(10):
        x = 145 + k * 92
        s.line(x + 35, 620, x + 35, 650, color=purple, width=1.6)
        s.rect(x, 650, 70, 52, fill="#ffffff", stroke=purple, width=1.6, rx=6)
        s.text(x + 35, 672, f"Button {k + 1}", size=11, anchor="middle", weight="bold")
        s.text(x + 35, 690, PORTS[k][5], size=10, anchor="middle", color=MUTED)
    s.text(
        30,
        735,
        "Pins 1 SW · 2 GND · 3 LED+ (5 V) · 4 LED− (switched). Full pin-by-pin list: " "docs/pages/connections.md",
        size=11,
        color=MUTED,
    )
    s.save(IMG / "interconnect.svg")


# ---- Documents ------------------------------------------------------------------------------------------


def header(title):
    return (
        f"# Darko MP3 Board: {title}\n\n"
        f"Part number {PART_NUMBER} · revision {REVISION} · generated by "
        "[software/tools/make_engineering.py](../../software/tools/make_engineering.py) from the design sources; don't edit by hand.\n"
    )


def write_bom_md(ebom, mbom):
    cols = ["Item", "Designator", "Qty", "Description", "Manufacturer", "MPN", "Package / Footprint", "Placement"]
    on = [r for r in ebom if r["Placement"] == "On-board"]
    off = [r for r in ebom if r["Placement"] == "Off-board"]
    mcols = [
        "Item",
        "Designator",
        "Qty",
        "Description",
        "Manufacturer",
        "MPN",
        "Package / Footprint",
        "Mass (g, solid)",
    ]
    text = header("bills of materials") + f"""
The sources are the [PCB BOM](../../hardware/pcb/%5BBOM%5D%20PCB%20-%20Darko%20MP3%20Board.csv) and the
[enclosure BOM](../../hardware/enclosure/%5BBOM%5D%20Enclosure%20-%20Darko%20MP3%20Board.csv); [combined BOM](../../hardware/%5BBOM%5D%20Combined%20PCB%20%2B%20Enclosure%20-%20Darko%20MP3%20Board.csv)
is both in one file, generated. "Generic" parts can be any vendor's part to the value,
package and rating given; check MPNs marked "verify" against the datasheet before ordering.

## Electrical BOM: on the board ({sum(int(r['Qty']) for r in on)} parts, {len(on)} lines)

{md_table(cols[:-1], [[r[c] for c in cols[:-1]] for r in on])}

## Electrical BOM: off the board (cables, buttons, speakers)

{md_table(cols[:-1], [[r[c] for c in cols[:-1]] for r in off])}

## Mechanical BOM

{md_table(mcols, [[r[c] for c in mcols] for r in mbom])}

Mass is for solid PLA ({PLA_DENSITY} g/cm³); printed with 4 perimeters and 20 % infill the parts weigh about
60–70 % of that.
"""
    (OUT / "bom.md").write_text(text, encoding="utf-8")


def write_connections_md(rows):
    head = ["Ref", "Connector", "Pin", "Signal", "Net", "Dir", "Connects to", "Notes"]
    text = header("connections") + f"""
Machine-readable copy: [connections.csv](../../hardware/pcb/design/connections.csv). Direction is seen from the board.

![System interconnect](../images/diagrams/interconnect.svg)

## Cables and mating parts

{md_table(["Ref", "Cable", "Mating part", "Wire", "Notes"], HARNESS)}

## Button ports

{md_table(["Port", "Connector", "Switch GPIO", "LED GPIO", "MOSFET", "Overlay label", "Press", "Hold"],
          [[p, r, f"GPIO{sw}", f"GPIO{led}", q, lab, pr, ho] for p, r, sw, led, q, lab, pr, ho in PORTS])}

The functions are the firmware defaults ([firmware/Darko_MP3_Firmware_Source/config.h](../../firmware/Darko_MP3_Firmware_Source/config.h)); every port's hardware is the same.

## Every pin

{md_table(head, rows)}

## Internal buses

{md_table(["Bus", "Signals (U1 GPIO)", "Devices", "Notes"], [
    ["I2S", "BCLK 4, LRC 5, DOUT 6", "U2, U5 MAX98357A; U6 PCM5102A", "One bus, all four outputs play together"],
    ["SPI (microSD)", "CS 10, MOSI 11, SCK 12, MISO 13", "J2", "10 k pull-ups on CMD, DAT0-3"],
    ["USB 2.0", "D- 19, D+ 20", "J1 via U4", "Native USB serial/JTAG: console and upload"],
    ["Status", "GPIO46", "D2 STATUS via R35 1 k", "D1 PWR from 3V3 via R10 1 k"],
    ["Boot / reset", "GPIO0, EN", "SW2 BOOT, SW3 RESET", "EN: R3 10 k pull-up, C5 1 µF"],
])}
"""
    (OUT / "connections.md").write_text(text, encoding="utf-8")


def write_specs_md():
    watts, total, rise = E.heat_estimate()
    mass = printed_mass()
    amp_a = 3.2 / 0.92 / 5.0
    budget = [
        ["ESP32-S3 module (Wi-Fi transmitting, peak)", "3V3", "0.35"],
        ["PCM5102A DAC", "3V3", "0.02"],
        ["microSD card (read)", "3V3", "0.10"],
        ["3V3 rail total (from VBUS through U3)", "VBUS", "0.47"],
        ["MAX98357A x 2, 3.2 W into 4 Ω each (~92 % efficient)", "VBUS", f"{2 * amp_a:.2f}"],
        ["Button LEDs, 10 x 20 mA (typical 5 V LED buttons)", "VBUS", "0.20"],
        ["PWR + STATUS LEDs", "3V3", "< 0.01"],
    ]
    vbus_total = 0.47 + 2 * amp_a + 0.20
    pin_y = E.pin_positions()
    text = header("specifications") + f"""
Values marked *(ds)* are typical figures from the part's datasheet; values marked *(est)* are design estimates.
Everything else follows from the design files. Verify on the first built boards.

## 1. Electrical

| Parameter | Value |
|---|---|
| Supply | 5 V ± 5 % over USB-C (J1), USB Type-C sink (5.1 kΩ Rd on CC1/CC2) |
| Recommended supply | 5 V / 2 A; 5 V / 3 A for both amplifiers at full power with every button LED lit |
| Worst-case input current *(est)* | {vbus_total:.1f} A (budget below) |
| Logic rail | 3.3 V from U3 AP2112K-3.3 LDO, 600 mA max *(ds)* |
| MCU | ESP32-S3-WROOM-1-N8: dual-core 240 MHz, 8 MB flash, 2.4 GHz Wi-Fi + Bluetooth LE, PCB antenna |
| Logic levels | 3.3 V CMOS; inputs are not 5 V tolerant |
| Button inputs | 10, active low to GND, internal pull-up, debounced 30 ms in firmware |
| Button LED outputs | 10, low-side N-MOSFET (AO3400A) switching LED− to GND; LED+ = VBUS 5 V; PWM dimming (8 LEDC + 2 sigma-delta) |
| Status LEDs | D1 PWR red (3V3 present), D2 STATUS green (GPIO46: on while running, blinks 3 s after an error) |
| Storage | microSD (SPI), FAT32, microSDHC up to 32 GB |
| Host interface | USB 2.0 full speed, native USB serial/JTAG (console, firmware upload) |
| ESD | USBLC6-2SC6 on USB D+/D− |
| Power dissipation, worst case *(est)* | {total:.2f} W |

### Current budget *(est)*

{md_table(["Load", "Rail", "Current (A)"], budget)}

## 2. Audio

| Parameter | Speaker outputs J3 / J4 | Line outputs J5 / J6 |
|---|---|---|
| Device | MAX98357A class-D, one per channel | PCM5102A stereo DAC |
| Output | Bridge-tied (BTL), filterless | Single-ended, ground-referenced |
| Power / level | 3.2 W into 4 Ω, 1.8 W into 8 Ω at 5 V, 10 % THD+N *(ds)* | 2.1 V RMS full scale *(ds)* |
| Load | 4–8 Ω passive speaker, ≥ 2 W | ≥ 1 kΩ (line input of powered speakers or an amp) |
| Gain | 9 dB (GAIN pin open) *(ds)*; volume in firmware | Volume in firmware |
| Dynamic range / SNR | 105 dB *(ds)* | 112 dB *(ds)* |
| Output filter | none (filterless class D) | 470 Ω + 2.2 nF RC per channel, −3 dB at {1 / (2 * math.pi * 470 * 2.2e-9) / 1000:.0f} kHz |
| Channels | J3 left (or mono), J4 right (or mono), set by R9 / R31 | Tip / pin 1 left, ring / pin 3 right |
| Don't | ground either speaker terminal or connect to an amp input | drive a speaker directly |

| Parameter | Value |
|---|---|
| Source | PCM `.wav` on the microSD card: mono or stereo, 8 / 16 / 24 / 32-bit |
| Interface | One I2S bus to all four outputs: they play the same audio at the same time |
| Modes | Stereo (default) or mono (L+R)/2, console command `output` |

## 3. Mechanical

| Parameter | Value |
|---|---|
| PCB | {L.WIDTH:g} × {L.HEIGHT:g} × {L.THICKNESS:g} mm FR-4, 2-layer, {L.NOTCH:g} mm corner notches, R{L.FILLET:g} corners |
| PCB mounting | 4 × M3 (Ø{L.HOLE_D:g} mm plated, Ø{L.HOLE_PAD_D:g} mm keep-out) at {", ".join(f"{r} ({x:g}, {y:g})" for r, x, y in L.HOLES)} |
| Tallest part under the lid | {L.tallest():g} mm above the PCB (side-entry XH header); button headers {L.XH_HEIGHT:g} mm |
| Enclosure, outside | {E.OW:g} × {E.OH:g} × {E.OZ:g} mm, R{E.R_OUT:g} vertical corners |
| Construction | Two PLA parts: bottom tray and top with a solid button connector block, joined by 4 × M3 × {E.CASE_SCREW_L} from below into heat-set inserts |
| Walls / floor / lid | {E.WALL:g} / {E.FLOOR:g} / {E.LID:g} mm; parting line {E.SPLIT:g} mm above the base |
| PCB support | 4 standoffs, {E.STANDOFF:g} mm, M3 × 6 into heat-set inserts |
| Access | Left wall: USB-C, microSD (finger recess). Back wall: 3.5 mm jack, L G R, SPK L, SPK R. Lid: 10 button connectors, BOOT / RESET pinholes (Ø{E.PIN_D:g} mm, paper clip), PWR / STATUS windows (Ø{E.LIGHT_D:g} mm) |
| Lid feature positions | {", ".join(f"{n} ({x:.1f}, {y:.1f})" for n, x, y, _ in pin_y + E.light_positions())} mm from the front-left corner |
| Overlay | 0.25 mm polycarbonate, black with white legends, second-surface print, {E.OW - 2 * E.OVERLAY_INSET - E.FIT:.1f} × {E.OH - 2 * E.OVERLAY_INSET - E.FIT:.1f} mm in a {E.OVERLAY_DEPTH:g} mm recess |
| Mounting | Rubber feet (4 recesses), hook-and-loop area up to 38 × 53 mm, or 2 keyhole slots {E.KEYHOLES[1][0] - E.KEYHOLES[0][0]:g} mm apart (screw heads 6–8 mm, shank ≤ 4 mm) |
| Mass, printed parts *(solid PLA)* | {f"{mass['ENC1']:.0f} g tray + {mass['ENC2']:.0f} g top" if mass else "needs CadQuery"} (about 60–70 % of that as printed) |
| Print | PLA, 0.2 mm layers, ≥ 4 perimeters, 20 % infill, no supports; tray floor-down, top lid-down |

## 4. Environmental

| Parameter | Value |
|---|---|
| Use | Indoor, dry; not sealed (no IP rating) |
| Ambient temperature | 0–40 °C; internal rise about {rise:.0f} °C at worst-case dissipation *(est)*, PLA softens near 55 °C |
| Storage | −20 to 50 °C (PLA enclosure) |
| Wireless | 2.4 GHz Wi-Fi / Bluetooth LE from the module's PCB antenna; no metal within 10 mm of its keep-out; don't mount on metal |

## 5. Compliance (to do)
Not yet assessed. The module (ESP32-S3-WROOM-1) carries its own radio certifications; the end product still needs
the applicable EMC and safety assessment for the markets it ships to.
"""
    (OUT / "specifications.md").write_text(text, encoding="utf-8")


def write_index():
    rows = [
        ["Specifications: electrical, audio, mechanical, environmental", "[specifications.md](specifications.md)"],
        [
            "Electrical BOM (on and off the board)",
            "[bom.md](bom.md), [combined BOM](../../hardware/%5BBOM%5D%20Combined%20PCB%20%2B%20Enclosure%20-%20Darko%20MP3%20Board.csv)",
        ],
        ["Mechanical BOM", "[bom.md](bom.md#mechanical-bom)"],
        [
            "Connections: every pin, cables, mating parts, buses",
            "[connections.md](connections.md), [connections.csv](../../hardware/pcb/design/connections.csv)",
        ],
        ["System interconnect diagram", "[interconnect.svg](../images/diagrams/interconnect.svg)"],
        [
            "Schematic and PCB: Altium project (master copy)",
            "[pcb.md](pcb.md), [hardware/pcb/design/](../../hardware/pcb/design/)",
        ],
        ["Pin and net map (overview drawing)", "[schematic_wiring.svg](../images/schematics/schematic_wiring.svg)"],
        [
            "Breadboard prototype wiring (DevKitC-1)",
            "[breadboard_wiring.svg](../images/schematics/breadboard_wiring.svg)",
        ],
        ["Schematic and layout setup for Altium, placement guide", "[hardware.md](hardware.md)"],
        ["Board outline and placement drawing", "[board_outline.svg](../../hardware/pcb/design/board_outline.svg)"],
        ["Board outline for the PCB tool (DXF)", "[board_outline.dxf](../../hardware/pcb/design/board_outline.dxf)"],
        [
            "Enclosure: views, sections, underside, 3D, exploded",
            "[enclosure_views.svg](../../hardware/enclosure/engineering/drawings/enclosure_views.svg), "
            "[enclosure_sections.svg](../../hardware/enclosure/engineering/drawings/enclosure_sections.svg), "
            "[enclosure_bottom.svg](../../hardware/enclosure/engineering/drawings/enclosure_bottom.svg), "
            "[enclosure_3d.svg](../images/renders/enclosure_3d.svg), "
            "[enclosure_exploded.svg](../images/renders/enclosure_exploded.svg)",
        ],
        [
            "Enclosure models: STEP, STL, OpenSCAD (print files)",
            "[hardware/enclosure/manufacturing/](../../hardware/enclosure/manufacturing/), [enclosure.md](enclosure.md)",
        ],
        [
            "Silkscreen overlay artwork (1:1, mm)",
            "[silkscreen_overlay.svg](../../hardware/enclosure/manufacturing/silkscreen_overlay.svg)",
        ],
        ["Firmware design: architecture, state machines, classes", "[firmware-design.md](firmware-design.md)"],
        ["Every diagram on one page", "[docs/diagrams.html](../diagrams.html)"],
    ]
    text = header("engineering package") + f"""
The engineering artifacts for the board, in one place. Everything is generated from the design sources
([PCB BOM](../../hardware/pcb/%5BBOM%5D%20PCB%20-%20Darko%20MP3%20Board.csv),
[enclosure BOM](../../hardware/enclosure/%5BBOM%5D%20Enclosure%20-%20Darko%20MP3%20Board.csv), [software/tools/board_layout.py](../../software/tools/board_layout.py),
[software/tools/make_enclosure.py](../../software/tools/make_enclosure.py), [firmware/Darko_MP3_Firmware_Source/config.h](../../firmware/Darko_MP3_Firmware_Source/config.h)), so they agree.
To refresh:

```
python software/tools/make_board_outline.py   # PCB outline DXF and placement drawing
python software/tools/make_enclosure.py       # enclosure models, drawings, overlay (needs cadquery)
python software/tools/make_wiring_diagrams.py # schematic and breadboard
python software/tools/make_engineering.py     # this package: BOMs, connections, specs, interconnect
python software/tools/export_html.py          # HTML copies and docs/diagrams.html
```

{md_table(["Artifact", "Files"], rows)}

## Status
- Revision {REVISION}: first prototype. The PCB is routed and DRC-clean in Altium (see [pcb.md](pcb.md) for the review
  checklist); the enclosure and overlay are untested prints.
- Open items: part number and manufacture date on the overlay, the official Darko logo SVG
  (`hardware/enclosure/engineering/artwork/darko_logo.svg`), connector dimensions marked "verify", first-article print fit,
  board bring-up and audio measurements, compliance assessment.
"""
    (OUT / "engineering.md").write_text(text, encoding="utf-8")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    rows = read_bom()
    write_csv(COMBINED_BOM, rows)
    ebom, mbom = electrical_bom(rows), mechanical_bom(rows)
    conn = connections()
    head = ["Ref", "Connector", "Pin", "Signal", "Net", "Direction", "Connects to", "Notes"]
    write_csv(CONNECTIONS_CSV, [dict(zip(head, r)) for r in conn])
    write_bom_md(ebom, mbom)
    write_connections_md(conn)
    write_specs_md()
    write_index()
    interconnect_svg()
    print(
        f"Wrote {OUT.relative_to(ROOT)}: bom.md, connections.md, specifications.md, engineering.md; the combined BOM, "
        f"connections.csv, docs/images/diagrams/interconnect.svg ({len(ebom)} electrical lines, {len(mbom)} mechanical, {len(conn)} pins)"
    )


if __name__ == "__main__":
    main()
