"""Generate the wiring diagrams in docs/images/schematics/.

  breadboard_wiring.svg  ESP32-S3-DevKitC-1 prototype on a breadboard
  schematic_wiring.svg   custom PCB, the reference for the Altium schematic

Pin numbers must match firmware/Darko_MP3_Firmware_Source/config.h. Run:  python software/tools/make_wiring_diagrams.py
"""

from pathlib import Path

from svgkit import INK, MUTED, Svg

OUT_DIR = Path(__file__).resolve().parents[2] / "docs" / "images" / "schematics"

C_5V, C_3V3, C_GND = "#dc2626", "#ea580c", "#111827"


# --------------------------------------------------------------------------
# Breadboard prototype
# --------------------------------------------------------------------------
def bb_module(s, x, y, w, h, left, right, fill, stroke, pin_text=INK):
    s.rect(x, y, w, h, fill=fill, stroke=stroke, width=2, rx=8)
    for name, py in left:
        s.circle(x, py, 5, fill="#facc15", stroke="#854d0e", width=1.2)
        s.text(x + 11, py + 4, name, size=12, color=pin_text)
    for name, py in right:
        s.circle(x + w, py, 5, fill="#facc15", stroke="#854d0e", width=1.2)
        s.text(x + w - 11, py + 4, name, size=12, anchor="end", color=pin_text)


def labelled_module(s, x, y, w, title, pins, fill, stroke, right=()):
    """Breakout whose pins are wired by label: each pin gets a coloured stub and the
    DevKitC-1 pin (or rail) it goes to, instead of a wire across the drawing."""
    h = 30 + 32 * max(len(pins), len(right))
    s.text(x, y - 10, title, size=15, weight="bold")
    left = [(name, y + 26 + 32 * i) for i, (name, _, _) in enumerate(pins)]
    bb_module(
        s, x, y, w, h, left=left, right=[(n, y + 26 + 32 * i) for i, n in enumerate(right)], fill=fill, stroke=stroke
    )
    for (name, to, color), (_, py) in zip(pins, left):
        s.line(x - 60, py, x - 6, py, color=color, width=4)
        s.text(x - 66, py + 4, to, size=12, anchor="end", weight="bold", color=color if color != C_GND else INK)
    return y + h


def breadboard():
    s = Svg(1420, 1080)
    s.text(30, 38, "Darko MP3 Board: breadboard prototype wiring", size=20, weight="bold")
    s.text(
        30,
        60,
        "ESP32-S3-DevKitC-1 + MAX98357A I2S amp + microSD breakout, with up to 9 LED buttons and optional stereo amp "
        "and line-out DAC. Pins are logical, so follow the silkscreen labels on each board.",
        size=13,
        color=MUTED,
    )

    # Wires: (color, legend, from_y on ESP32 right edge, to_y on module left edge)
    wires = [
        (C_5V, "5V", 130, 130),
        (C_GND, "GND", 162, 162),
        ("#2563eb", "BCLK: GPIO4", 194, 194),
        ("#0891b2", "LRC: GPIO5", 226, 226),
        ("#7c3aed", "DIN: GPIO6", 258, 258),
        (C_3V3, "3V3", 340, 340),
        (C_GND, None, 372, 372),
        ("#16a34a", "CS: GPIO10", 404, 404),
        ("#ca8a04", "MOSI: GPIO11", 436, 436),
        ("#db2777", "SCK: GPIO12", 468, 468),
        ("#0d9488", "MISO: GPIO13", 500, 500),
    ]
    for color, _, y1, y2 in wires:
        s.line(520, y1, 660, y2, color=color, width=4)

    # LED button wires (left side of ESP32)
    c_btn, c_led = "#65a30d", "#f59e0b"
    s.line(330, 450, 230, 450, color=c_btn, width=4)
    s.line(330, 490, 230, 490, color=C_GND, width=4)
    s.line(230, 515, 262, 515, color=C_5V, width=4)
    s.text(268, 519, "5V", size=12, weight="bold", color=C_5V)
    s.polyline([(230, 540), (236, 540), (236, 578), (250, 578)], color="#475569", width=4)  # LED- to drain
    s.polyline([(330, 530), (318, 530), (318, 578), (300, 578)], color=c_led, width=4)  # PWM to gate
    s.polyline([(250, 604), (200, 604)], color=C_GND, width=4)
    s.text(194, 608, "GND", size=12, anchor="end", weight="bold")

    # STATUS LED: GPIO46 -> 1 k -> green LED -> GND (D2 on the custom PCB)
    c_status = "#22c55e"
    s.text(190, 296, "STATUS LED (D2 on the PCB)", size=13, anchor="middle", weight="bold")
    s.text(190, 313, "on while running, blinks after an error", size=11, anchor="middle", color=MUTED)
    s.line(330, 330, 296, 330, color=c_status, width=4)
    s.rect(256, 323, 40, 14, fill="#f5f5f4", stroke="#57534e", width=1.5, rx=3)
    s.text(276, 352, "1 kΩ", size=11, anchor="middle", color=MUTED)
    s.line(256, 330, 236, 330, color=c_status, width=4)
    s.polygon([(236, 320), (236, 340), (218, 330)], fill=c_status, stroke="#166534", width=1.5)
    s.line(216, 320, 216, 340, color="#166534", width=2.5)
    s.text(226, 352, "green LED", size=11, anchor="middle", color=MUTED)
    s.line(216, 330, 180, 330, color=C_GND, width=4)
    s.text(174, 334, "GND", size=12, anchor="end", weight="bold")

    # Speaker wires
    s.polyline([(830, 150), (855, 150), (855, 160), (890, 160)], color="#475569", width=4)
    s.polyline([(830, 190), (855, 190), (855, 180), (890, 180)], color="#475569", width=4)

    # ESP32-S3-DevKitC-1
    s.text(330, 80, "ESP32-S3-DevKitC-1", size=15, weight="bold")
    bb_module(
        s,
        330,
        90,
        190,
        470,
        left=[("GPIO46", 330), ("GPIO7", 450), ("GND", 490), ("GPIO15", 530)],
        right=[
            ("5V", 130),
            ("GND", 162),
            ("GPIO4", 194),
            ("GPIO5", 226),
            ("GPIO6", 258),
            ("3V3", 340),
            ("GND", 372),
            ("GPIO10", 404),
            ("GPIO11", 436),
            ("GPIO12", 468),
            ("GPIO13", 500),
        ],
        fill="#1e293b",
        stroke="#0f172a",
        pin_text="#f8fafc",
    )
    s.rect(368, 150, 82, 120, fill="#94a3b8", stroke="#cbd5e1", width=1.5, rx=3)
    s.text(409, 205, "ESP32-S3", size=12, anchor="middle", weight="bold", color="#0f172a")
    s.text(409, 222, "WROOM-1", size=11, anchor="middle", color="#0f172a")
    s.rect(395, 560, 60, 22, fill="#cbd5e1", stroke="#475569", width=1.5, rx=4)
    s.text(425, 600, "USB: power + upload", size=12, anchor="middle", color=MUTED)

    # MAX98357A
    s.text(660, 100, "MAX98357A I2S amp", size=15, weight="bold")
    bb_module(
        s,
        660,
        110,
        170,
        170,
        left=[("VIN", 130), ("GND", 162), ("BCLK", 194), ("LRC", 226), ("DIN", 258)],
        right=[("+", 150), ("−", 190), ("GAIN (nc)", 236), ("SD (nc)", 262)],
        fill="#dbeafe",
        stroke="#1e40af",
    )

    # Speaker icon
    s.rect(890, 150, 14, 40, fill="#64748b", stroke="#334155", width=1.5)
    s.polygon([(904, 150), (934, 128), (934, 212), (904, 190)], fill="#94a3b8", stroke="#334155", width=1.5)
    s.text(912, 235, "Speaker", size=13, anchor="middle", weight="bold")
    s.text(912, 252, "4–8 Ω, ≥ 2 W", size=12, anchor="middle", color=MUTED)

    # microSD breakout
    s.text(660, 312, "microSD breakout (SPI)", size=15, weight="bold")
    bb_module(
        s,
        660,
        320,
        170,
        200,
        left=[("VCC", 340), ("GND", 372), ("CS", 404), ("MOSI", 436), ("SCK", 468), ("MISO", 500)],
        right=[],
        fill="#dcfce7",
        stroke="#166534",
    )
    s.rect(745, 395, 70, 90, fill="#e5e7eb", stroke="#6b7280", width=1.5, rx=4)
    s.text(780, 445, "card", size=12, anchor="middle", color=MUTED)

    # Optional audio breakouts on the same I2S wires (wired by label)
    c_bclk, c_lrc, c_din = "#2563eb", "#0891b2", "#7c3aed"
    bottom = labelled_module(
        s,
        1120,
        110,
        170,
        "Optional: 2nd MAX98357A (right)",
        [
            ("VIN", "5V", C_5V),
            ("GND", "GND", C_GND),
            ("BCLK", "GPIO4", c_bclk),
            ("LRC", "GPIO5", c_lrc),
            ("DIN", "GPIO6", c_din),
        ],
        "#dbeafe",
        "#1e40af",
        right=["+ (spk 2)", "− (spk 2)", "SD: right"],
    )
    s.text(1120, bottom + 20, "Stereo: SD of amp 1 = left, amp 2 = right", size=11, color=MUTED)
    s.text(1120, bottom + 36, "(breakout guide / datasheet SD table)", size=11, color=MUTED)
    bottom = labelled_module(
        s,
        1120,
        bottom + 90,
        170,
        "Optional: PCM5102A DAC (line out)",
        [
            ("VIN", "5V", C_5V),
            ("GND", "GND", C_GND),
            ("BCK", "GPIO4", c_bclk),
            ("LCK", "GPIO5", c_lrc),
            ("DIN", "GPIO6", c_din),
            ("SCK", "GND", C_GND),
        ],
        "#fef3c7",
        "#92400e",
        right=["3.5 mm jack", "L + R line out"],
    )
    s.text(1120, bottom + 20, "Solder jumpers: FLT, DEMP, FMT low;", size=11, color=MUTED)
    s.text(1120, bottom + 36, "XSMT high (not muted). Powered speakers.", size=11, color=MUTED)

    # LED button (port p1) and its low-side MOSFET LED driver
    s.text(190, 402, "LED button, port p1", size=13, anchor="middle", weight="bold")
    s.text(190, 419, "short = restart, hold = stop", size=11, anchor="middle", color=MUTED)
    bb_module(
        s,
        150,
        430,
        80,
        120,
        left=[],
        right=[("SW", 450), ("GND", 490), ("LED+", 515), ("LED−", 540)],
        fill="#f1f5f9",
        stroke="#334155",
    )
    s.circle(172, 490, 13, fill="#fde68a", stroke="#f59e0b", width=3)
    s.rect(250, 562, 50, 56, fill="#e2e8f0", stroke="#334155", width=2, rx=4)
    s.text(275, 582, "D  G", size=10, anchor="middle", color=INK)
    s.text(275, 608, "S", size=10, anchor="middle", color=INK)
    s.text(275, 636, "N-MOSFET (AO3400A)", size=11, anchor="middle", weight="bold")
    s.text(275, 652, "100 Ω gate, 100 kΩ gate–GND", size=11, anchor="middle", color=MUTED)

    # Legend
    legend = [(c, n) for c, n, _, _ in wires if n] + [
        (c_btn, "Button p1: GPIO7"),
        (c_led, "LED p1: GPIO15"),
        (c_status, "STATUS LED: GPIO46"),
    ]
    for i, (color, name) in enumerate(legend):
        x = 30 + (i % 7) * 195
        y = 690 + (i // 7) * 26
        s.line(x, y, x + 26, y, color=color, width=4)
        s.text(x + 34, y + 4, name, size=12)

    # Every LED button port the DevKitC-1 can take (p10 needs UART0, its serial console)
    x, y = 30, 760
    s.text(
        x,
        y - 12,
        "LED button ports on the DevKitC-1: wire each like p1 (own MOSFET, 100 Ω, 100 kΩ)",
        size=13,
        weight="bold",
    )
    cols = [("Port", 0), ("Switch → GPIO", 60), ("LED MOSFET gate → GPIO", 190), ("Default (press / hold)", 380)]
    rows = [(f"p{p}", f"GPIO{sw}", f"GPIO{led}") for p, _, sw, led, _ in PORTS[:9]]
    functions = [
        "restart / stop",
        "play-pause / stop",
        "next",
        "previous",
        "skip forward",
        "skip back",
        "volume up",
        "volume down",
        "random",
    ]
    s.rect(x, y, 560, 22 + 20 * len(rows), fill="#f8fafc", stroke=INK, width=1.5, rx=3)
    s.rect(x, y, 560, 22, fill="#e2e8f0", stroke=INK, width=1.5, rx=3)
    for name, cx in cols:
        s.text(x + 8 + cx, y + 15, name, size=11, weight="bold")
    for i, (row, fn) in enumerate(zip(rows, functions)):
        yy = y + 22 + 20 * i + 14
        for (_, cx), text in zip(cols, list(row) + [fn]):
            s.text(x + 8 + cx, yy, text, size=11)

    notes = [
        "• Power the DevKitC-1 from USB. MAX98357A VIN goes to 5V for full output power.",
        "• If your microSD breakout has its own 3.3 V regulator or level shifter, wire its VCC to 5V instead of 3V3.",
        "• Leave MAX98357A GAIN unconnected (9 dB). With one amp leave SD",
        "  unconnected too (board default (L+R)/2 = mono).",
        "• Card: FAT32, PCM .wav files in the root.",
        "• Up to 9 LED buttons here: p10 uses UART0 (GPIO43/44),",
        "  which is the DevKitC-1's serial console. The custom PCB has 10.",
        "• p9 shares GPIO38/48 with the DevKitC-1's RGB LED,",
        "  which may flicker.",
        "• All audio outputs share the I2S wires. `output stereo` or",
        "  `output mono` on the console picks the mix.",
        "• LED+ to 5V suits 5 V LED buttons with a built-in resistor;",
        "  otherwise add a series resistor for the LED.",
        "• STATUS LED is optional on the breadboard (GPIO46, a strapping pin:",
        "  the LED to GND keeps it low at boot, which is safe).",
    ]
    for i, n in enumerate(notes):
        s.text(640, 772 + i * 20, n, size=12, color=MUTED)
    s.save(OUT_DIR / "breadboard_wiring.svg")


# --------------------------------------------------------------------------
# Custom PCB schematic wiring
# --------------------------------------------------------------------------
def ground(s, x, y):
    s.line(x, y, x, y + 8)
    s.line(x - 10, y + 8, x + 10, y + 8)
    s.line(x - 6, y + 12, x + 6, y + 12)
    s.line(x - 2, y + 16, x + 2, y + 16)


def res_h(s, x1, x2, y):
    s.rect(x1, y - 5, x2 - x1, 10, fill="#ffffff")


def res_v(s, x, y1, y2):
    s.rect(x - 5, y1, 10, y2 - y1, fill="#ffffff")


def cap_v(s, x, y):  # occupies y .. y+30
    s.line(x, y, x, y + 12)
    s.line(x - 10, y + 12, x + 10, y + 12, width=2.5)
    s.line(x - 10, y + 18, x + 10, y + 18, width=2.5)
    s.line(x, y + 18, x, y + 30)


def switch_v(s, x, y):  # occupies y .. y+40
    s.line(x, y, x, y + 10)
    s.circle(x, y + 12, 2.5, fill="#ffffff", stroke=INK, width=1.5)
    s.circle(x, y + 28, 2.5, fill="#ffffff", stroke=INK, width=1.5)
    s.line(x + 2, y + 14, x + 13, y + 27)
    s.line(x, y + 30, x, y + 40)


def led_h(s, x, y, color):  # anode at x, cathode at x+30, current flows right
    s.line(x, y, x + 8, y)
    s.polygon([(x + 8, y - 8), (x + 8, y + 8), (x + 22, y)], fill=color, stroke=INK, width=1.5)
    s.line(x + 22, y - 8, x + 22, y + 8, width=2.5)
    s.line(x + 22, y, x + 30, y)
    for dx in (12, 18):
        s.line(x + dx, y - 12, x + dx + 7, y - 19, width=1.2)


def no_connect(s, x, y):
    s.line(x - 5, y - 5, x + 5, y + 5, color="#dc2626")
    s.line(x - 5, y + 5, x + 5, y - 5, color="#dc2626")


def dot(s, x, y):
    s.circle(x, y, 3.5)


def net(s, x, y, name, anchor="start"):
    color = {"VBUS": C_5V, "3V3": C_3V3}.get(name, "#1d4ed8")
    s.text(x, y + 4, name, size=12, anchor=anchor, weight="bold", color=color)


def wire_label(s, x, y, name):
    s.text(x, y - 6, name, size=11, anchor="middle", color=MUTED)


def part(s, x, y, w, h, ref, value, left=(), right=(), label_above=True):
    s.rect(x, y, w, h, fill="#f8fafc", stroke=INK, width=2, rx=3)
    if label_above:
        s.text(x, y - 8, ref, size=13, weight="bold")
        s.text(x + 9 * len(ref) + 4, y - 8, value, size=12, color=MUTED)
    for name, py in left:
        s.text(x + 7, py + 4, name, size=11)
    for name, py in right:
        s.text(x + w - 7, py + 4, name, size=11, anchor="end")


# LED button ports: (port, connector, switch GPIO, LED GPIO, LED drive). Must match firmware/Darko_MP3_Firmware_Source/config.h.
PORTS = [
    (1, "J7", 7, 15, "LEDC 0"),
    (2, "J8", 16, 17, "LEDC 1"),
    (3, "J9", 18, 8, "LEDC 2"),
    (4, "J10", 9, 14, "LEDC 3"),
    (5, "J11", 21, 47, "LEDC 4"),
    (6, "J12", 39, 40, "LEDC 5"),
    (7, "J13", 41, 42, "LEDC 6"),
    (8, "J14", 1, 2, "LEDC 7"),
    (9, "J15", 38, 48, "sigma-delta 0"),
    (10, "J16", 44, 43, "sigma-delta 1"),
]


def port_table(s, x, y):
    """Table of the 10 LED button ports: each is a copy of the p1 circuit."""
    cols = [
        ("Port", 0),
        ("Conn.", 50),
        ("Switch GPIO", 105),
        ("LED GPIO", 210),
        ("MOSFET", 305),
        ("Gate R", 370),
        ("Pull-down", 430),
        ("LED drive", 510),
    ]
    width = 640
    s.text(x, y - 12, "LED button ports p1–p10 (each = the p1 circuit above)", size=13, weight="bold")
    s.rect(x, y, width, 22 + 20 * len(PORTS), fill="#f8fafc", stroke=INK, width=1.5, rx=3)
    s.rect(x, y, width, 22, fill="#e2e8f0", stroke=INK, width=1.5, rx=3)
    for name, cx in cols:
        s.text(x + 8 + cx, y + 15, name, size=11, weight="bold")
    for i, (port, conn, sw, led, drive) in enumerate(PORTS):
        yy = y + 22 + 20 * i + 14
        row = [
            f"p{port}",
            conn,
            f"GPIO{sw} (BTN{port})",
            f"GPIO{led} (LED{port})",
            f"Q{port}",
            f"R{10 + port} 100Ω",
            f"R{20 + port} 100k",
            drive,
        ]
        for (_, cx), text in zip(cols, row):
            s.text(x + 8 + cx, yy, text, size=11, color=INK if cx else "#1d4ed8")
        if i:
            s.line(x, yy - 14, x + width, yy - 14, color="#e2e8f0", width=1)


def label_stub(s, x, y, name, side="left", length=40):
    """Short wire from a pin with a net label at its end (same name = connected)."""
    if side == "left":
        s.line(x - length, y, x, y)
        net(s, x - length - 4, y, name, anchor="end")
    else:
        s.line(x, y, x + length, y)
        net(s, x + length + 4, y, name)


def schematic():
    s = Svg(1560, 1090)
    s.text(30, 32, "Darko MP3 Board: schematic wiring (custom PCB)", size=20, weight="bold")
    s.text(
        620,
        32,
        "Reference for the Altium schematic · parts in the PCB BOM (hardware/pcb) · pins = firmware/Darko_MP3_Firmware_Source/config.h · 10 LED button ports, 2 digital + 2 analog audio outputs",
        size=12,
        color=MUTED,
    )

    # ---- J1 USB-C ----
    part(
        s,
        40,
        150,
        120,
        190,
        "J1",
        "USB-C",
        right=[("VBUS", 170), ("D+", 205), ("D−", 235), ("CC1", 265), ("CC2", 295), ("GND", 320)],
    )
    s.line(160, 170, 200, 170)
    net(s, 204, 170, "VBUS")
    for y, ref in [(265, "R1"), (295, "R2")]:
        s.line(160, y, 180, y)
        res_h(s, 180, 210, y)
        s.line(210, y, 222, y)
        s.text(195, y - 9, f"{ref} 5.1k", size=10, anchor="middle", color=MUTED)
        s.text(226, y + 4, "GND", size=11, weight="bold")
    s.line(160, 320, 185, 320)
    ground(s, 185, 320)

    # ---- U3 LDO ----
    part(s, 240, 60, 120, 60, "U3", "AP2112K-3.3", left=[("VIN", 80)], right=[("VOUT", 80)])
    s.text(300, 108, "EN→VIN", size=10, anchor="middle", color=MUTED)
    s.line(240, 80, 205, 80)
    net(s, 201, 80, "VBUS", anchor="end")
    s.polyline([(360, 80), (420, 80), (420, 100), (460, 100)])
    dot(s, 420, 80)
    s.line(420, 80, 420, 66)
    net(s, 420, 58, "3V3", anchor="middle")
    s.line(300, 120, 300, 128)
    ground(s, 300, 128)
    s.text(300, 165, "C1/C2 10µF in/out", size=10, anchor="middle", color=MUTED)

    # ---- U4 USB ESD ----
    s.text(262, 268, "U4", size=13, weight="bold")
    s.text(288, 268, "USBLC6-2SC6", size=12, color=MUTED)
    s.rect(230, 190, 110, 60, fill="#f8fafc", stroke=INK, width=2, rx=3)
    s.text(285, 225, "(VBUS, GND)", size=10, anchor="middle", color=MUTED)
    for y, name in [(205, "USB_DP"), (235, "USB_DN")]:
        s.line(160, y, 230, y)
        s.line(340, y, 460, y)
        wire_label(s, 400, y, name)

    # ---- U1 ESP32-S3 ----
    s.rect(460, 60, 220, 560, fill="#f8fafc", stroke=INK, width=2, rx=3)
    s.text(570, 300, "U1", size=15, anchor="middle", weight="bold")
    s.text(570, 318, "ESP32-S3-WROOM-1-N8", size=12, anchor="middle", color=MUTED)
    left_pins = [
        ("3V3", 100),
        ("GPIO20 (USB D+)", 205),
        ("GPIO19 (USB D−)", 235),
        ("EN", 330),
        ("GPIO0", 420),
        ("GPIO7 (BTN1) …", 500),
        ("GPIO15 (LED1) …", 545),
        ("GND", 590),
    ]
    right_pins = [
        ("GPIO4", 120),
        ("GPIO5", 150),
        ("GPIO6", 180),
        ("GPIO10", 340),
        ("GPIO11", 370),
        ("GPIO12", 400),
        ("GPIO13", 430),
        ("GPIO46 (STATUS)", 600),
    ]
    for name, py in left_pins:
        s.text(467, py + 4, name, size=11)
    for name, py in right_pins:
        s.text(673, py + 4, name, size=11, anchor="end")

    s.text(455, 122, "C3 22µF + C4 100nF", size=10, anchor="end", color=MUTED)

    # EN: pull-up, RC and RESET switch
    s.line(300, 330, 460, 330)
    wire_label(s, 440, 330, "EN")
    dot(s, 410, 330)
    s.line(410, 330, 410, 318)
    res_v(s, 410, 288, 318)
    s.line(410, 288, 410, 276)
    net(s, 410, 266, "3V3", anchor="middle")
    s.text(420, 306, "R3 10k", size=10, color=MUTED)
    dot(s, 360, 330)
    cap_v(s, 360, 330)
    ground(s, 360, 360)
    s.text(372, 352, "C5 1µF", size=10, color=MUTED)
    switch_v(s, 300, 330)
    ground(s, 300, 370)
    s.text(290, 355, "SW3 RESET", size=11, anchor="end", weight="bold")

    # BOOT button
    for y, label, netname in [(420, "SW2 BOOT", "BOOT")]:
        s.line(300, y, 460, y)
        wire_label(s, 400, y, netname)
        switch_v(s, 300, y)
        ground(s, 300, y + 40)
        s.text(290, y + 25, label, size=11, anchor="end", weight="bold")

    s.line(460, 590, 430, 590)
    ground(s, 430, 590)

    # LED button port p1 (J7); p2-p10 (J8-J16) repeat this with their own GPIOs (table below)
    part(s, 60, 480, 90, 110, "J7", "button p1", right=[("SW", 495), ("GND", 520), ("LED+", 545), ("LED−", 570)])
    s.polyline([(150, 495), (220, 495), (220, 500), (460, 500)])
    wire_label(s, 400, 500, "BTN1")
    s.line(150, 520, 175, 520)
    ground(s, 175, 520)
    s.line(150, 545, 185, 545)
    net(s, 189, 545, "VBUS")
    s.line(150, 570, 240, 570)
    s.rect(240, 555, 60, 50, fill="#f8fafc", stroke=INK, width=2, rx=3)
    s.text(270, 576, "Q1", size=12, anchor="middle", weight="bold")
    s.text(270, 592, "AO3400A", size=9, anchor="middle", color=MUTED)
    s.text(246, 566, "D", size=9, color=MUTED)
    s.text(294, 590, "G", size=9, anchor="end", color=MUTED)
    s.line(270, 605, 270, 612)
    ground(s, 270, 612)
    s.polyline([(460, 545), (380, 545), (380, 580), (345, 580)])
    wire_label(s, 420, 545, "LED1")
    res_h(s, 315, 345, 580)
    s.line(315, 580, 300, 580)
    s.text(330, 570, "R11 100Ω", size=9, anchor="middle", color=MUTED)
    dot(s, 307, 580)
    s.line(307, 580, 307, 590)
    res_v(s, 307, 590, 612)
    ground(s, 307, 612)
    s.text(316, 606, "R21 100k", size=9, color=MUTED)

    # ---- U2 MAX98357A ----
    part(
        s,
        820,
        70,
        170,
        190,
        "U2",
        "MAX98357AETE+T",
        left=[("VDD", 90), ("BCLK", 120), ("LRCLK", 150), ("DIN", 180), ("SD_MODE", 215), ("GAIN", 242)],
        right=[("OUTP", 130), ("OUTN", 170)],
    )
    s.line(820, 90, 790, 90)
    net(s, 786, 90, "VBUS", anchor="end")
    s.text(905, 252, "C6 10µF + C7 100nF", size=10, anchor="middle", color=MUTED)
    for y, name in [(120, "I2S_BCLK"), (150, "I2S_LRC"), (180, "I2S_DOUT")]:
        s.line(680, y, 820, y)
        wire_label(s, 750, y, name)
    s.line(820, 215, 800, 215)
    res_h(s, 770, 800, 215)
    s.line(770, 215, 755, 215)
    net(s, 751, 215, "VBUS", anchor="end")
    s.text(785, 205, "R9 1M", size=10, anchor="middle", color=MUTED)
    s.line(820, 242, 805, 242)
    no_connect(s, 805, 242)
    s.text(795, 246, "NC = 9 dB", size=10, anchor="end", color=MUTED)
    s.line(905, 260, 905, 268)
    ground(s, 905, 268)

    # ---- J3 SPK1 (digital 1) ----
    part(s, 1040, 115, 50, 70, "J3", "", left=[("1", 130), ("2", 170)])
    s.text(1065, 205, "SPK1 (L / mono)", size=11, anchor="middle", color=MUTED)
    s.line(990, 130, 1040, 130)
    s.line(990, 170, 1040, 170)

    # ---- U5 MAX98357A + J4 SPK2 (digital 2) ----
    part(
        s,
        1250,
        70,
        170,
        190,
        "U5",
        "MAX98357AETE+T",
        left=[("VDD", 90), ("BCLK", 120), ("LRCLK", 150), ("DIN", 180), ("SD_MODE", 215), ("GAIN", 242)],
        right=[("OUTP", 130), ("OUTN", 170)],
    )
    label_stub(s, 1250, 90, "VBUS")
    for y, name in [(120, "I2S_BCLK"), (150, "I2S_LRC"), (180, "I2S_DOUT")]:
        label_stub(s, 1250, y, name)
    s.line(1250, 215, 1230, 215)
    res_h(s, 1200, 1230, 215)
    s.line(1200, 215, 1185, 215)
    net(s, 1181, 215, "VBUS", anchor="end")
    s.text(1215, 205, "R31", size=10, anchor="middle", color=MUTED)
    s.line(1250, 242, 1235, 242)
    no_connect(s, 1235, 242)
    s.text(1335, 252, "C10 10µF + C11 100nF", size=10, anchor="middle", color=MUTED)
    s.line(1335, 260, 1335, 268)
    ground(s, 1335, 268)
    part(s, 1470, 115, 50, 70, "J4", "", left=[("1", 130), ("2", 170)])
    s.text(1495, 205, "SPK2 (R / mono)", size=11, anchor="middle", color=MUTED)
    s.line(1420, 130, 1470, 130)
    s.line(1420, 170, 1470, 170)

    # ---- U6 PCM5102A DAC + J5 jack + J6 header (analog 1 and 2) ----
    u6_left = [
        ("AVDD", 350),
        ("DVDD", 375),
        ("CPVDD", 400),
        ("BCK", 430),
        ("LRCK", 455),
        ("DIN", 480),
        ("XSMT", 510),
        ("SCK", 540),
        ("FMT", 560),
        ("FLT", 580),
        ("DEMP", 600),
    ]
    part(
        s,
        1150,
        330,
        150,
        300,
        "U6",
        "PCM5102APWR",
        left=u6_left,
        right=[("OUTL", 430), ("OUTR", 500), ("AGND/DGND", 600)],
    )
    s.line(1150, 350, 1120, 350)
    s.line(1120, 350, 1120, 400)
    s.line(1150, 375, 1120, 375)
    s.line(1150, 400, 1120, 400)
    dot(s, 1120, 375)
    s.line(1120, 350, 1120, 322)
    s.rect(1113, 292, 14, 30, fill="#94a3b8", stroke=INK, width=1.5, rx=3)
    s.text(1104, 311, "FB1", size=10, anchor="end", color=MUTED)
    s.line(1120, 292, 1120, 280)
    net(s, 1120, 270, "3V3", anchor="middle")
    for y, name in [(430, "I2S_BCLK"), (455, "I2S_LRC"), (480, "I2S_DOUT")]:
        label_stub(s, 1150, y, name, length=60)
    s.line(1150, 510, 1125, 510)
    res_h(s, 1095, 1125, 510)
    s.line(1095, 510, 1080, 510)
    net(s, 1076, 510, "3V3", anchor="end")
    s.text(1110, 500, "R34 10k", size=10, anchor="middle", color=MUTED)
    s.polyline([(1150, 540), (1130, 540), (1130, 600), (1150, 600)])
    for y in (560, 580):
        s.line(1150, y, 1130, y)
        dot(s, 1130, y)
    s.line(1130, 600, 1130, 615)
    ground(s, 1130, 615)
    s.line(1300, 600, 1320, 600)
    ground(s, 1320, 600)
    s.text(1225, 648, "C12–C14 100nF at AVDD/DVDD/CPVDD, C15 10µF AVDD,", size=10, anchor="middle", color=MUTED)
    s.text(1225, 662, "C16 1µF LDOO, C17/C18 2.2µF CAPP–CAPM / VNEG", size=10, anchor="middle", color=MUTED)
    for y, side, rref, cref in [(430, "L", "R32", "C19"), (500, "R", "R33", "C20")]:
        s.line(1300, y, 1320, y)
        res_h(s, 1320, 1350, y)
        s.text(1335, y - 9, f"{rref} 470Ω", size=10, anchor="middle", color=MUTED)
        s.line(1350, y, 1420, y)
        dot(s, 1370, y)
        cap_v(s, 1370, y)
        ground(s, 1370, y + 30)
        s.text(1380, y + 24, f"{cref} 2.2nF", size=10, color=MUTED)
        wire_label(s, 1405, y, f"LINE_{side}")
    part(s, 1440, 400, 90, 80, "J5", "", left=[("T (L)", 420), ("R (R)", 445), ("S", 470)])
    s.text(1485, 494, "LINE 3.5 mm", size=11, anchor="middle", color=MUTED)
    s.line(1420, 430, 1430, 430)
    s.line(1430, 430, 1430, 420)
    s.line(1430, 420, 1440, 420)
    s.polyline([(1420, 500), (1432, 500), (1432, 445), (1440, 445)])
    s.line(1440, 470, 1436, 470)
    part(s, 1440, 520, 90, 90, "J6", "", left=[("1 L", 540), ("2 GND", 565), ("3 R", 590)])
    s.text(1485, 624, "LINE header (XH-3)", size=11, anchor="middle", color=MUTED)
    label_stub(s, 1440, 540, "LINE_L", length=18)
    label_stub(s, 1440, 590, "LINE_R", length=18)
    s.line(1440, 565, 1425, 565)
    ground(s, 1425, 565)
    s.line(1436, 470, 1436, 482)
    ground(s, 1436, 482)

    # ---- J2 microSD ----
    part(
        s,
        820,
        320,
        170,
        220,
        "J2",
        "microSD 1040310811",
        left=[("DAT3/CS", 340), ("CMD", 370), ("CLK", 400), ("DAT0", 430), ("DAT1", 470), ("DAT2", 500)],
        right=[("VDD", 350), ("VSS", 390)],
    )
    for y, name in [(340, "SD_CS"), (370, "SD_MOSI"), (400, "SD_SCK"), (430, "SD_MISO")]:
        s.line(680, y, 820, y)
        wire_label(s, 750, y, name)
    for y, ref in [(470, "R7"), (500, "R8")]:
        s.line(820, y, 800, y)
        res_h(s, 770, 800, y)
        s.line(770, y, 755, y)
        net(s, 751, y, "3V3", anchor="end")
        s.text(785, y - 9, f"{ref} 10k", size=10, anchor="middle", color=MUTED)
    s.line(990, 350, 1020, 350)
    net(s, 1024, 350, "3V3")
    s.line(990, 390, 1010, 390)
    ground(s, 1010, 390)
    s.text(820, 560, "R4–R6 10k pull-ups to 3V3 on CS, CMD, DAT0", size=11, color=MUTED)
    s.text(820, 576, "C8 10µF + C9 100nF at VDD", size=11, color=MUTED)

    # Status LEDs: D1 red = powered (3V3 present), D2 green = firmware running (GPIO46)
    s.text(720, 612, "Status LEDs (visible through the enclosure lid)", size=12, weight="bold")
    s.polyline([(680, 600), (700, 600), (700, 640), (790, 640)])
    wire_label(s, 745, 640, "STATUS")
    res_h(s, 790, 820, 640)
    s.text(805, 631, "R35 1k", size=10, anchor="middle", color=MUTED)
    s.line(820, 640, 835, 640)
    led_h(s, 835, 640, "#22c55e")
    s.text(850, 665, "D2 green", size=10, anchor="middle", color=MUTED)
    s.line(865, 640, 885, 640)
    ground(s, 885, 640)
    net(s, 935, 640, "3V3")
    s.line(965, 640, 975, 640)
    res_h(s, 975, 1005, 640)
    s.text(990, 631, "R10 1k", size=10, anchor="middle", color=MUTED)
    s.line(1005, 640, 1020, 640)
    led_h(s, 1020, 640, "#ef4444")
    s.text(1035, 665, "D1 red", size=10, anchor="middle", color=MUTED)
    s.line(1050, 640, 1070, 640)
    ground(s, 1070, 640)
    s.text(
        720, 690, "GPIO46 is a strapping pin; D2 to GND only pulls it low, its normal boot level.", size=11, color=MUTED
    )

    port_table(s, 40, 720)

    notes = [
        "Net labels with the same name are connected (VBUS = 5 V from USB-C, 3V3 = LDO output).",
        "Route USB_DP/USB_DN as a 90 Ω differential pair with U4 right at J1. Tie J1's two D+ pins together, and its two D− pins.",
        "Audio: one I2S bus to U2, U5 and U6. Digital: U2 → J3 SPK1, U5 → J4 SPK2 (R9/R31 on SD_MODE pick left, right or (L+R)/2;",
        "values from the MAX98357A SD_MODE table). Analog: U6 → J5 jack + J6 header, left and right at line level.",
        "`output mono` plays (L+R)/2 on every output, `output stereo` plays left and right. Fit only the outputs a build needs.",
        "10 LED button ports use all 20 free GPIOs (no resistor-ID expansion). GPIOs are BUTTON_n / LED_n in firmware/Darko_MP3_Firmware_Source/config.h.",
        "p10 is on UART0 (GPIO43/44): custom PCB only. Its LED glows during the ROM boot log after reset.",
        "D1 (red) is on whenever 3V3 is up. D2 (green, GPIO46) is on while the firmware runs and blinks after an error.",
    ]
    for i, n in enumerate(notes):
        s.text(720, 740 + i * 20, n, size=12, color=MUTED)
    s.save(OUT_DIR / "schematic_wiring.svg")


if __name__ == "__main__":
    breadboard()
    schematic()
