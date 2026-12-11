"""Board layout: the one place that says where everything on the PCB is.

Read by make_board_outline.py (DXF + outline drawing), make_enclosure.py
(enclosure model, fit checks, mechanical drawings, silkscreen overlay) and the
docs. Millimetres; origin (0, 0) = bottom-left corner of the board, component
side up, +y towards the top edge (the edge with the ESP32 antenna).

Connector sizes marked "verify" come from typical catalogue drawings. Check them
against the datasheet of the exact part before ordering an enclosure print.
"""

from dataclasses import dataclass

# ---- Board ----------------------------------------------------------------------

WIDTH = 116.0  # x
HEIGHT = 75.0  # y
THICKNESS = 1.6
NOTCH = 8.5  # square corner notches: room for the enclosure's lid-screw bosses
FILLET = 1.0  # radius on every outline corner (router bit)
HOLE_D = 3.2  # M3 clearance
HOLE_PAD_D = 6.0  # keep copper and parts out of this circle

# PCB mounting holes: M3 screws into the enclosure's bottom standoffs.
HOLES = [("H1", 5.5, 12.5), ("H2", 90.0, 20.0), ("H3", 97.0, 69.0), ("H4", 6.0, 58.0)]


@dataclass
class Part:
    """A component's footprint on the board: rectangle x0..x1, y0..y1, height above the PCB."""

    ref: str
    x0: float
    y0: float
    x1: float
    y1: float
    height: float
    note: str = ""


@dataclass
class Connector:
    """An edge connector, mating side facing out through the enclosure wall.

    edge     left / right / top / bottom
    center   position along that edge (y for left/right, x for top/bottom)
    width    body length along the edge
    depth    body depth into the board from the edge
    height   body height above the PCB
    opening  wall opening (width along the edge, height) for the mating plug
    axis     height of the opening's centre above the PCB top
    round    True = round opening of diameter opening[0]
    label    text on the silkscreen overlay next to it
    """

    ref: str
    edge: str
    center: float
    width: float
    depth: float
    height: float
    opening: tuple
    axis: float
    label: str
    part: str = ""
    round: bool = False

    def rect(self):
        """Footprint rectangle on the board (x0, y0, x1, y1)."""
        a0, a1 = self.center - self.width / 2, self.center + self.width / 2
        if self.edge == "left":
            return 0.0, a0, self.depth, a1
        if self.edge == "right":
            return WIDTH - self.depth, a0, WIDTH, a1
        if self.edge == "bottom":
            return a0, 0.0, a1, self.depth
        return a0, HEIGHT - self.depth, a1, HEIGHT


def xh_width(pins):
    """JST XH body length: (n - 1) x 2.50 mm + 4.9 mm."""
    return (pins - 1) * 2.5 + 4.9


# Side-entry JST headers (verify against the JST drawing for S#B-XH-A / S#B-PH-K-S).
XH_SIDE_DEPTH, XH_SIDE_HEIGHT = 11.5, 7.5
PH_SIDE_DEPTH, PH_SIDE_HEIGHT = 8.0, 6.0

BUTTON_CENTERS_BOTTOM = [16.5 + 15.5 * k for k in range(6)]  # p1-p6
BUTTON_CENTERS_RIGHT = [15.0, 30.0, 45.0, 60.0]  # p7-p10

CONNECTORS = [
    # Left edge (service side): power/USB and the SD card
    Connector("J1", "left", 21.0, 8.94, 7.35, 3.26, (13.0, 7.0), 1.63, "5V DC", "USB4105-GF-A (USB-C)"),
    Connector("J2", "left", 41.5, 15.0, 14.0, 2.0, (12.5, 2.4), 1.0, "MICRO SD CARD", "1040310811 (verify)"),
    # Top edge: audio. Analog line out, then the two digital speaker outputs.
    Connector("J5", "top", 14.0, 6.0, 12.0, 5.0, (9.0, 9.0), 2.5, "LINE", "SJ-3523-SMT (verify)", round=True),
    Connector("J6", "top", 27.0, xh_width(3), XH_SIDE_DEPTH, XH_SIDE_HEIGHT, (11.5, 8.5), 3.75, "L G R", "S3B-XH-A"),
    Connector("J3", "top", 39.0, 5.9, PH_SIDE_DEPTH, PH_SIDE_HEIGHT, (8.0, 7.0), 3.0, "L", "S2B-PH-K-S"),
    Connector("J4", "top", 49.0, 5.9, PH_SIDE_DEPTH, PH_SIDE_HEIGHT, (8.0, 7.0), 3.0, "R", "S2B-PH-K-S"),
]
for _k, _c in enumerate(BUTTON_CENTERS_BOTTOM):
    CONNECTORS.append(
        Connector(
            f"J{7 + _k}",
            "bottom",
            _c,
            xh_width(4),
            XH_SIDE_DEPTH,
            XH_SIDE_HEIGHT,
            (13.0, 8.5),
            3.75,
            str(1 + _k),
            "S4B-XH-A",
        )
    )
for _k, _c in enumerate(BUTTON_CENTERS_RIGHT):
    CONNECTORS.append(
        Connector(
            f"J{13 + _k}",
            "right",
            _c,
            xh_width(4),
            XH_SIDE_DEPTH,
            XH_SIDE_HEIGHT,
            (13.0, 8.5),
            3.75,
            str(7 + _k),
            "S4B-XH-A",
        )
    )

# Parts the enclosure reaches through the lid
SW_BOOT = Part("SW2", 84.0, 60.0, 89.2, 65.2, 1.5, "BOOT (PTS526, 5.2 x 5.2 mm)")
SW_RESET = Part("SW3", 84.0, 52.0, 89.2, 57.2, 1.5, "RESET")
LED_POWER = Part("D1", 91.2, 62.6, 92.8, 63.4, 0.8, "PWR, red (3V3)")
LED_STATUS = Part("D2", 91.2, 57.1, 92.8, 57.9, 0.8, "STATUS, green (GPIO46)")

# Other parts (for the outline drawing and the clearance check)
U1 = Part("U1", 62.0, HEIGHT - 25.5, 80.0, HEIGHT - 6.0, 3.1, "ESP32-S3-WROOM-1")
ANTENNA = Part("ANT", 62.0, HEIGHT - 6.0, 80.0, HEIGHT, 3.1, "antenna keep-out")
OTHER_PARTS = [
    U1,
    Part("U2", 36.5, 62.0, 39.5, 65.0, 0.8),
    Part("U5", 46.5, 62.0, 49.5, 65.0, 0.8),
    Part("U6", 22.5, 57.5, 29.0, 62.0, 1.2),
    Part("U3", 9.0, 16.5, 12.5, 19.5, 1.1),
    Part("U4", 9.0, 22.5, 12.5, 25.5, 1.1),
]
for _k, _c in enumerate(BUTTON_CENTERS_BOTTOM):
    OTHER_PARTS.append(Part(f"Q{1 + _k}", _c - 1.5, XH_SIDE_DEPTH + 1.0, _c + 1.5, XH_SIDE_DEPTH + 4.0, 1.1))
for _k, _c in enumerate(BUTTON_CENTERS_RIGHT):
    OTHER_PARTS.append(
        Part(f"Q{7 + _k}", WIDTH - XH_SIDE_DEPTH - 4.0, _c - 1.5, WIDTH - XH_SIDE_DEPTH - 1.0, _c + 1.5, 1.1)
    )

ALL_PARTS = OTHER_PARTS + [SW_BOOT, SW_RESET, LED_POWER, LED_STATUS]


def outline():
    """Board outline as (x, y) vertices, counter-clockwise, before filleting."""
    w, h, n = WIDTH, HEIGHT, NOTCH
    return [
        (n, 0),
        (w - n, 0),
        (w - n, n),
        (w, n),
        (w, h - n),
        (w - n, h - n),
        (w - n, h),
        (n, h),
        (n, h - n),
        (0, h - n),
        (0, n),
        (n, n),
    ]


def tallest():
    """Tallest thing on the board, mm above the PCB top."""
    return max([c.height for c in CONNECTORS] + [p.height for p in ALL_PARTS])
