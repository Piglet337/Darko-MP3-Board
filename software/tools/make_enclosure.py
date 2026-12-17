"""Darko MP3 Board enclosure: 3D model, fit checks, mechanical drawings and silkscreen overlay.

Two printed PLA parts screwed together: a bottom tray (floor, walls with every
port opening, PCB standoffs, keyhole slots, rubber-foot recesses) and a top
(lid with BOOT/RESET pinholes, PWR/STATUS light windows and a recess for the
silkscreened overlay sheet). Everything is placed from software/tools/board_layout.py.

The model is one CSG description (boxes, rounded boxes, cylinders, unions,
differences) written out three ways, so the formats can't disagree:
  hardware/enclosure/manufacturing/*.step   CadQuery (Fusion 360, SolidWorks, Altium 3D)
  hardware/enclosure/manufacturing/*.stl    CadQuery (slicer; the top is flipped lid-down for printing)
  hardware/enclosure/manufacturing/darko_enclosure.scad   OpenSCAD

Drawings: hardware/enclosure/engineering/drawings/*.svg; 3D and exploded renders: docs/images/renders/;
STL models of the board and the exploded assembly: docs/images/models/.
Overlay artwork at 1:1:
hardware/enclosure/manufacturing/silkscreen_overlay.svg.

Run:  python software/tools/make_enclosure.py [--labels numbers|functions] [--check]
      --check runs the fit checks only (no CadQuery export).
Needs CadQuery (pip install cadquery) for the 3D exports and the interference check.
"""

import argparse
import math
import sys
from pathlib import Path

import board_layout as L

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "hardware" / "enclosure" / "manufacturing"  # models and print files for the manufacturer
IMG = ROOT / "hardware" / "enclosure" / "engineering" / "drawings"  # dimensioned drawings
RENDERS = ROOT / "docs" / "images" / "renders"  # 3D and exploded views for the docs
MODELS = ROOT / "docs" / "images" / "models"  # STL models of the board and the assembly, for viewing
EXPLODE = 30.0  # mm between the parts in the exploded model

# ---- Parameters (mm) ---------------------------------------------------------------

WALL = 2.5  # side walls
FLOOR = 2.5  # bottom tray floor
LID = 3.0  # top plate
R_OUT = 4.0  # outside corner radius (vertical edges)
R_IN = R_OUT - WALL
GAP = 0.5  # board edge to inside wall
FIT = 0.2  # clearance between printed mating faces

STANDOFF = 5.0  # floor to PCB underside
STANDOFF_D = 7.0
INSERT_D = 4.0  # hole for an M3 x 4 mm heat-set insert (OD ~4.2-4.6)
INSERT_DEPTH = 4.5
PCB_SCREW = "M3 x 6 pan head (ISO 7045), 4x, into heat-set inserts in the standoffs"

HEADROOM = 4.4  # tallest part to the underside of the lid
SPLIT_ABOVE_OPENINGS = 0.9  # top of the highest wall opening to the parting line
TONGUE_H = 1.5  # alignment tongue on the bottom tray's rim (inner half of the wall)

BOSS_D = 7.5  # corner bosses for the 4 case screws, in the board's corner notches
CASE_CLEAR_D = 3.4  # M3 clearance
CASE_HEAD_D = 6.2  # counterbore for an M3 socket head (5.5 mm)
CASE_HEAD_DEPTH = 3.5

PIN_D = 1.6  # BOOT/RESET pinhole: fits a paper clip (0.8-1.2 mm wire)
PIN_FUNNEL_D = 3.2  # countersink at the top so the clip finds the hole
GUIDE_OD = 3.6  # tube that steers the clip onto the switch
GUIDE_GAP = 1.5  # tube end above the switch top (switch travel 0.25 mm)

LIGHT_D = 3.0  # PWR/STATUS window: 3 mm clear light pipe or rod, or left open
LIGHT_OD = 4.6  # opaque tube so the two LEDs don't bleed into each other
LIGHT_GAP = 1.0  # tube end above the LED

OVERLAY_INSET = 2.0  # overlay recess: inset from the outside edge
OVERLAY_DEPTH = 0.3  # 0.25 mm polycarbonate/polyester + adhesive
OVERLAY_R = R_OUT - OVERLAY_INSET

SD_RECESS = (18.0, 8.0, 1.0)  # finger recess around the microSD slot: width, height, depth

KEYHOLE_HEAD_D = 8.5  # screw-head entry (pan or round head up to 8 mm)
KEYHOLE_SLOT_W = 4.2  # shank (up to #8 / M4)
KEYHOLE_SLOT_L = 10.0  # head entry centre to slot end (box hangs on this end)
KEYHOLE_POCKET = 2.8  # head room behind the floor
KEYHOLE_ROOF = 1.0
KEYHOLES = [(25.0, 40.0), (80.0, 40.0)]  # board coordinates of the head entries; slots run towards the top edge

OPEN_CLEAR = L.OPEN_CLEAR  # connector block: lid opening = header outline + this all round
BLOCK_MARGIN = 2.0  # solid block reaches this far past the outermost openings
BLOCK_ABOVE_HEADER = 0.3  # block underside above the shortest header in it

FOOT_D = 9.5  # locating recess for 3M Bumpon SJ5302-type feet (7.9-9 mm)
FOOT_DEPTH = 0.5
FOOT_INSET = 15.0  # foot centre from the outside corner, x and y

# ---- Derived ------------------------------------------------------------------------

BX = BY = WALL + GAP  # board origin in enclosure coordinates
OW = L.WIDTH + 2 * BX
OH = L.HEIGHT + 2 * BX
PCB_BOT = FLOOR + STANDOFF
PCB_TOP = PCB_BOT + L.THICKNESS


WALL_CONNECTORS = [c for c in L.CONNECTORS if c.edge != "up"]


def opening_z(c):
    """Bottom and top of a connector's wall opening, enclosure z."""
    zc = PCB_TOP + c.axis
    return zc - c.opening[1] / 2, zc + c.opening[1] / 2


SPLIT = round(max(opening_z(c)[1] for c in WALL_CONNECTORS) + SPLIT_ABOVE_OPENINGS, 1)
CEIL = max(SPLIT + INSERT_DEPTH - LID + 1.5, round(PCB_TOP + L.tallest() + HEADROOM, 1))
OZ = CEIL + LID
# Case screw: the longest standard M3 that stops 0.5 mm short of the bottom of the insert hole
CASE_SCREW_L = max(n for n in (10, 12, 14, 16, 18, 20, 25) if n <= SPLIT + INSERT_DEPTH - 0.5 - CASE_HEAD_DEPTH)
CASE_SCREW = f"M3 x {CASE_SCREW_L} socket head (ISO 4762), 4x, from underneath into heat-set inserts in the top"
NOTCH_C = [  # corner screw axes (centre of each board notch)
    (BX + L.NOTCH / 2, BY + L.NOTCH / 2),
    (BX + L.WIDTH - L.NOTCH / 2, BY + L.NOTCH / 2),
    (BX + L.WIDTH - L.NOTCH / 2, BY + L.HEIGHT - L.NOTCH / 2),
    (BX + L.NOTCH / 2, BY + L.HEIGHT - L.NOTCH / 2),
]


def ex(x):
    return BX + x


def ey(y):
    return BY + y


def label(ref):
    return next(c for c in L.CONNECTORS if c.ref == ref)


def block_opening(c):
    """Lid opening for a top-entry connector: (x0, y0, x1, y1) in enclosure coordinates."""
    x0, y0, x1, y1 = c.rect()
    k = OPEN_CLEAR
    return ex(x0) - k, ey(y0) - k, ex(x1) + k, ey(y1) + k


def block_rect():
    """The solid connector block under the lid: (x0, y0, x1, y1), enclosure coordinates."""
    ops = [block_opening(c) for c in L.BLOCK_CONNECTORS]
    m = BLOCK_MARGIN
    return (
        min(o[0] for o in ops) - m,
        min(o[1] for o in ops) - m,
        max(o[2] for o in ops) + m,
        max(o[3] for o in ops) + m,
    )


BLOCK_BOTTOM = round(PCB_TOP + min(c.height for c in L.BLOCK_CONNECTORS) + BLOCK_ABOVE_HEADER, 2)


# ---- CSG description -----------------------------------------------------------------
# ("box", x0, y0, z0, x1, y1, z1)
# ("rbox", x0, y0, x1, y1, z0, z1, r)          rounded vertical edges
# ("cyl", axis, c1, c2, a0, a1, r0, r1)        axis z: centre (x, y), z a0..a1; y: (x, z); x: (y, z)
# ("union", [...]) / ("diff", [base, cut, ...])


def box(x0, y0, z0, x1, y1, z1):
    return ("box", min(x0, x1), min(y0, y1), min(z0, z1), max(x0, x1), max(y0, y1), max(z0, z1))


def rbox(x0, y0, x1, y1, z0, z1, r):
    return ("rbox", x0, y0, x1, y1, z0, z1, r)


def cyl(axis, c1, c2, a0, a1, r0, r1=None):
    return ("cyl", axis, c1, c2, a0, a1, r0, r0 if r1 is None else r1)


def union(*parts):
    return ("union", list(parts))


def diff(base, *cuts):
    return ("diff", [base, *cuts])


def ring(inset_out, inset_in, z0, z1):
    """Wall-shaped ring between two insets from the outside edge."""
    return diff(
        rbox(inset_out, inset_out, OW - inset_out, OH - inset_out, z0, z1, max(R_OUT - inset_out, 0.3)),
        rbox(inset_in, inset_in, OW - inset_in, OH - inset_in, z0 - 1, z1 + 1, max(R_OUT - inset_in, 0.3)),
    )


def wall_cut(c):
    """Opening through the wall for connector c (and the SD finger recess)."""
    z0, z1 = opening_z(c)
    w = c.opening[0]
    zc = (z0 + z1) / 2
    t = WALL + GAP + 0.01  # through the wall and the gap
    cuts = []
    if c.edge in ("left", "right"):
        y = ey(c.center)
        xa, xb = (-1, t) if c.edge == "left" else (OW - t, OW + 1)
        cuts.append(cyl("x", y, zc, xa, xb, w / 2) if c.round else box(xa, y - w / 2, z0, xb, y + w / 2, z1))
    else:
        x = ex(c.center)
        ya, yb = (-1, t) if c.edge == "bottom" else (OH - t, OH + 1)
        cuts.append(cyl("y", x, zc, ya, yb, w / 2) if c.round else box(x - w / 2, ya, z0, x + w / 2, yb, z1))
    if c.ref == "J2":
        rw, rh, rd = SD_RECESS
        y = ey(c.center)
        cuts.append(box(-1, y - rw / 2, zc - rh / 2, rd, y + rw / 2, zc + rh / 2))
    return cuts


def keyhole_cuts():
    """Through-floor keyhole (head entry + slot) and the head pocket above it."""
    cuts, housings = [], []
    for kx, ky in KEYHOLES:
        x, y = ex(kx), ey(ky)
        r = KEYHOLE_HEAD_D / 2
        z_pocket = FLOOR + KEYHOLE_POCKET
        # housing above the floor, then pocket inside it
        m = 2.0
        housings.append(
            rbox(x - r - m, y - r - m, x + r + m, y + KEYHOLE_SLOT_L + r + m, FLOOR - 0.1, z_pocket + KEYHOLE_ROOF, 2.0)
        )
        cuts += [
            cyl("z", x, y, -1, z_pocket, r),  # head entry through the floor
            box(x - KEYHOLE_SLOT_W / 2, y, -1, x + KEYHOLE_SLOT_W / 2, y + KEYHOLE_SLOT_L, FLOOR + 0.01),
            cyl("z", x, y + KEYHOLE_SLOT_L, -1, FLOOR + 0.01, KEYHOLE_SLOT_W / 2),
            box(x - r, y, FLOOR, x + r, y + KEYHOLE_SLOT_L, z_pocket),  # head slides along behind the floor
            cyl("z", x, y + KEYHOLE_SLOT_L, FLOOR, z_pocket, r),
        ]
    return housings, cuts


def corner_fill(cx, cy, wall, z0, z1):
    """Ties a corner boss to both walls: no crevice between the boss and the wall."""
    sx = 1 if cx < OW / 2 else -1
    sy = 1 if cy < OH / 2 else -1
    wx = wall if sx > 0 else OW - wall
    wy = wall if sy > 0 else OH - wall
    r = BOSS_D / 2
    return [box(wx, wy, z0, cx + sx * r, cy, z1), box(wx, wy, z0, cx, cy + sy * r, z1)]


def bottom_model():
    shell = diff(
        rbox(0, 0, OW, OH, 0, SPLIT, R_OUT),
        rbox(WALL, WALL, OW - WALL, OH - WALL, FLOOR, SPLIT + 1, R_IN),
    )
    tongue = ring(WALL / 2 + FIT / 2, WALL, SPLIT - 0.01, SPLIT + TONGUE_H)
    bosses = []
    for cx, cy in NOTCH_C:
        bosses.append(cyl("z", cx, cy, FLOOR - 0.01, SPLIT, BOSS_D / 2))
        bosses += corner_fill(cx, cy, WALL - 0.01, FLOOR - 0.01, SPLIT)
    standoffs = [cyl("z", ex(x), ey(y), FLOOR - 0.01, PCB_BOT, STANDOFF_D / 2) for _, x, y in L.HOLES]
    housings, key_cuts = keyhole_cuts()
    cuts = []
    for c in WALL_CONNECTORS:
        cuts += wall_cut(c)
    for cx, cy in NOTCH_C:
        cuts += [
            cyl("z", cx, cy, -1, SPLIT + 1, CASE_CLEAR_D / 2),
            cyl("z", cx, cy, -1, CASE_HEAD_DEPTH, CASE_HEAD_D / 2),
        ]
    for _, x, y in L.HOLES:
        cuts.append(cyl("z", ex(x), ey(y), PCB_BOT - INSERT_DEPTH, PCB_BOT + 1, INSERT_D / 2))
    for fx, fy in foot_positions():
        cuts.append(cyl("z", fx, fy, -1, FOOT_DEPTH, FOOT_D / 2))
    return diff(union(shell, tongue, *bosses, *standoffs, *housings), *cuts, *key_cuts)


def foot_positions():
    i = FOOT_INSET
    return [(i, i), (OW - i, i), (OW - i, OH - i), (i, OH - i)]


def velcro_area():
    """Flat hold-down area on the underside, between the keyhole slots: (x0, y0, x1, y1), enclosure mm."""
    kx = sorted(ex(x) for x, _ in KEYHOLES)
    margin = KEYHOLE_HEAD_D / 2 + 4
    return kx[0] + margin, 14.0, kx[1] - margin, OH - 14.0


def pin_positions():
    out = []
    for p, name in [(L.SW_BOOT, "BOOT"), (L.SW_RESET, "RESET")]:
        out.append((name, ex((p.x0 + p.x1) / 2), ey((p.y0 + p.y1) / 2), PCB_TOP + p.height))
    return out


def light_positions():
    out = []
    for p, name in [(L.LED_POWER, "POWER"), (L.LED_STATUS, "STATUS")]:
        out.append((name, ex((p.x0 + p.x1) / 2), ey((p.y0 + p.y1) / 2), PCB_TOP + p.height))
    return out


def top_model():
    shell = diff(
        rbox(0, 0, OW, OH, SPLIT, OZ, R_OUT),
        rbox(WALL, WALL, OW - WALL, OH - WALL, SPLIT - 1, CEIL, R_IN),
    )
    adds = []
    for cx, cy in NOTCH_C:
        adds.append(cyl("z", cx, cy, SPLIT, CEIL + 0.01, BOSS_D / 2))
        adds += corner_fill(cx, cy, WALL + FIT, SPLIT + TONGUE_H + FIT, CEIL + 0.01)
    for _, x, y, ztop in pin_positions():
        adds.append(cyl("z", x, y, ztop + GUIDE_GAP, CEIL + 0.01, GUIDE_OD / 2))
    for _, x, y, ztop in light_positions():
        adds.append(cyl("z", x, y, ztop + LIGHT_GAP, CEIL + 0.01, LIGHT_OD / 2))
    bx0, by0, bx1, by1 = block_rect()
    adds.append(box(bx0, by0, BLOCK_BOTTOM, bx1, by1, CEIL + 0.01))  # the solid connector block
    cuts = [ring(WALL / 2 - FIT / 2, WALL + FIT, SPLIT - 1, SPLIT + TONGUE_H + FIT)]  # rebate for the tongue
    for cx, cy in NOTCH_C:
        cuts.append(cyl("z", cx, cy, SPLIT - 1, SPLIT + INSERT_DEPTH, INSERT_D / 2))
    for _, x, y, ztop in pin_positions():
        cuts.append(cyl("z", x, y, ztop, OZ + 1, PIN_D / 2))
        cuts.append(cyl("z", x, y, OZ - (PIN_FUNNEL_D - PIN_D) / 2 - 0.01, OZ + 0.01, PIN_D / 2, PIN_FUNNEL_D / 2))
    for _, x, y, ztop in light_positions():
        cuts.append(cyl("z", x, y, ztop, OZ + 1, LIGHT_D / 2))
    for c in L.BLOCK_CONNECTORS:
        x0, y0, x1, y1 = block_opening(c)
        cuts.append(box(x0, y0, BLOCK_BOTTOM - 1, x1, y1, OZ + 1))
    i = OVERLAY_INSET
    cuts.append(rbox(i, i, OW - i, OH - i, OZ - OVERLAY_DEPTH, OZ + 1, OVERLAY_R))
    return diff(union(shell, *adds), *cuts)


# ---- Backends ---------------------------------------------------------------------------


def to_scad(n, ind=1):
    p = "  " * ind
    k = n[0]
    if k == "box":
        x0, y0, z0, x1, y1, z1 = n[1:]
        return f"{p}translate([{x0:g}, {y0:g}, {z0:g}]) cube([{x1 - x0:g}, {y1 - y0:g}, {z1 - z0:g}]);\n"
    if k == "rbox":
        x0, y0, x1, y1, z0, z1, r = n[1:]
        return (
            f"{p}translate([{x0:g}, {y0:g}, {z0:g}]) linear_extrude({z1 - z0:g}) "
            f"offset(r = {r:g}) offset(delta = {-r:g}) square([{x1 - x0:g}, {y1 - y0:g}]);\n"
        )
    if k == "cyl":
        axis, c1, c2, a0, a1, r0, r1 = n[1:]
        place = {
            "z": f"translate([{c1:g}, {c2:g}, {a0:g}])",
            "y": f"translate([{c1:g}, {a0:g}, {c2:g}]) rotate([-90, 0, 0])",
            "x": f"translate([{a0:g}, {c1:g}, {c2:g}]) rotate([0, 90, 0])",
        }[axis]
        return f"{p}{place} cylinder(h = {a1 - a0:g}, r1 = {r0:g}, r2 = {r1:g});\n"
    body = "".join(to_scad(c, ind + 1) for c in n[1])
    return f"{p}{'union' if k == 'union' else 'difference'}() {{\n{body}{p}}}\n"


def to_cq(n):
    import cadquery as cq

    k = n[0]
    if k == "box":
        x0, y0, z0, x1, y1, z1 = n[1:]
        return cq.Solid.makeBox(x1 - x0, y1 - y0, z1 - z0, cq.Vector(x0, y0, z0))
    if k == "rbox":
        x0, y0, x1, y1, z0, z1, r = n[1:]
        wp = cq.Workplane("XY").workplane(offset=z0).center((x0 + x1) / 2, (y0 + y1) / 2).rect(x1 - x0, y1 - y0)
        return wp.extrude(z1 - z0).edges("|Z").fillet(r).val()
    if k == "cyl":
        axis, c1, c2, a0, a1, r0, r1 = n[1:]
        pnt = {"z": (c1, c2, a0), "y": (c1, a0, c2), "x": (a0, c1, c2)}[axis]
        d = {"z": (0, 0, 1), "y": (0, 1, 0), "x": (1, 0, 0)}[axis]
        if abs(r0 - r1) < 1e-9:
            return cq.Solid.makeCylinder(r0, a1 - a0, cq.Vector(*pnt), cq.Vector(*d))
        return cq.Solid.makeCone(r0, r1, a1 - a0, cq.Vector(*pnt), cq.Vector(*d))
    shapes = [to_cq(c) for c in n[1]]
    if k == "union":
        return shapes[0].fuse(*shapes[1:]).clean() if len(shapes) > 1 else shapes[0]
    return shapes[0].cut(*shapes[1:]).clean()


def pcb_model(mockup=False):
    """Board plus a box for every part (for the interference check and the assembly STEP).
    mockup=True: only the parts the 3D-printed mock-up board has (L.modelled)."""
    pts = [(ex(x), ey(y)) for x, y in L.outline()]
    board = ("poly", pts, PCB_BOT, PCB_TOP)
    parts = []
    for c in L.CONNECTORS:
        x0, y0, x1, y1 = c.rect()
        parts.append(box(ex(x0), ey(y0), PCB_TOP, ex(x1), ey(y1), PCB_TOP + c.height))
    for p in L.ALL_PARTS:
        if mockup and not L.modelled(p.height):
            continue
        parts.append(box(ex(p.x0), ey(p.y0), PCB_TOP, ex(p.x1), ey(p.y1), PCB_TOP + p.height))
    return board, parts


def board_solid(board):
    import cadquery as cq

    _, pts, z0, z1 = board
    wp = cq.Workplane("XY").workplane(offset=z0).polyline(pts).close().extrude(z1 - z0)
    wp = wp.edges("|Z").fillet(L.FILLET)
    for _, x, y in L.HOLES:
        wp = wp.cut(cq.Workplane("XY").workplane(offset=z0 - 1).center(ex(x), ey(y)).circle(L.HOLE_D / 2).extrude(5))
    return wp.val()


def plug_envelopes():
    """The mating plug for each connector. Wall connectors: the opening less clearance, from the connector
    face outward. Block connectors: the header outline, from the header top up out of the lid."""
    out = []
    for c in L.BLOCK_CONNECTORS:
        x0, y0, x1, y1 = c.rect()
        out.append((c.ref, box(ex(x0), ey(y0), PCB_TOP + c.height, ex(x1), ey(y1), OZ + 10)))
    for c in WALL_CONNECTORS:
        z0, z1 = opening_z(c)
        w, h = c.opening[0] - 2 * FIT, (z1 - z0) - 2 * FIT
        zc = (z0 + z1) / 2
        if c.edge in ("left", "right"):
            y = ey(c.center)
            xa, xb = (-10, BX) if c.edge == "left" else (BX + L.WIDTH, OW + 10)
            env = (
                cyl("x", y, zc, xa, xb, w / 2) if c.round else box(xa, y - w / 2, zc - h / 2, xb, y + w / 2, zc + h / 2)
            )
        else:
            x = ex(c.center)
            ya, yb = (-10, BY) if c.edge == "bottom" else (BY + L.HEIGHT, OH + 10)
            env = (
                cyl("y", x, zc, ya, yb, w / 2) if c.round else box(x - w / 2, ya, zc - h / 2, x + w / 2, yb, zc + h / 2)
            )
        out.append((c.ref, env))
    return out


# ---- Fit checks ---------------------------------------------------------------------------

MIN_WEB = 1.5  # material between two openings, or an opening and a corner
ANTENNA_METAL_CLEAR = 10.0  # no screws or inserts this close to the antenna keep-out


def fit_checks():
    """Geometric checks that need no CAD kernel. Returns a list of problems."""
    bad = []
    edges = {"bottom": [], "top": [], "left": [], "right": []}
    for c in WALL_CONNECTORS:
        z0, z1 = opening_z(c)
        if z0 < FLOOR + 0.8:
            bad.append(f"{c.ref}: opening bottom {z0:.2f} is within 0.8 mm of the floor")
        if z1 > SPLIT - 0.8:
            bad.append(f"{c.ref}: opening top {z1:.2f} is within 0.8 mm of the parting line {SPLIT}")
        base = BX if c.edge in ("top", "bottom") else BY
        a0, a1 = base + c.center - c.opening[0] / 2, base + c.center + c.opening[0] / 2
        edges[c.edge].append((a0, a1, c.ref))
        if c.opening[0] < c.width and not c.round and c.ref not in ("J2",):
            bad.append(f"{c.ref}: opening {c.opening[0]} narrower than the connector body {c.width:.2f}")
    for edge, spans in edges.items():
        length = OW if edge in ("top", "bottom") else OH
        spans.sort()
        lo = BX + L.NOTCH / 2 + BOSS_D / 2  # past the corner boss
        hi = length - lo
        for a0, a1, ref in spans:
            if a0 < lo or a1 > hi:
                bad.append(f"{ref}: opening ({a0:.1f}-{a1:.1f}) runs behind a corner boss on the {edge} wall")
        for (a0, a1, r1), (b0, b1, r2) in zip(spans, spans[1:]):
            if b0 - a1 < MIN_WEB:
                bad.append(f"{r1}/{r2}: only {b0 - a1:.2f} mm of wall between the openings")
    bad += block_checks()
    if PCB_TOP + L.tallest() > CEIL - 1.0:
        bad.append(f"tallest part {L.tallest()} mm leaves under 1 mm to the lid")
    for name, x, y, ztop in pin_positions():
        if ztop + GUIDE_GAP >= CEIL:
            bad.append(f"{name}: guide tube has no length")
    # Standoffs and keyhole housings against each other and the board's through-hole connectors
    for kx, ky in KEYHOLES:
        r = KEYHOLE_HEAD_D / 2 + 2.0
        kx0, kx1, ky0, ky1 = kx - r, kx + r, ky - r, ky + KEYHOLE_SLOT_L + r
        for ref, hx, hy in L.HOLES:
            if kx0 - STANDOFF_D / 2 < hx < kx1 + STANDOFF_D / 2 and ky0 - STANDOFF_D / 2 < hy < ky1 + STANDOFF_D / 2:
                bad.append(f"keyhole at ({kx}, {ky}) hits standoff {ref}")
        for c in [c for c in L.CONNECTORS if c.tht]:
            x0, y0, x1, y1 = c.rect()
            if x0 < kx1 and kx0 < x1 and y0 < ky1 and ky0 < y1:
                bad.append(f"keyhole at ({kx}, {ky}) is under through-hole connector {c.ref}")
        if FLOOR + KEYHOLE_POCKET + KEYHOLE_ROOF > PCB_BOT - 1.0:
            bad.append("keyhole housing is under 1 mm from the PCB (through-hole pins)")
    a = L.ANTENNA
    for c in L.CONNECTORS:
        x0, y0, x1, y1 = c.rect()
        if x0 < a.x1 and a.x0 < x1 and y0 < a.y1 and a.y0 < y1:
            bad.append(f"{c.ref} is inside the antenna keep-out")
    metal = [(f"case screw {i + 1}", x - BX, y - BY) for i, (x, y) in enumerate(NOTCH_C)]
    metal += [(f"PCB screw {r}", x, y) for r, x, y in L.HOLES]
    for name, x, y in metal:
        dx = max(a.x0 - x, 0, x - a.x1)
        dy = max(a.y0 - y, 0, y - a.y1)
        if math.hypot(dx, dy) < ANTENNA_METAL_CLEAR:
            bad.append(f"{name} is {math.hypot(dx, dy):.1f} mm from the antenna keep-out")
    for fx, fy in foot_positions():
        for cx, cy in NOTCH_C:
            if math.hypot(fx - cx, fy - cy) < FOOT_D / 2 + CASE_HEAD_D / 2 + 1:
                bad.append(f"foot at ({fx}, {fy}) overlaps a case-screw counterbore")
    return bad


def block_checks():
    """The connector block: openings inside the lid with enough plastic between them, headers that fit
    under the lid, and nothing else on the board tall enough to hit the block's underside."""
    bad = []
    ops = [(c.ref, block_opening(c)) for c in L.BLOCK_CONNECTORS]
    lo, hi_x, hi_y = WALL + 1.0, OW - WALL - 1.0, OH - WALL - 1.0
    for ref, (x0, y0, x1, y1) in ops:
        if x0 < lo or y0 < lo or x1 > hi_x or y1 > hi_y:
            bad.append(f"{ref}: lid opening runs into the wall")
    for i, (r1, a) in enumerate(ops):
        for r2, b in ops[i + 1 :]:
            gx = max(b[0] - a[2], a[0] - b[2])
            gy = max(b[1] - a[3], a[1] - b[3])
            if max(gx, gy) < MIN_WEB:
                bad.append(f"{r1}/{r2}: only {max(gx, gy):.2f} mm of lid between the openings")
    for c in L.BLOCK_CONNECTORS:
        if PCB_TOP + c.height > OZ - 0.5:
            bad.append(f"{c.ref}: header top reaches the lid surface")
    bx0, by0, bx1, by1 = block_rect()
    others = [(c.ref, c.rect(), c.height) for c in WALL_CONNECTORS]
    others += [(p.ref, (p.x0, p.y0, p.x1, p.y1), p.height) for p in L.ALL_PARTS]
    for ref, (x0, y0, x1, y1), h in others:
        if ex(x0) < bx1 and bx0 < ex(x1) and ey(y0) < by1 and by0 < ey(y1) and PCB_TOP + h > BLOCK_BOTTOM - 1.0:
            bad.append(f"{ref} ({h} mm) is under 1 mm below the connector block")
    for _, hx, hy in L.HOLES:  # PCB screw heads (2.4 mm pan head)
        if bx0 < ex(hx) < bx1 and by0 < ey(hy) < by1 and PCB_TOP + 2.4 > BLOCK_BOTTOM - 1.0:
            bad.append("a PCB screw head is under 1 mm below the connector block")
    return bad


def heat_estimate():
    """Worst-case steady temperature rise inside the box (natural convection, PLA walls)."""
    watts = {
        "2x MAX98357A at 3.2 W into 4 ohm (~92% efficient)": 2 * 0.28,
        "PCM5102A": 0.08,
        "ESP32-S3 (CPU busy, Wi-Fi on)": 0.5,
        "AP2112K LDO, (5 - 3.3) V x 0.25 A": 0.43,
        "LEDs and the rest": 0.1,
    }
    area = 2 * (OW * OH + OW * OZ + OH * OZ) / 1e6  # m^2
    h = 6.0  # W/m^2K, still air, plastic surface
    total = sum(watts.values())
    return watts, total, total / (h * area)


# ---- Exports --------------------------------------------------------------------------------


def export_3d(bottom, top):
    import cadquery as cq

    OUT.mkdir(parents=True, exist_ok=True)
    b, t = to_cq(bottom), to_cq(top)
    for s, name in [(b, "bottom"), (t, "top")]:
        if not s.isValid():
            sys.exit(f"{name}: CadQuery produced an invalid solid")
    board, parts = pcb_model()
    pcb = board_solid(board)
    part_solids = [to_cq(p) for p in parts]
    enclosure = b.fuse(t)

    # Interference: board and parts against the enclosure, and every mating plug against the walls
    problems = []
    for name, s in [("PCB", pcb)] + [(f"part {i}", s) for i, s in enumerate(part_solids)]:
        v = s.intersect(enclosure).Volume()
        if v > 1e-3:
            problems.append(f"{name} intersects the enclosure ({v:.3f} mm³)")
    for ref, env in plug_envelopes():
        v = to_cq(env).intersect(enclosure).Volume()
        if v > 1e-3:
            problems.append(f"{ref}: the mating plug hits the wall ({v:.3f} mm³) - opening misaligned")
    if problems:
        sys.exit("Interference check failed:\n  " + "\n  ".join(problems))

    cq.exporters.export(b, str(OUT / "darko_enclosure_bottom.step"))
    cq.exporters.export(t, str(OUT / "darko_enclosure_top.step"))
    cq.exporters.export(b, str(OUT / "darko_enclosure_bottom.stl"), tolerance=0.02, angularTolerance=0.1)
    # Top: printed lid-down
    t_print = t.rotate(cq.Vector(0, 0, 0), cq.Vector(1, 0, 0), 180).translate(cq.Vector(0, OH, OZ))
    cq.exporters.export(t_print, str(OUT / "darko_enclosure_top.stl"), tolerance=0.02, angularTolerance=0.1)

    asm = cq.Assembly(name="darko_mp3_enclosure")
    asm.add(b, name="bottom", color=cq.Color(0.15, 0.15, 0.17))
    asm.add(t, name="top", color=cq.Color(0.22, 0.22, 0.25))
    asm.add(pcb, name="pcb", color=cq.Color(0.12, 0.43, 0.26))
    parts_c = part_solids[0].fuse(*part_solids[1:])
    asm.add(parts_c, name="components", color=cq.Color(0.8, 0.8, 0.8))
    asm.export(str(OUT / "darko_enclosure_assembly.step"))

    # Models for the docs (GitHub shows STL files in a 3D viewer): the board, and the assembly exploded upward
    MODELS.mkdir(parents=True, exist_ok=True)
    board_c = pcb.fuse(*[to_cq(p) for p in pcb_model(mockup=True)[1]])  # what the mock-up prints
    cq.exporters.export(board_c, str(MODELS / "darko_board.stl"), tolerance=0.05, angularTolerance=0.2)
    exploded = b.fuse(board_c.translate(cq.Vector(0, 0, EXPLODE))).fuse(t.translate(cq.Vector(0, 0, 2 * EXPLODE)))
    cq.exporters.export(exploded, str(MODELS / "darko_assembly_exploded.stl"), tolerance=0.05, angularTolerance=0.2)
    return b, t, pcb, parts_c


def export_scad(bottom, top):
    OUT.mkdir(parents=True, exist_ok=True)
    head = (
        "// Darko MP3 Board enclosure. GENERATED by software/tools/make_enclosure.py from software/tools/board_layout.py:\n"
        "// change the parameters there and re-run, or edit here for one-off tweaks.\n"
        f"// Outside {OW:g} x {OH:g} x {OZ:g} mm; parting line at z = {SPLIT:g}; units mm.\n"
        '// part = "bottom", "top", "both" (assembled) or "print" (both, laid out for printing).\n'
        'part = "both";\n$fn = 64;\n\n'
    )
    body = (
        f"module bottom() {{\n{to_scad(bottom)}}}\n\nmodule top() {{\n{to_scad(top)}}}\n\n"
        'if (part == "bottom" || part == "both") bottom();\n'
        'if (part == "top" || part == "both") top();\n'
        f'if (part == "print") {{ bottom(); translate([0, {2 * OH + 10:g}, {OZ:g}]) rotate([180, 0, 0]) top(); }}\n'
    )
    (OUT / "darko_enclosure.scad").write_text(head + body, encoding="utf-8")


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument(
        "--labels", choices=["numbers", "functions"], default="numbers", help="button labels on the overlay"
    )
    ap.add_argument("--check", action="store_true", help="fit checks only")
    args = ap.parse_args()

    import enclosure_drawings as D

    bad = fit_checks()
    for labels in ({n: str(n) for n in range(1, 11)}, D.FUNCTION_LABELS):
        bad += D.overlay_problems(sys.modules[__name__], labels)
    if bad:
        sys.exit("Fit check failed:\n  " + "\n  ".join(bad))
    watts, total, rise = heat_estimate()
    print(
        f"Enclosure {OW:g} x {OH:g} x {OZ:g} mm, parting line z = {SPLIT:g}, lid underside z = {CEIL:g}. "
        f"Fit checks ok. Heat: {total:.2f} W worst case -> about +{rise:.0f} C inside (PLA softens near 55 C)."
    )
    if args.check:
        return

    bottom, top = bottom_model(), top_model()
    export_scad(bottom, top)
    shapes = export_3d(bottom, top)
    print("Interference check ok (PCB, parts, mating plugs).")
    D.write_all(sys.modules[__name__], shapes, args.labels)
    for f in sorted(list(OUT.iterdir()) + list(MODELS.iterdir())):
        print(f"Wrote {f.relative_to(ROOT)} ({f.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
