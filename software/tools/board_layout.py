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

WIDTH = 100.0  # x
HEIGHT = 75.0  # y
THICKNESS = 1.6
NOTCH = 8.5  # square corner notches: room for the enclosure's lid-screw bosses
FILLET = 1.0  # radius on every outline corner (router bit)
HOLE_D = 3.2  # M3 clearance
HOLE_PAD_D = 6.0  # keep copper and parts out of this circle

# PCB mounting holes: M3 screws into the enclosure's bottom standoffs.
HOLES = [("H1", 14.0, 6.0), ("H2", 86.0, 6.0), ("H3", 96.5, 63.0), ("H4", 6.0, 62.0)]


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
    """A connector the enclosure gives access to.

    edge     left / right / top / bottom: side-entry, mating face flush with that board edge,
             plugged in through the enclosure wall.
             up: vertical (top-entry), plugged in from above through the lid's connector block.
    center   edge connectors: position along the edge (y for left/right, x for top/bottom);
             up connectors: x of the body centre (cy gives y)
    width    body length (along the edge, or along x for up connectors)
    depth    body depth (into the board, or along y for up connectors)
    height   body height above the PCB
    opening  edge connectors: wall opening (width along the edge, height); up connectors: None
             (the lid opening is the body outline plus clearance)
    axis     edge connectors: height of the opening's centre above the PCB top
    label    text on the silkscreen overlay
    io       signal direction seen from the board: in, out or both (the overlay's triangles)
    tht      True if it has through-hole pins under the board (keep the keyhole pockets away)
    round    True = round wall opening of diameter opening[0]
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
    io: str = "both"
    tht: bool = True
    round: bool = False
    cy: float = 0.0

    def rect(self):
        """Footprint rectangle on the board (x0, y0, x1, y1)."""
        if self.edge == "up":
            return (
                self.center - self.width / 2,
                self.cy - self.depth / 2,
                self.center + self.width / 2,
                self.cy + self.depth / 2,
            )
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


def ph_width(pins):
    """JST PH body length: (n - 1) x 2.00 mm + 3.9 mm."""
    return (pins - 1) * 2.0 + 3.9


# Side-entry JST headers on the back edge (S#B-XH-A, S2B-PH-K-S) and vertical button headers (B4B-XH-A).
# Verify against the JST drawings.
XH_SIDE_DEPTH, XH_SIDE_HEIGHT = 11.5, 7.5
PH_SIDE_DEPTH, PH_SIDE_HEIGHT = 8.0, 6.0
XH_DEPTH, XH_HEIGHT = 5.75, 9.8

# Connector block: the ten button headers in two rows of five, under one solid block in the lid.
# Labels go above the back row (1-5) and below the front row (6-10), so the rows can sit close together.
# One gap sets the overlay's rhythm: between the two rows of openings, between each button label and its
# opening, between the 1-5 labels and the LED/switch labels, between those labels, and between the audio
# labels on the back edge. Everything else is placed so the labels line up (see below).
OPEN_CLEAR = 0.25  # lid opening = header outline + this all round
OVERLAY_GAP = 1.5  # mm; also the plastic between the two rows of openings (at least 1.5)
LABEL_BOX_H = 4.6  # button label box height (outer edge of its outline)
PILL_H = 4.4  # LED/switch label height (outer edge of its outline: ring 2 x 2.05 + 0.3 line)
# The array sits clear of the microSD socket on the left edge (its body ends at x = 14).
BLOCK_COLUMNS = [22.0 + 16.0 * k for k in range(5)]
_OPEN_H = XH_DEPTH + 2 * OPEN_CLEAR
LABEL_BOX_W = xh_width(4) + 2 * OPEN_CLEAR  # = the opening width; button label boxes match it

# Placement, optimised for the PCB (the overlay labels follow the parts):
# - U1 in the top-left corner, antenna on the back edge, 10 mm clear of the corner case screw. Its USB pins
#   (GPIO19/20) are on the lower left of the module, so USB-C (J1) sits just below-left of it: short USB pair.
# - microSD (J2) on the same left edge below J1: short SPI lines to the module.
# - Line outs (J5 jack, J6 header) on the back edge right of U1, next to the DAC (U6) that drives them.
# - Speaker connectors (J3, J4) further right with their amplifiers (U2, U5) directly behind them, so the
#   class-D outputs stay short and away from the line-level audio and the antenna.
U1_X0 = NOTCH / 2 + 10.0 + 0.25  # antenna keep-out 10 mm (+ margin) from the top-left case screw
# The audio labels on the overlay are AUDIO_TAB_LEN long; the group is shifted so SPK R's right edge lines up
# with the right edge of button column 5 (and the LED/switch row above it). Spacing within the group:
# line outs together, speakers together.
AUDIO_TAB_LEN = 13.2
_AUDIO_RIGHT = BLOCK_COLUMNS[-1] + LABEL_BOX_W / 2
AUDIO_X = [_AUDIO_RIGHT - AUDIO_TAB_LEN / 2 - d for d in (43.0, 29.0, 14.5, 0.0)]  # J5, J6, J3, J4
ROW_BUTTONS_1_5 = 29.0
ROW_BUTTONS_6_10 = ROW_BUTTONS_1_5 - _OPEN_H - OVERLAY_GAP


def _up(ref, x, y, width, depth, height, label, part, io):
    return Connector(ref, "up", x, width, depth, height, None, 0.0, label, part, io=io, cy=y)


CONNECTORS = [
    # Left edge (service side): power/USB and the SD card, side-entry through the wall
    Connector("J1", "left", 46.0, 8.94, 7.35, 3.26, (13.0, 7.0), 1.63, "5V DC", "USB4105-GF-A (USB-C)", io="in"),
    Connector("J2", "left", 26.0, 15.0, 14.0, 2.0, (12.5, 2.4), 1.0, "MICRO SD CARD", "1040310811 (verify)", tht=False),
    # Back edge: every audio output, side-entry through the wall
    Connector(
        "J5",
        "top",
        AUDIO_X[0],
        6.0,
        12.0,
        5.0,
        (9.0, 9.0),
        2.5,
        "LINE OUT",
        "SJ-3523-SMT (verify)",
        io="out",
        tht=False,
        round=True,
    ),
    Connector(
        "J6",
        "top",
        AUDIO_X[1],
        xh_width(3),
        XH_SIDE_DEPTH,
        XH_SIDE_HEIGHT,
        (11.5, 8.5),
        3.75,
        "L G R",
        "S3B-XH-A",
        io="out",
    ),
    Connector(
        "J3",
        "top",
        AUDIO_X[2],
        ph_width(2),
        PH_SIDE_DEPTH,
        PH_SIDE_HEIGHT,
        (8.0, 7.0),
        3.0,
        "SPK L",
        "S2B-PH-K-S",
        io="out",
    ),
    Connector(
        "J4",
        "top",
        AUDIO_X[3],
        ph_width(2),
        PH_SIDE_DEPTH,
        PH_SIDE_HEIGHT,
        (8.0, 7.0),
        3.0,
        "SPK R",
        "S2B-PH-K-S",
        io="out",
    ),
]
for _k in range(10):
    _y = ROW_BUTTONS_1_5 if _k < 5 else ROW_BUTTONS_6_10
    CONNECTORS.append(
        _up(f"J{7 + _k}", BLOCK_COLUMNS[_k % 5], _y, xh_width(4), XH_DEPTH, XH_HEIGHT, str(1 + _k), "B4B-XH-A", "both")
    )

BUTTON_PORTS = [c for c in CONNECTORS if c.ref in {f"J{n}" for n in range(7, 17)}]
BLOCK_CONNECTORS = [c for c in CONNECTORS if c.edge == "up"]

# Parts the enclosure reaches through the lid: one row of four equal labels, one gap above the 1-5
# labels, running from the left edge of the column 1 opening to the right edge of column 5. Each label
# ends in its hole (its ring is PILL_H across), so the part sits PILL_H / 2 in from the label's right end.
_ROW_X0 = BLOCK_COLUMNS[0] - LABEL_BOX_W / 2
_ROW_X1 = BLOCK_COLUMNS[-1] + LABEL_BOX_W / 2
PILL_LEN = (_ROW_X1 - _ROW_X0 - 3 * OVERLAY_GAP) / 4
FEATURE_Y = round(ROW_BUTTONS_1_5 + _OPEN_H / 2 + OVERLAY_GAP + LABEL_BOX_H + OVERLAY_GAP + PILL_H / 2, 3)
FEATURE_X = [round(_ROW_X0 + (k + 1) * PILL_LEN + k * OVERLAY_GAP - PILL_H / 2, 3) for k in range(4)]


def _centred(ref, x, y, w, h, height, note):
    return Part(ref, x - w / 2, y - h / 2, x + w / 2, y + h / 2, height, note)


# Left to right: POWER, STATUS, BOOT, RESET
LED_POWER = _centred("D1", FEATURE_X[0], FEATURE_Y, 1.6, 0.8, 0.8, "PWR, red (3V3)")
LED_STATUS = _centred("D2", FEATURE_X[1], FEATURE_Y, 1.6, 0.8, 0.8, "STATUS, green (GPIO46)")
SW_BOOT = _centred("SW2", FEATURE_X[2], FEATURE_Y, 5.2, 5.2, 1.5, "BOOT (TS-1187A, 5.1 x 5.1 mm)")
SW_RESET = _centred("SW3", FEATURE_X[3], FEATURE_Y, 5.2, 5.2, 1.5, "RESET")

# Other parts (for the outline drawing and the clearance checks)
U1 = Part("U1", U1_X0, HEIGHT - 25.5, U1_X0 + 18.0, HEIGHT - 6.0, 3.1, "ESP32-S3-WROOM-1")
ANTENNA = Part("ANT", U1_X0, HEIGHT - 6.0, U1_X0 + 18.0, HEIGHT, 3.1, "antenna keep-out")
OTHER_PARTS = [
    U1,
    Part("U6", AUDIO_X[1] - 1.35 - 3.25, 49.75, AUDIO_X[1] - 1.35 + 3.25, 54.25, 1.2),  # clear of J5's 17 mm body
    Part("U2", AUDIO_X[2] - 1.5, 60.0, AUDIO_X[2] + 1.5, 63.0, 0.8),  # right behind J3
    Part("U5", AUDIO_X[3] - 1.5, 60.0, AUDIO_X[3] + 1.5, 63.0, 0.8),  # right behind J4
    Part("U3", 9.0, 38.5, 12.5, 41.5, 1.1),  # LDO beside J1, between it and U1
    Part("U4", 9.0, 47.5, 12.5, 50.5, 1.1),  # USB ESD right at J1
]
for _c in BUTTON_PORTS:  # each port's MOSFET just outside its header: behind the back row, in front of the front row
    _s = 1 if _c.cy == ROW_BUTTONS_1_5 else -1
    _q0, _q1 = sorted((_c.cy + _s * 4.5, _c.cy + _s * 7.5))
    OTHER_PARTS.append(Part("Q" + str(int(_c.ref[1:]) - 6), _c.center - 1.5, _q0, _c.center + 1.5, _q1, 1.1))

ALL_PARTS = OTHER_PARTS + [SW_BOOT, SW_RESET, LED_POWER, LED_STATUS]

# The 3D-printed mock-up (docs/images/models/darko_board.stl): parts at least this tall are blocks on the
# board; shorter ones are left off and printed flat on its paper board sticker (make_mockup_prints.py).
MODEL_MIN_HEIGHT = 1.5


def modelled(height):
    """True if a part this tall is a block on the 3D-printed mock-up board."""
    return height >= MODEL_MIN_HEIGHT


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


def tallest(include_block=False):
    """Tallest thing on the board, mm above the PCB top. The block's JST headers stand in the lid's
    openings, so they only count with include_block=True."""
    conns = [c for c in CONNECTORS if include_block or c.edge != "up"]
    return max([c.height for c in conns] + [p.height for p in ALL_PARTS])
