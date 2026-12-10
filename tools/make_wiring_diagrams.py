"""Generate the wiring diagrams in docs/images/.

  breadboard_wiring.svg  ESP32-S3-DevKitC-1 prototype on a breadboard
  schematic_wiring.svg   custom PCB, the reference for the Altium schematic

Pin numbers must match src/config.h. Run:  python tools/make_wiring_diagrams.py
"""
from pathlib import Path

from svgkit import INK, MUTED, Svg

OUT_DIR = Path(__file__).resolve().parent.parent / "docs" / "images"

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


def breadboard():
    s = Svg(1000, 740)
    s.text(30, 38, "Darko MP3 Board: breadboard prototype wiring", size=20, weight="bold")
    s.text(30, 60, "ESP32-S3-DevKitC-1 + MAX98357A I2S amp + microSD breakout. "
           "Pins are logical, so follow the silkscreen labels on each board.", size=13, color=MUTED)

    # Wires: (color, legend, from_y on ESP32 right edge, to_y on module left edge)
    wires = [
        (C_5V, "5V", 130, 130), (C_GND, "GND", 162, 162),
        ("#2563eb", "BCLK: GPIO4", 194, 194), ("#0891b2", "LRC: GPIO5", 226, 226),
        ("#7c3aed", "DIN: GPIO6", 258, 258),
        (C_3V3, "3V3", 340, 340), (C_GND, None, 372, 372),
        ("#16a34a", "CS: GPIO10", 404, 404), ("#ca8a04", "MOSI: GPIO11", 436, 436),
        ("#db2777", "SCK: GPIO12", 468, 468), ("#0d9488", "MISO: GPIO13", 500, 500),
    ]
    for color, _, y1, y2 in wires:
        s.line(520, y1, 660, y2, color=color, width=4)

    # Button wires (left side of ESP32)
    c_btn = "#65a30d"
    s.line(330, 450, 230, 450, color=c_btn, width=4)
    s.line(330, 490, 230, 490, color=C_GND, width=4)

    # Speaker wires
    s.polyline([(830, 150), (855, 150), (855, 160), (890, 160)], color="#475569", width=4)
    s.polyline([(830, 190), (855, 190), (855, 180), (890, 180)], color="#475569", width=4)

    # ESP32-S3-DevKitC-1
    s.text(330, 80, "ESP32-S3-DevKitC-1", size=15, weight="bold")
    bb_module(s, 330, 90, 190, 470,
              left=[("GPIO7", 450), ("GND", 490)],
              right=[("5V", 130), ("GND", 162), ("GPIO4", 194), ("GPIO5", 226), ("GPIO6", 258),
                     ("3V3", 340), ("GND", 372), ("GPIO10", 404), ("GPIO11", 436),
                     ("GPIO12", 468), ("GPIO13", 500)],
              fill="#1e293b", stroke="#0f172a", pin_text="#f8fafc")
    s.rect(368, 150, 82, 120, fill="#94a3b8", stroke="#cbd5e1", width=1.5, rx=3)
    s.text(409, 205, "ESP32-S3", size=12, anchor="middle", weight="bold", color="#0f172a")
    s.text(409, 222, "WROOM-1", size=11, anchor="middle", color="#0f172a")
    s.rect(395, 560, 60, 22, fill="#cbd5e1", stroke="#475569", width=1.5, rx=4)
    s.text(425, 600, "USB: power + upload", size=12, anchor="middle", color=MUTED)

    # MAX98357A
    s.text(660, 100, "MAX98357A I2S amp", size=15, weight="bold")
    bb_module(s, 660, 110, 170, 170,
              left=[("VIN", 130), ("GND", 162), ("BCLK", 194), ("LRC", 226), ("DIN", 258)],
              right=[("+", 150), ("−", 190), ("GAIN (nc)", 236), ("SD (nc)", 262)],
              fill="#dbeafe", stroke="#1e40af")

    # Speaker icon
    s.rect(890, 150, 14, 40, fill="#64748b", stroke="#334155", width=1.5)
    s.polygon([(904, 150), (934, 128), (934, 212), (904, 190)], fill="#94a3b8", stroke="#334155", width=1.5)
    s.text(912, 235, "Speaker", size=13, anchor="middle", weight="bold")
    s.text(912, 252, "4–8 Ω, ≥ 2 W", size=12, anchor="middle", color=MUTED)

    # microSD breakout
    s.text(660, 312, "microSD breakout (SPI)", size=15, weight="bold")
    bb_module(s, 660, 320, 170, 200,
              left=[("VCC", 340), ("GND", 372), ("CS", 404), ("MOSI", 436), ("SCK", 468), ("MISO", 500)],
              right=[], fill="#dcfce7", stroke="#166534")
    s.rect(745, 395, 70, 90, fill="#e5e7eb", stroke="#6b7280", width=1.5, rx=4)
    s.text(780, 445, "card", size=12, anchor="middle", color=MUTED)

    # Push button
    s.rect(170, 440, 60, 60, fill="#e5e7eb", stroke="#334155", width=2, rx=4)
    s.circle(200, 470, 17, fill="#475569")
    s.text(200, 525, "Push button", size=13, anchor="middle", weight="bold")
    s.text(200, 542, "short = restart, hold = stop", size=12, anchor="middle", color=MUTED)

    # Legend
    legend = [(c, n) for c, n, _, _ in wires if n] + [(c_btn, "Button: GPIO7")]
    for i, (color, name) in enumerate(legend):
        x = 30 + (i % 6) * 160
        y = 630 + (i // 6) * 26
        s.line(x, y, x + 26, y, color=color, width=4)
        s.text(x + 34, y + 4, name, size=12)

    notes = [
        "• Power the DevKitC-1 from USB. MAX98357A VIN goes to 5V for full output power.",
        "• If your microSD breakout has its own 3.3 V regulator or level shifter, wire its VCC to 5V instead of 3V3.",
        "• Leave MAX98357A GAIN and SD unconnected (9 dB gain, board-default mono). Card: FAT32, one .mp3 in the root.",
    ]
    for i, n in enumerate(notes):
        s.text(30, 690 + i * 18, n, size=12, color=MUTED)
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


def schematic():
    s = Svg(1120, 730)
    s.text(30, 32, "Darko MP3 Board: schematic wiring (custom PCB)", size=20, weight="bold")
    s.text(560, 32, "Reference for the Altium schematic · parts in hardware/BOM.csv · pins = src/config.h",
           size=12, color=MUTED)

    # ---- J1 USB-C ----
    part(s, 40, 150, 120, 190, "J1", "USB-C",
         right=[("VBUS", 170), ("D+", 205), ("D−", 235), ("CC1", 265), ("CC2", 295), ("GND", 320)])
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
    left_pins = [("3V3", 100), ("GPIO20 (USB D+)", 205), ("GPIO19 (USB D−)", 235), ("EN", 330),
                 ("GPIO0", 420), ("GPIO7", 500), ("GND", 590)]
    right_pins = [("GPIO4", 120), ("GPIO5", 150), ("GPIO6", 180), ("GPIO10", 340),
                  ("GPIO11", 370), ("GPIO12", 400), ("GPIO13", 430), ("GPIO8", 600)]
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

    # BOOT and PLAY buttons
    for y, label, netname in [(420, "SW2 BOOT", "BOOT"), (500, "SW1 PLAY", "BTN_PLAY")]:
        s.line(300, y, 460, y)
        wire_label(s, 400, y, netname)
        switch_v(s, 300, y)
        ground(s, 300, y + 40)
        s.text(290, y + 25, label, size=11, anchor="end", weight="bold")

    s.line(460, 590, 430, 590)
    ground(s, 430, 590)

    # ---- U2 MAX98357A ----
    part(s, 820, 70, 170, 190, "U2", "MAX98357AETE+T",
         left=[("VDD", 90), ("BCLK", 120), ("LRCLK", 150), ("DIN", 180), ("SD_MODE", 215), ("GAIN", 242)],
         right=[("OUTP", 130), ("OUTN", 170)])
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

    # ---- J3 speaker ----
    part(s, 1040, 115, 50, 70, "J3", "", left=[("1", 130), ("2", 170)])
    s.text(1065, 205, "Speaker", size=11, anchor="middle", color=MUTED)
    s.line(990, 130, 1040, 130)
    s.line(990, 170, 1040, 170)

    # ---- J2 microSD ----
    part(s, 820, 320, 170, 220, "J2", "microSD 1040310811",
         left=[("DAT3/CS", 340), ("CMD", 370), ("CLK", 400), ("DAT0", 430), ("DAT1", 470), ("DAT2", 500)],
         right=[("VDD", 350), ("VSS", 390)])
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

    # GPIO8 spare
    s.line(680, 600, 700, 600)
    no_connect(s, 700, 600)
    s.text(712, 604, "spare: card-detect (optional)", size=11, color=MUTED)

    notes = [
        "Net labels with the same name are connected (VBUS = 5 V from USB-C, 3V3 = LDO output).",
        "Route USB_DP/USB_DN as a 90 Ω differential pair with U4 right at J1. Tie J1's two D+ pins together, and its two D− pins.",
        "U2 runs from VBUS for full output power. Check the R9 value against the MAX98357A SD_MODE table for (L+R)/2 mono.",
    ]
    for i, n in enumerate(notes):
        s.text(30, 668 + i * 18, n, size=12, color=MUTED)
    s.save(OUT_DIR / "schematic_wiring.svg")


if __name__ == "__main__":
    breadboard()
    schematic()
