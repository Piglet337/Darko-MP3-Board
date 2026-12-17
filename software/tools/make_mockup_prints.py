"""Printable 1:1 sheets for the 3D-printed mock-up: lid overlay, board sticker, part wraps and hardware.

The mock-up is the printed enclosure (hardware/enclosure/manufacturing/*.stl) with the printed board model
(docs/images/models/darko_board.stl) inside. Print these sheets on paper or sticker paper at 100 % ("Actual
size"), cut them out and glue them on. Written to hardware/mockup/:
  darko_mockup_lid_overlay.pdf    the lid overlay artwork (silkscreen_overlay.svg), two copies
  darko_mockup_board_sticker.pdf  the board's top side: solder mask, silkscreen and every part the board model
                                  leaves out (under board_layout.MODEL_MIN_HEIGHT), with cut-out windows for
                                  the blocks it has; two copies
  darko_mockup_part_wraps.pdf     a fold-around wrap for every block on the board model; the middle of each
                                  wrap is that part's top view, so it can also be cut out as a plain label
  darko_mockup_hardware.pdf       case and board screws, heat-set inserts, rubber feet and velcro at 1:1
  darko_mockup_all.pdf            all of the above in one file
Every page has a 50 mm bar to check the print scale.

Positions come from board_layout.py (the blocks, the board, the enclosure) and pcb_design.py (the small parts),
like the PCB seed and the enclosure.

Run:  python software/tools/make_mockup_prints.py
Needs Microsoft Edge or Google Chrome (prints the SVG pages to PDF) and PyMuPDF (pip install pymupdf).
"""

import math
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from html import escape
from pathlib import Path

import board_layout as L
import make_enclosure as E
import pcb_design as P

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "hardware" / "mockup"
OVERLAY = E.OUT / "silkscreen_overlay.svg"

# US Letter; the content stays inside 190 x 250 mm, so the sheets print on A4 too
PAGE_W, PAGE_H = 215.9, 279.4
MARGIN = 13.0
CONTENT_BOTTOM = PAGE_H - MARGIN - 12.0  # the scale bar and footer go below this
FONT = "Arial, Helvetica, sans-serif"
CUT = 0.25  # cut lines: solid black
FOLD_DASH = "1.2 0.8"  # fold lines: dashed grey
SCALE_BAR = 50.0

MASK = "#1d6b3a"  # solder mask
SILK = "#f8fafc"
GOLD = "#c9a24a"
METAL = "#c3c8ce"

# Hardware (ISO 4762 / ISO 7045 M3 heads; insert and foot sizes from the enclosure BOM)
SOCKET_HEAD_D, SOCKET_HEAD_K, SOCKET_HEX = 5.5, 3.0, 2.5
PAN_HEAD_D, PAN_HEAD_K = 5.6, 2.4
INSERT_OD, INSERT_L = 4.6, 4.0
FOOT_D = 7.9  # 3M Bumpon SJ5302-type; sits in the Ø9.5 recess
VELCRO_W = 19.0  # 3/4 in strips, narrowed to fit the area


# ---- SVG pieces (mm, y down) ---------------------------------------------------------------------------------


def _a(**kw):
    return " ".join(f'{k.rstrip("_").replace("_", "-")}="{v}"' for k, v in kw.items() if v is not None)


def rect(x, y, w, h, fill="none", stroke="#000", width=CUT, dash=None, rx=None):
    return f"<rect {_a(x=f'{x:.3f}', y=f'{y:.3f}', width=f'{w:.3f}', height=f'{h:.3f}', rx=rx, fill=fill, stroke=stroke, stroke_width=width, stroke_dasharray=dash)}/>"


def poly(pts, fill="none", stroke="#000", width=CUT, dash=None):
    p = " ".join(f"{x:.3f},{y:.3f}" for x, y in pts)
    return f"<polygon {_a(points=p, fill=fill, stroke=stroke, stroke_width=width, stroke_dasharray=dash, stroke_linejoin='round')}/>"


def circle(cx, cy, r, fill="none", stroke="#000", width=CUT, dash=None):
    return f"<circle {_a(cx=f'{cx:.3f}', cy=f'{cy:.3f}', r=f'{r:.3f}', fill=fill, stroke=stroke, stroke_width=width, stroke_dasharray=dash)}/>"


def line(x1, y1, x2, y2, stroke="#000", width=CUT, dash=None):
    return f"<line {_a(x1=f'{x1:.3f}', y1=f'{y1:.3f}', x2=f'{x2:.3f}', y2=f'{y2:.3f}', stroke=stroke, stroke_width=width, stroke_dasharray=dash)}/>"


def text(x, y, s, size, anchor="start", weight="normal", fill="#111827", rot=0):
    tr = f"rotate({rot:g} {x:.3f} {y:.3f})" if rot else None
    return f"<text {_a(x=f'{x:.3f}', y=f'{y:.3f}', font_size=f'{size:.2f}', text_anchor=anchor, font_weight=weight, fill=fill, transform=tr)}>{escape(s)}</text>"


def group(items, tx=0.0, ty=0.0, rot=0.0):
    return f'<g transform="translate({tx:.3f} {ty:.3f}) rotate({rot:g})">' + "".join(items) + "</g>"


def fit(s, length, height, max_size, bold=True):
    """Font size so that s fits length x height (Arial: about 0.6 em per character, bold)."""
    per_char = 0.68 if bold else 0.6
    return max(0.6, min(max_size, height * 0.72, length * 0.9 / max(1, len(s) * per_char)))


DEFS = (
    "<defs>"
    '<pattern id="hatch" width="1.4" height="1.4" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">'
    '<rect width="1.4" height="1.4" fill="#ffffff"/><line x1="0" y1="0" x2="0" y2="1.4" stroke="#9ca3af" stroke-width="0.3"/>'
    "</pattern>"
    '<pattern id="hook" width="1.0" height="1.0" patternUnits="userSpaceOnUse">'
    '<rect width="1" height="1" fill="#e5e7eb"/><circle cx="0.5" cy="0.5" r="0.22" fill="#6b7280"/></pattern>'
    '<pattern id="loop" width="1.2" height="1.2" patternUnits="userSpaceOnUse">'
    '<rect width="1.2" height="1.2" fill="#f3f4f6"/><path d="M0 0.9 Q0.3 0.2 0.6 0.9 T1.2 0.9" fill="none" stroke="#9ca3af" stroke-width="0.15"/>'
    "</pattern>"
    "</defs>"
)


class Page:
    def __init__(self, title, notes):
        self.items = [text(MARGIN, MARGIN + 4.0, title, 5.0, weight="bold")]
        y = MARGIN + 9.5
        for n in notes:
            self.items.append(text(MARGIN, y, n, 3.0, fill="#374151"))
            y += 4.3
        self.top = y + 1.5
        self._scale_bar()

    def add(self, *items):
        self.items.extend(items)

    def _scale_bar(self):
        x, y = MARGIN, PAGE_H - MARGIN - 7.0
        self.add(rect(x, y, SCALE_BAR, 1.5, fill="#111111", stroke="none", width=0))
        for k in range(6):
            tx = x + k * SCALE_BAR / 5
            self.add(line(tx, y - 1.2, tx, y + 1.5, width=0.2), text(tx, y - 1.8, str(k * 10), 2.2, anchor="middle"))
        self.add(
            text(x + SCALE_BAR + 3, y + 1.4, "This bar is 50 mm. Print at 100 % (Actual size), not Fit to page.", 2.8),
            text(
                MARGIN,
                PAGE_H - MARGIN,
                "Darko MP3 Board mock-up · software/tools/make_mockup_prints.py",
                2.2,
                fill="#6b7280",
            ),
            text(PAGE_W - MARGIN, PAGE_H - MARGIN, "solid: cut · dashed: fold", 2.2, anchor="end", fill="#6b7280"),
        )

    def svg(self):
        h = PAGE_H - 0.1  # a hair under the page, so the browser never spills onto a blank page
        return (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{PAGE_W}mm" height="{h:g}mm" viewBox="0 0 {PAGE_W} {h:g}" '
            f'font-family="{FONT}">{DEFS}' + "".join(self.items) + "</svg>"
        )


# ---- Blocks: the parts the 3D-printed board has ---------------------------------------------------------------


@dataclass
class Block:
    ref: str
    x0: float
    y0: float
    x1: float
    y1: float
    height: float
    label: str
    part: str
    edge: str  # which face is the mating face: left/right/top/bottom; "up" = none (top-entry or no connector)
    kind: str


KIND = {"J1": "usb", "J2": "sd", "J5": "jack", "U1": "module", "SW2": "switch", "SW3": "switch"}
STYLE = {  # face fill, ink
    "jst": ("#efe3c2", "#1f2937"),
    "usb": (METAL, "#111827"),
    "sd": (METAL, "#111827"),
    "jack": ("#1f1f1f", "#ffffff"),
    "module": (METAL, "#111827"),
    "switch": ("#1f1f1f", "#ffffff"),
}
NAMES = {"U1": "ESP32-S3", "SW2": "BOOT", "SW3": "RESET"}


def part_number(ref):
    q = P.PARTS.get(ref)
    return (q.mpn or q.value) if q else ""


def blocks():
    out = []
    for c in L.CONNECTORS:
        label = f"BTN {c.label}" if c in L.BUTTON_PORTS else c.label
        out.append(Block(c.ref, *c.rect(), c.height, label, part_number(c.ref), c.edge, KIND.get(c.ref, "jst")))
    for p in L.ALL_PARTS:
        if L.modelled(p.height):
            out.append(
                Block(
                    p.ref,
                    p.x0,
                    p.y0,
                    p.x1,
                    p.y1,
                    p.height,
                    NAMES.get(p.ref, p.ref),
                    part_number(p.ref),
                    "up",
                    KIND[p.ref],
                )
            )
    return out


# ---- Board sticker --------------------------------------------------------------------------------------------

CHIP = {"0402": (1.0, 0.5), "0603": (1.6, 0.8), "0805": (2.0, 1.25)}
CHIP_FILL = {"R": "#1c1c1c", "C": "#c9a46b", "L": "#3a3a3a", "LED": "#f4f4f0"}
LED_COLOUR = {"red": "#dc2626", "green": "#16a34a"}


def small_part(q):
    """Top view of a small part, centred on (0, 0) before rotation: (svg items, half length x, half width y)."""
    fp = q.footprint.split(":")[1]
    kind, size = (fp.split("_") + [""])[:2]
    items = []
    if kind in CHIP_FILL and size in CHIP:
        l, w = CHIP[size]
        e = l * 0.2
        items += [rect(-l / 2, -w / 2, l, w, fill=CHIP_FILL[kind], stroke="none", width=0)]
        items += [rect(s, -w / 2, e, w, fill=METAL, stroke="none", width=0) for s in (-l / 2, l / 2 - e)]
        if kind == "LED":
            items.append(circle(0, 0, w * 0.32, fill=LED_COLOUR.get(q.value, "#f59e0b"), stroke="none", width=0))
        return items, l / 2, w / 2
    if fp.startswith("SOT-23"):
        n = 3 if fp == "SOT-23" else int(fp.split("-")[-1])
        bw, bl = (1.3 if n == 3 else 1.6), 2.9
        left = [-0.95, 0.95] if n == 3 else [-0.95, 0.0, 0.95]
        right = [0.0] if n == 3 else ([-0.95, 0.95] if n == 5 else [-0.95, 0.0, 0.95])
        for side, ys in ((-1, left), (1, right)):
            for y in ys:
                x = bw / 2 if side > 0 else -bw / 2 - 0.55
                items.append(rect(x, y - 0.2, 0.55, 0.4, fill=METAL, stroke="none", width=0))
        items.append(rect(-bw / 2, -bl / 2, bw, bl, fill="#1c1c1c", stroke="none", width=0))
        items.append(circle(-bw / 2 + 0.35, -bl / 2 + 0.4, 0.15, fill="#6b7280", stroke="none", width=0))
        return items, bw / 2 + 0.55, bl / 2
    if fp.startswith("TSSOP"):
        bw, bl, n = 4.4, 6.5, 10
        for k in range(n):
            y = -0.65 * (n - 1) / 2 + 0.65 * k
            items += [rect(x, y - 0.15, 1.0, 0.3, fill=METAL, stroke="none", width=0) for x in (-bw / 2 - 1.0, bw / 2)]
        items.append(rect(-bw / 2, -bl / 2, bw, bl, fill="#1c1c1c", stroke="none", width=0))
        items.append(circle(-bw / 2 + 0.7, -bl / 2 + 0.7, 0.3, fill="#4b5563", stroke="none", width=0))
        return items, bw / 2 + 1.0, bl / 2
    if fp.startswith("TQFN"):
        b = 3.0
        items.append(rect(-b / 2, -b / 2, b, b, fill="#1c1c1c", stroke="none", width=0))
        for k in range(4):
            o = -0.75 + 0.5 * k
            items += [
                rect(o - 0.12, -b / 2, 0.24, 0.35, fill=METAL, stroke="none", width=0),
                rect(o - 0.12, b / 2 - 0.35, 0.24, 0.35, fill=METAL, stroke="none", width=0),
                rect(-b / 2, o - 0.12, 0.35, 0.24, fill=METAL, stroke="none", width=0),
                rect(b / 2 - 0.35, o - 0.12, 0.35, 0.24, fill=METAL, stroke="none", width=0),
            ]
        items.append(circle(-b / 2 + 0.6, -b / 2 + 0.6, 0.18, fill="#6b7280", stroke="none", width=0))
        return items, b / 2, b / 2
    return [rect(-1, -1, 2, 2, fill="#1c1c1c", stroke="none", width=0)], 1.0, 1.0


def board_sticker(ox, oy):
    """The board's top side at 1:1 with its bottom-left corner at sheet (ox, oy + HEIGHT)."""

    def p(x, y):
        return ox + x, oy + L.HEIGHT - y

    out = [poly([p(x, y) for x, y in L.outline()], fill=MASK, stroke="#000", width=CUT)]
    # Antenna end of the module: flat on the paper (the board model's U1 block stops at the keep-out)
    a = L.ANTENNA
    ax, ay = p(a.x0, a.y1)
    out.append(rect(ax, ay, a.x1 - a.x0, a.y1 - a.y0, fill="#262626", stroke="none", width=0))
    zig = [(ax + 1.5 + k * 1.5, ay + (1.2 if k % 2 == 0 else 4.4)) for k in range(11)]
    out.append(
        f'<polyline points="{" ".join(f"{x:.2f},{y:.2f}" for x, y in zig)}" fill="none" stroke="{GOLD}" stroke-width="0.35"/>'
    )
    # Silkscreen
    out.append(text(ox + L.WIDTH / 2, oy + L.HEIGHT - 4.2, "DARKO MP3 BOARD", 2.6, "middle", "bold", SILK))
    for _, x, y in L.HOLES:
        cx, cy = p(x, y)
        out += [
            circle(cx, cy, L.HOLE_PAD_D / 2, fill=GOLD, stroke="none", width=0),
            circle(cx, cy, L.HOLE_D / 2, fill="#fff"),
        ]
    # Windows for the blocks
    for b in blocks():
        x, y = p(b.x0, b.y1)
        w, h = b.x1 - b.x0, b.y1 - b.y0
        out.append(rect(x, y, w, h, fill="url(#hatch)", stroke="#000", width=CUT))
        out.append(text(x + w / 2, y + h / 2 + 0.6, b.ref, fit(b.ref, w, h, 1.8), "middle", "bold", "#4b5563"))
    # Small parts, then their reference designators wherever they don't cover anything
    skip = {b.ref for b in blocks()} | {name for name, _, _ in L.HOLES}
    taken = [(cx - 3.1, cy - 3.1, cx + 3.1, cy + 3.1) for cx, cy in (p(x, y) for _, x, y in L.HOLES)]
    taken += [(*p(b.x0, b.y1), *p(b.x1, b.y0)) for b in blocks()]
    taken += [(*p(a.x0, a.y1), *p(a.x1, a.y0)), (ox + 30, oy + L.HEIGHT - 7.5, ox + 70, oy + L.HEIGHT - 3.5)]
    placed = []
    for q in P.PARTS.values():
        if q.ref in skip:
            continue
        items, hx, hy = small_part(q)
        cx, cy = p(q.x, q.y)
        out.append(group(items, cx, cy, -q.rot))
        if q.footprint.split(":")[1].startswith("TSSOP"):
            out.append(text(cx, cy + 0.3, q.value[:8], 0.8, "middle", fill="#9ca3af"))
        vertical = round(q.rot) % 180 == 90
        ex_, ey_ = (hy, hx) if vertical else (hx, hy)  # half extents on the sheet
        taken.append((cx - ex_, cy - ey_, cx + ex_, cy + ey_))
        placed.append((q.ref, cx, cy, ex_, ey_, vertical and max(hx, hy) < 1.3))
    for ref, cx, cy, ex_, ey_, upright in placed:
        out.append(ref_label(ref, cx, cy, ex_, ey_, upright, taken))
    return out


def ref_label(ref, cx, cy, ex_, ey_, upright, taken, size=0.9, gap=0.25):
    """Silkscreen reference designator in the first free spot: beyond the ends of a part standing up (reading
    upwards), else above, below, left or right of it. Adds its box to taken."""
    tl, th = len(ref) * 0.6 * size, size * 0.75
    spots = []
    if upright:
        spots += [("v", cx, cy - ey_ - gap - tl / 2), ("v", cx, cy + ey_ + gap + tl / 2)]
    spots += [
        ("h", cx, cy - ey_ - gap - th / 2),
        ("h", cx, cy + ey_ + gap + th / 2),
        ("h", cx - ex_ - gap - tl / 2, cy),
        ("h", cx + ex_ + gap + tl / 2, cy),
    ]

    def box(kind, x, y):
        w, h = (tl, th) if kind == "h" else (th, tl)
        return x - w / 2, y - h / 2, x + w / 2, y + h / 2

    def clear(b):
        return all(b[2] <= t[0] or b[0] >= t[2] or b[3] <= t[1] or b[1] >= t[3] for t in taken)

    kind, x, y = next((s for s in spots if clear(box(*s))), spots[0])
    taken.append(box(kind, x, y))
    if kind == "h":
        return text(x, y + th / 2, ref, size, "middle", "bold", SILK)
    return text(x + th / 2, y + tl / 2, ref, size, "start", "bold", SILK, rot=-90)


# ---- Part wraps -----------------------------------------------------------------------------------------------


def face_items(b, side, L_, T, ink):
    """Decoration and text for one face, centred on (0, 0): L_ along the text, T across; +y towards the board."""
    items = []
    mating = side == {"left": "W", "right": "E", "top": "N", "bottom": "S"}.get(b.edge)
    if mating:
        z = T / 2 - next(c.axis for c in L.CONNECTORS if c.ref == b.ref)  # opening centre, local y
        if b.kind == "usb":
            items += [rect(-4.17, z - 1.28, 8.34, 2.56, fill="#111", stroke="none", width=0, rx=1.2)]
            items += [rect(-3.3, z - 0.35, 6.6, 0.7, fill="#d1d5db", stroke="none", width=0)]
        elif b.kind == "sd":
            items += [rect(-5.5, z - 0.5, 11.0, 1.0, fill="#111", stroke="none", width=0, rx=0.3)]
        elif b.kind == "jack":
            items += [
                circle(0, z, 2.4, fill="#6b7280", stroke="none", width=0),
                circle(0, z, 1.8, fill="#000", stroke="none", width=0),
            ]
        else:
            pitch = 2.0 if "PH" in b.part else 2.5
            n = round((L_ - (3.9 if pitch == 2.0 else 4.9)) / pitch) + 1
            for k in range(n):
                x = (k - (n - 1) / 2) * pitch
                items.append(rect(x - 0.7, z - 0.7, 1.4, 1.4, fill="#3f3f46", stroke="none", width=0))
        return items
    if side == "top":
        if b.kind == "jst" and b.edge == "up":  # top-entry header: the four contact cavities, labels under them
            for k in range(4):
                x = (k - 1.5) * 2.5
                items.append(rect(x - 0.75, -T / 2 + 0.7, 1.5, 1.5, fill="#3f3f46", stroke="none", width=0))
            s = f"{b.ref} {b.label}"
            items.append(text(0, T / 2 - 0.9, s, fit(s, L_, T / 2, 2.4), "middle", "bold", ink))
            return items
        if b.kind == "switch":
            items.append(circle(0, 0, 1.6, fill="#6b7280", stroke="none", width=0))
            items.append(text(0, 0.35, b.label, fit(b.label, 3.0, 1.2, 1.0), "middle", "bold", "#fff"))
            return items
        if b.kind == "module":
            items.append(
                rect(-L_ / 2 + 0.6, -T / 2 + 0.6, L_ - 1.2, T - 1.2, fill="#e5e7eb", stroke="#9ca3af", width=0.2)
            )
            lines = [(b.ref, 3.2), ("ESP32-S3-WROOM-1", 1.8), (b.part, 1.4)]
        else:
            lines = [(b.label, 2.8), (b.ref, 2.0)]
            if T > 8:
                lines.append((b.part, 1.4))
    elif side in ("N", "S"):
        lines = [(f"{b.ref}  {b.label}", 2.6), (b.part, 1.5)] if T >= 4 else [(f"{b.ref} {b.label}", 2.2)]
    else:
        lines = [(b.ref, 2.4)]
    if b.kind == "module" and side != "top":
        items.append(rect(-L_ / 2, T / 2 - 0.8, L_, 0.8, fill="#262626", stroke="none", width=0))  # module PCB edge
    sizes = [fit(s, L_, T / len(lines), m) for s, m in lines]
    y = -sum(sizes) * 1.15 / 2
    for (s, _), size in zip(lines, sizes):
        y += size * 1.15
        items.append(text(0, y - size * 0.22, s, size, "middle", "bold", ink))
    return items


def wrap(b, ox, oy):
    """Cross-shaped net: the top face in the middle (board top view, back edge up), a side on each edge."""
    w, d, h = b.x1 - b.x0, b.y1 - b.y0, b.height
    fill, ink = STYLE[b.kind]
    tx, ty = ox + h, oy + h
    out = []
    faces = [  # side, x, y, width, height on the sheet, text rotation
        ("top", tx, ty, w, d, 0),
        ("N", tx, oy, w, h, 180),
        ("S", tx, ty + d, w, h, 0),
        ("W", ox, ty, h, d, 90),
        ("E", tx + w, ty, h, d, -90),
    ]
    for side, x, y, fw, fh, rot in faces:
        out.append(rect(x, y, fw, fh, fill=fill, stroke="none", width=0))
        L_, T = (fh, fw) if rot in (90, -90) else (fw, fh)
        out.append(group(face_items(b, side, L_, T, ink), x + fw / 2, y + fh / 2, rot))
    out.append(
        poly(
            [
                (tx, oy),
                (tx + w, oy),
                (tx + w, ty),
                (tx + w + h, ty),
                (tx + w + h, ty + d),
                (tx + w, ty + d),
                (tx + w, ty + d + h),
                (tx, ty + d + h),
                (tx, ty + d),
                (ox, ty + d),
                (ox, ty),
                (tx, ty),
            ]
        )
    )
    out.append(rect(tx, ty, w, d, stroke="#6b7280", width=0.2, dash=FOLD_DASH))
    for k, cap in enumerate(captions(b)):
        out.append(text(ox + w / 2 + h, oy + d + 2 * h + 3.0 + 2.6 * k, cap, 2.0, "middle", fill="#4b5563"))
    return out


def captions(b):
    return [f"{b.ref} · {b.label}", b.part]


def wrap_size(b):
    """Room a wrap takes on the sheet, captions included: (width, height, net width)."""
    w, d, h = b.x1 - b.x0, b.y1 - b.y0, b.height
    cap_w = max(len(c) for c in captions(b)) * 0.52 * 2.0
    return max(w + 2 * h, cap_w), d + 2 * h + 6.5, w + 2 * h


WRAP_ORDER = ["U1", "J1", "J2", "J5", "J6", "J3", "J4", "SW2", "SW3"] + [f"J{n}" for n in range(7, 17)]


# ---- Hardware -------------------------------------------------------------------------------------------------


def socket_head(cx, cy):
    r = SOCKET_HEX / math.sqrt(3)
    hexagon = [(cx + r * math.cos(math.radians(60 * k)), cy + r * math.sin(math.radians(60 * k))) for k in range(6)]
    return [
        circle(cx, cy, SOCKET_HEAD_D / 2, fill="#2d2d2d"),
        poly(hexagon, fill="#0a0a0a", stroke="#9ca3af", width=0.15),
    ]


def pan_head(cx, cy):
    return [
        circle(cx, cy, PAN_HEAD_D / 2, fill=METAL),
        rect(cx - 1.3, cy - 0.28, 2.6, 0.56, fill="#4b5563", stroke="none", width=0),
        rect(cx - 0.28, cy - 1.3, 0.56, 2.6, fill="#4b5563", stroke="none", width=0),
    ]


def insert(cx, cy):
    out = [circle(cx, cy, INSERT_OD / 2, fill=GOLD), circle(cx, cy, 1.5, fill="#262626", stroke="none", width=0)]
    for k in range(12):
        a = math.radians(30 * k)
        out.append(
            line(
                cx + 1.75 * math.cos(a),
                cy + 1.75 * math.sin(a),
                cx + 2.2 * math.cos(a),
                cy + 2.2 * math.sin(a),
                "#8a6d1f",
                0.15,
            )
        )
    return out


def foot(cx, cy):
    return [
        circle(cx, cy, FOOT_D / 2, fill="#3b3b3b"),
        circle(cx - 1.0, cy - 1.0, 1.3, fill="#5b5b5b", stroke="none", width=0),
    ]


def screw_side(x, y, head_d, head_k, length, socket):
    """Side view at 1:1 (reference, not to cut): head on the left, shank to the right."""
    out = [rect(x, y - head_d / 2, head_k, head_d, fill="#2d2d2d" if socket else METAL, stroke="#000", width=0.15)]
    out.append(rect(x + head_k, y - 1.5, length, 3.0, fill="#9ca3af", stroke="#000", width=0.15))
    k = 0.5
    while k < length:
        out.append(line(x + head_k + k, y - 1.5, x + head_k + k, y + 1.5, "#6b7280", 0.1))
        k += 0.5
    return out


def hardware_page():
    vx0, vy0, vx1, vy1 = E.velcro_area()
    page = Page(
        "Hardware at 1:1",
        [
            "Cut out and stick on where the real part goes. Spares included. Side views are for reference only.",
            f"Enclosure {E.OW:g} × {E.OH:g} mm; positions are in docs/pages/enclosure.md (underside drawing).",
        ],
    )
    y = page.top + 2
    rows = [
        (
            f"Case screws · M3 × {E.CASE_SCREW_L} socket head (ISO 4762), head Ø{SOCKET_HEAD_D:g} · 4 + 2 spare",
            "Underside, the four corner counterbores (Ø" + f"{E.CASE_HEAD_D:g}" + ").",
            socket_head,
            6,
            SOCKET_HEAD_D,
            (SOCKET_HEAD_D, SOCKET_HEAD_K, E.CASE_SCREW_L, True),
        ),
        (
            f"Board screws · M3 × 6 pan head (ISO 7045), head Ø{PAN_HEAD_D:g} · 4 + 2 spare",
            "On the board's four mounting holes, H1-H4 (on top of the board sticker).",
            pan_head,
            6,
            PAN_HEAD_D,
            (PAN_HEAD_D, PAN_HEAD_K, 6.0, False),
        ),
        (
            f"Heat-set inserts · M3 × {INSERT_L:g}, Ø{INSERT_OD:g} · 8 + 2 spare",
            "Tops of the four board standoffs and the four corner bosses inside the top.",
            insert,
            10,
            INSERT_OD,
            None,
        ),
        (
            f"Rubber feet · Ø{FOOT_D:g} (3M Bumpon SJ5302 type) · 4 + 2 spare",
            f"Underside, in the Ø{E.FOOT_D:g} recesses {E.FOOT_INSET:g} mm in from each corner.",
            foot,
            6,
            FOOT_D,
            None,
        ),
    ]
    for title, where, icon, n, d, side in rows:
        page.add(text(MARGIN, y, title, 3.2, weight="bold"), text(MARGIN, y + 4.0, where, 2.8, fill="#374151"))
        cy = y + 6.5 + d / 2
        for k in range(n):
            page.add(*icon(MARGIN + d / 2 + 1 + k * (d + 3.0), cy))
        if side:
            hd, hk, length, socket = side
            sx = MARGIN + 6 * (d + 3.0) + 10
            page.add(*screw_side(sx, cy, hd, hk, length, socket))
            page.add(text(sx, cy + hd / 2 + 3.0, f"side view, {length:g} mm under the head", 2.4, fill="#6b7280"))
        y = cy + d / 2 + 9.0
    # Velcro: two strips side by side fill the flat area between the keyholes
    aw, ah = vx1 - vx0, vy1 - vy0
    sw = min(VELCRO_W, math.floor((aw - 2.0) / 2 * 2) / 2)  # to the half millimetre
    sl = ah - 3.0
    page.add(
        text(MARGIN, y, f"Velcro · two strips {sw:g} × {sl:g} per side (hook and loop)", 3.2, weight="bold"),
        text(
            MARGIN,
            y + 4.0,
            f"Underside, side by side in the {aw:g} × {ah:g} mm flat area between the keyhole slots (instead of the feet).",
            2.8,
            fill="#374151",
        ),
    )
    y += 7.0
    for k, (kind, name) in enumerate([("hook", "HOOK"), ("hook", "HOOK"), ("loop", "LOOP"), ("loop", "LOOP")]):
        x = MARGIN + 1 + k * (sw + 6.0)
        page.add(rect(x, y, sw, sl, fill=f"url(#{kind})"))
        page.add(text(x + sw / 2, y + sl / 2, f"VELCRO {name}", 2.6, "middle", "bold", "#374151", rot=-90))
    assert y + sl < CONTENT_BOTTOM, "hardware page overflows"
    return page


# ---- Pages ----------------------------------------------------------------------------------------------------


def overlay_page():
    svg = OVERLAY.read_text(encoding="utf-8")
    head, body = svg.split(">", 1)
    body = body.rsplit("</svg>", 1)[0]
    w = float(head.split('width="')[1].split("mm")[0])
    h = float(head.split('height="')[1].split("mm")[0])
    page = Page(
        "Lid overlay · 1:1 · two copies",
        [
            f"{w:g} × {h:g} mm. Cut along the outer edge and round the 10 button openings (thin red lines).",
            "PWR / STATUS windows (blue dashed): cut them out or leave them. BOOT / RESET: poke a pin through.",
            "Glue it into the 0.3 mm recess on top of the lid (glue stick or spray mount), or print on sticker paper.",
            f"Artwork: {OVERLAY.relative_to(ROOT).as_posix()} (regenerate with make_enclosure.py).",
        ],
    )
    x = (PAGE_W - w) / 2
    for k in range(2):
        y = page.top + 4 + k * (h + 14)
        page.add(f'<svg x="{x:.3f}" y="{y:.3f}" width="{w:g}" height="{h:g}" viewBox="0 0 {w:g} {h:g}">{body}</svg>')
    return page


def board_page():
    page = Page(
        "Board sticker · 1:1 · two copies",
        [
            f"{L.WIDTH:g} × {L.HEIGHT:g} mm board top. Parts under {L.MODEL_MIN_HEIGHT:g} mm tall are printed here; "
            "the 3D-printed board has the rest as blocks.",
            "Cut the outline, the four mounting holes and the hatched windows, slide it over the blocks and glue it down.",
            "Small-part positions: software/tools/pcb_design.py (the PCB seed); blocks: board_layout.py.",
        ],
    )
    x = (PAGE_W - L.WIDTH) / 2
    for k in range(2):
        page.add(*board_sticker(x, page.top + 4 + k * (L.HEIGHT + 12)))
    return page


def wrap_pages():
    notes = [
        "A wrap for every block on the 3D-printed board (board top view in the middle, back edge up).",
        "Cut the solid outline, fold the four sides down on the dashed lines and glue it round the block.",
        "Top label only: cut along the dashed lines instead. The face with the opening drawn on it faces out of the wall.",
    ]
    by_ref = {b.ref: b for b in blocks()}
    order = [by_ref.pop(r) for r in WRAP_ORDER if r in by_ref] + list(by_ref.values())
    pages = [Page("Part wraps · 1:1", notes)]
    x, y, row_h = MARGIN, pages[-1].top + 2, 0.0
    gap = 4.0
    for b in order:
        ww, wh, net_w = wrap_size(b)
        if x + ww > PAGE_W - MARGIN:
            x, y, row_h = MARGIN, y + row_h + gap, 0.0
        if y + wh > CONTENT_BOTTOM:
            pages.append(Page("Part wraps · 1:1 (continued)", notes))
            x, y, row_h = MARGIN, pages[-1].top + 2, 0.0
        pages[-1].add(*wrap(b, x + (ww - net_w) / 2, y))
        x += ww + gap
        row_h = max(row_h, wh)
    return pages


# ---- PDF ------------------------------------------------------------------------------------------------------


def browsers():
    """Chromium browsers that can print to PDF, Chrome first (some managed Edge installs won't run headless)."""
    found = []
    for exe in (
        shutil.which("chrome"),
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        shutil.which("google-chrome"),
        shutil.which("chromium"),
        shutil.which("msedge"),
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
    ):
        if exe and Path(exe).exists() and exe not in found:
            found.append(exe)
    return found


def write_pdf(pages, path, tmp):
    html = tmp / (path.stem + ".html")
    html.write_text(
        '<!DOCTYPE html><html><head><meta charset="utf-8"><style>'
        f"@page {{ size: {PAGE_W}mm {PAGE_H}mm; margin: 0 }} html, body {{ margin: 0; padding: 0 }} "
        "svg { display: block; break-after: page } svg:last-child { break-after: auto }"
        "</style></head><body>" + "".join(p.svg() for p in pages) + "</body></html>",
        encoding="utf-8",
    )
    path.unlink(missing_ok=True)
    for exe in browsers():
        args = ["--headless=new", "--disable-gpu", "--no-first-run", f"--user-data-dir={tmp / 'profile'}"]
        args += ["--no-pdf-header-footer", f"--print-to-pdf={path}", html.as_uri()]
        subprocess.run([exe, *args], capture_output=True, timeout=120)
        if path.exists():
            check_pdf(path, len(pages))
            return
    sys.exit("Needs Google Chrome or Microsoft Edge (headless) to print the PDFs; none of them wrote one")


def check_pdf(path, n):
    """Page size, page count and the 50 mm scale bar on every page, measured in the PDF."""
    import pymupdf

    pt = 72 / 25.4
    with pymupdf.open(path) as doc:
        if doc.page_count != n:
            sys.exit(f"{path.name}: {doc.page_count} pages, expected {n}")
        for page in doc:
            size = (page.rect.width / pt, page.rect.height / pt)
            if abs(size[0] - PAGE_W) > 0.5 or abs(size[1] - PAGE_H) > 0.5:
                sys.exit(f"{path.name}: page is {size[0]:.1f} x {size[1]:.1f} mm, expected Letter")
            bars = [
                d["rect"].width / pt
                for d in page.get_drawings()
                if d.get("fill")
                and abs(d["rect"].height / pt - 1.5) < 0.05
                and abs(d["rect"].width / pt - SCALE_BAR) < 1
            ]
            if not bars or abs(bars[0] - SCALE_BAR) > 0.05:
                sys.exit(f"{path.name}: scale bar is {bars[0] if bars else 'missing'} mm, expected {SCALE_BAR:g}")


def main():
    import pymupdf

    if not OVERLAY.exists():
        sys.exit(f"{OVERLAY.relative_to(ROOT)} is missing: run make_enclosure.py first")
    sheets = [
        ("darko_mockup_lid_overlay.pdf", [overlay_page()]),
        ("darko_mockup_board_sticker.pdf", [board_page()]),
        ("darko_mockup_part_wraps.pdf", wrap_pages()),
        ("darko_mockup_hardware.pdf", [hardware_page()]),
    ]
    OUT.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as t:
        for name, pages in sheets:
            write_pdf(pages, OUT / name, Path(t))
    combined = pymupdf.open()
    for name, _ in sheets:
        with pymupdf.open(OUT / name) as doc:
            combined.insert_pdf(doc)
    combined.save(OUT / "darko_mockup_all.pdf", garbage=3, deflate=True)
    combined.close()
    for f in sorted(OUT.glob("*.pdf")):
        print(f"Wrote {f.relative_to(ROOT)} ({f.stat().st_size // 1024} KB)")
    print("Scale checked: every page is Letter and its scale bar measures 50.00 mm.")


if __name__ == "__main__":
    main()
