"""Printable 1:1 sheets for the 3D-printed mock-up: lid overlay, board stickers, part wraps and hardware.

The mock-up is the printed enclosure (hardware/enclosure/manufacturing/*.stl) with the printed board model
(docs/images/models/darko_board.stl) inside. Print these sheets on paper or sticker paper at 100 % ("Actual
size"), cut them out and glue them on. Written to hardware/mockup/:
  darko_mockup_lid_overlay.pdf    the lid overlay artwork (silkscreen_overlay.svg), two copies
  darko_mockup_board_sticker.pdf  the board's top side (copper under the solder mask, pads, silkscreen and every
                                  part the board model leaves out, under board_layout.MODEL_MIN_HEIGHT) with pink
                                  cut-out windows for the blocks it has; the bottom side, mirrored; and 1.6 mm strips
                                  for the board's edges. Two copies of each
  darko_mockup_part_wraps.pdf     a fold-around wrap for every block on the board model; the middle of each
                                  wrap is that part's top view, so it can also be cut out as a plain label
  darko_mockup_hardware.pdf       case and board screws, heat-set inserts, rubber feet and velcro at 1:1
  darko_mockup_all.pdf            all of the above in one file
Every page has a 50 mm bar to check the print scale. Areas to cut out are pink.
The copper is coloured by net group (NET_GROUPS), with a key under the top stickers.

Positions come from board_layout.py (the blocks, the board, the enclosure) and pcb_design.py (the small parts),
like the PCB seed and the enclosure.

Run:  python software/tools/make_mockup_prints.py
Needs Microsoft Edge or Google Chrome (prints the SVG pages to PDF) and PyMuPDF (pip install pymupdf).
"""

import functools
import math
import re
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
DESCRIPTIONS = "darko_mockup_descriptions.md"  # the sheets' words without the artwork
OVERLAY = E.OUT / "silkscreen_overlay.svg"

# US Letter; the content stays inside 190 x 250 mm, so the sheets print on A4 too
PAGE_W, PAGE_H = 215.9, 279.4
MARGIN = 13.0
CONTENT_BOTTOM = PAGE_H - MARGIN - 12.0  # the scale bar and footer go below this
FONT = "Arial, Helvetica, sans-serif"
CUT = 0.25  # cut lines: solid black
FOLD_DASH = "1.2 0.8"  # fold lines: dashed grey
SCALE_BAR = 50.0

MASK = "#0f3a21"  # solder mask over bare board (dark, so the net colours stand out)
HOLE = "#1a1a1a"  # drilled holes that stay (pins, vias)
PINK = "#f9a8d4"  # areas to cut out
FR4 = "#cdbf86"  # board edge
SILK = "#f8fafc"
GOLD = "#c9a24a"
METAL = "#c3c8ce"

# Hardware (ISO 4762 / ISO 7045 M3 heads; insert and foot sizes from the enclosure BOM)
SOCKET_HEAD_D, SOCKET_HEAD_K, SOCKET_HEX = 5.5, 3.0, 2.5
PAN_HEAD_D, PAN_HEAD_K = 5.6, 2.4
INSERT_OD, INSERT_L = 4.6, 4.0
# 3D prints come out a little off size (the models are right), so the sheets are sized to the measured prints.
# Measure the printed board and case across x and y and put the numbers here.
PRINTED_BOARD = (99.7, 74.9)  # designed L.WIDTH x L.HEIGHT = 100 x 75; height with a JST header 11.36 (11.4)
PRINTED_CASE = (105.82, 80.75)  # designed 106 x 81 (board + 2 x (GAP + WALL)); closed height 23.27 (24)
CASE_SIZE = (L.WIDTH + 2 * (E.GAP + E.WALL), L.HEIGHT + 2 * (E.GAP + E.WALL))
BOARD_SX, BOARD_SY = PRINTED_BOARD[0] / L.WIDTH, PRINTED_BOARD[1] / L.HEIGHT
CASE_SX, CASE_SY = PRINTED_CASE[0] / CASE_SIZE[0], PRINTED_CASE[1] / CASE_SIZE[1]
BOARD_W, BOARD_H = L.WIDTH * BOARD_SX, L.HEIGHT * BOARD_SY  # the board stickers on the sheet


def stretched(items, ox, oy, sx=BOARD_SX, sy=BOARD_SY):
    """Artwork drawn at design size from (ox, oy), stretched to the printed size."""
    if sx == sy == 1:
        return list(items)
    return [
        f'<g transform="translate({ox:.3f} {oy:.3f}) scale({sx:.5f} {sy:.5f}) translate({-ox:.3f} {-oy:.3f})">'
        + "".join(items)
        + "</g>"
    ]


def stretch_note(name, design, printed):
    if design == printed:
        return f"{printed[0]:g} × {printed[1]:g} mm"
    return f"{printed[0]:g} × {printed[1]:g} mm, sized to the printed {name} (designed {design[0]:g} × {design[1]:g})"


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
    '<linearGradient id="silver" x1="0" y1="0" x2="1" y2="1">'  # exposed pads: shiny silver (HASL)
    '<stop offset="0" stop-color="#f8f9fa"/><stop offset="0.45" stop-color="#ced4da"/>'
    '<stop offset="0.55" stop-color="#9aa1a8"/><stop offset="1" stop-color="#eef0f2"/></linearGradient>'
    '<pattern id="hook" width="1.0" height="1.0" patternUnits="userSpaceOnUse">'
    '<rect width="1" height="1" fill="#e5e7eb"/><circle cx="0.5" cy="0.5" r="0.22" fill="#6b7280"/></pattern>'
    '<pattern id="loop" width="1.2" height="1.2" patternUnits="userSpaceOnUse">'
    '<rect width="1.2" height="1.2" fill="#f3f4f6"/><path d="M0 0.9 Q0.3 0.2 0.6 0.9 T1.2 0.9" fill="none" stroke="#9ca3af" stroke-width="0.15"/>'
    "</pattern>"
    "</defs>"
)


class Page:
    def __init__(self, title, notes):
        self.title, self.notes = title, list(notes)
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


# Copper colours by net group, so each circuit can be followed: (name, colour, net pattern, what it connects).
NET_GROUPS = [
    ("5 VDC rail", "#ff3b3b", r"VBUS", "USB-C J1 → U4, LDO U3, amps U2/U5, button LEDs (header pin 3)"),
    ("3V3 rail", "#ff922b", r"\+3V3", "LDO U3 → ESP32 U1, DAC U6, microSD J2, pull-ups"),
    ("GND rail", "#4dabf7", r"GND", "every part; the pours on both sides"),
    ("Micro SD card", "#22b8cf", r"SD_(CS|SCK|MOSI|MISO|DAT\d)", "microSD J2 ↔ U1 (SPI), pull-ups R4-R8"),
    (
        "Line out",
        "#e64980",
        r"LINE_[LR]|DAC_[LR]|AVDD|LDOO|CAP[PM]|VNEG|XSMT",
        "DAC U6 → R32/R33 → 3.5 mm jack J5; DAC supply, mute",
    ),
    ("LGR", "#faa2c1", r"(?!)", "the line-out branch to the L G R header J6 (shared trunk: both colours)"),
    ("SPK L", "#94d82d", r"SPKL[+-]|SD_MODE_L", "amplifier U2 → speaker header J3"),
    ("SPK R", "#20c997", r"SPKR[+-]|SD_MODE_R", "amplifier U5 → speaker header J4"),
    ("Status LEDs", "#ffffff", r"PWR_LED|STATUS(_LED)?", "POWER: 3V3 → R10 → D1 · STATUS: U1 → R35 → D2"),
    ("SW (Boot, Reset)", "#adb5bd", r"BOOT|EN", "BOOT: SW2 → U1 · RESET: SW3 → U1 EN (R3, C5)"),
    ("LED buttons: switch", "#ffd43b", r"BTN\d+", "U1 GPIO (3V3 pull-up) → header pin 1; button → pin 2, GND"),
    ("LED buttons: LED", "#fff3bf", r"LED\d+(_G|_K)?", "U1 → R11-R20 → Q1-Q10; Q drain = header pin 4 (LED −)"),
    (
        "Microcontroller",
        "#b197fc",
        r"USB_D[PN]|CC\d|I2S_\w+",
        "ESP32-S3 U1: USB data via U4, CC R1/R2, I2S to U6/U2/U5",
    ),
]
LINE_NETS = {"LINE_L", "LINE_R"}  # shared by the jack J5 (Line out) and the header J6 (LGR): split by route


def group_colour(name):
    return next(c for n, c, _, _ in NET_GROUPS if n == name)


def net_colour(net):
    net = net.lstrip("/")
    for _, c, pat, _ in NET_GROUPS:
        if re.fullmatch(pat, net):
            return c
    sys.exit(f"net {net} is in no NET_GROUPS entry")


def line_branches(segs, pads):
    """For LINE_L/LINE_R: which segments lie on the route from the DAC side (R32/R33) to the jack J5, and which on
    the route to the header J6. {segment index: {"J5", "J6"} subset}."""
    import heapq

    def key(x, y):
        return round(x, 3), round(y, 3)

    out = {}
    for net in LINE_NETS:
        idx = [i for i, sg in enumerate(segs) if sg[-1].lstrip("/") == net]
        graph = {}
        for i in idx:
            _, x1, y1, x2, y2, _, _ = segs[i]
            a, b = key(x1, y1), key(x2, y2)
            d = math.hypot(x2 - x1, y2 - y1)
            graph.setdefault(a, []).append((b, d, i))
            graph.setdefault(b, []).append((a, d, i))

        def nodes(refs):  # route ends inside the pads of these parts on this net
            found = set()
            for q in pads:
                if q["ref"] in refs and q["net"].lstrip("/") == net:
                    r = max(q["w"], q["h"]) / 2 + 0.05
                    found |= {n for n in graph if math.hypot(n[0] - q["x"], n[1] - q["y"]) <= r}
            return found

        src = nodes({"R32", "R33"})
        dist, prev, heap = {n: 0.0 for n in src}, {}, [(0.0, n) for n in src]
        while heap:
            d, n = heapq.heappop(heap)
            if d > dist.get(n, math.inf):
                continue
            for m, w, i in graph.get(n, []):
                if d + w < dist.get(m, math.inf):
                    dist[m], prev[m] = d + w, (n, i)
                    heapq.heappush(heap, (d + w, m))
        for ref in ("J5", "J6"):
            ends = [n for n in nodes({ref}) if n in dist]
            if not ends:
                continue
            n = min(ends, key=dist.get)
            while n in prev:
                n, i = prev[n]
                out.setdefault(i, set()).add(ref)
    return out


BUTTON_LOOPS = (
    "Button n: switch loop U1 → BTNn (yellow) → pin 1 → button → pin 2 → GND (blue). "
    "LED loop 5 V (red) → pin 3 → LED → pin 4 → Qn → GND (Qn driven from U1, pale yellow)."
)


def legend(x, y, width):
    """Key to the net colours: (items, height)."""
    out = [text(x, y + 3.0, "Copper colours (traces, vias and pours, by net)", 3.0, weight="bold")]
    out.append(
        text(
            x,
            y + 7.0,
            BUTTON_LOOPS,
            2.4,
            fill="#374151",
        )
    )
    col_w, row_h = width / 2, 4.3
    for k, (name, colour, _, what) in enumerate(NET_GROUPS):
        cx, cy = x + (k % 2) * col_w, y + 11.5 + (k // 2) * row_h
        out += [
            rect(cx, cy - 1.6, 7.0, 2.2, fill=MASK, stroke="none", width=0),
            line(cx + 0.8, cy - 0.5, cx + 6.2, cy - 0.5, colour, 0.8),
            text(cx + 8.5, cy - 0.2, name, 2.4, weight="bold"),
            text(cx + 8.5, cy + 2.1, what, 1.8, fill="#4b5563"),
        ]
    return out, 11.5 + (len(NET_GROUPS) + 1) // 2 * row_h


# The copper comes from the routed rev A KiCad board in git history (Altium was seeded from it, so the traces
# are the same apart from later touch-ups in Altium). KiCad page = board mm + (50, 50), y down (make_pcb.OX/OY).
COPPER_REV, COPPER_FILE = "2d0ecdc", "hardware/pcb/darko_mp3.kicad_pcb"
KICAD_X0, KICAD_Y0 = 50.0, 50.0


def parse_sexpr(src):
    stack = [[]]
    for m in re.finditer(r'\(|\)|"(?:[^"\\]|\\.)*"|[^\s()"]+', src):
        t = m.group(0)
        if t == "(":
            stack.append([])
        elif t == ")":
            node = stack.pop()
            stack[-1].append(node)
        else:
            stack[-1].append(t[1:-1] if t.startswith('"') else t)
    return stack[0][0]


def kids(node, key):
    return [c for c in node if isinstance(c, list) and c and c[0] == key]


def one(node, key):
    k = kids(node, key)
    return k[0] if k else None


def nums(node):
    return [float(t) for t in node[1:] if isinstance(t, str) and re.fullmatch(r"-?[\d.]+", t)]


@functools.cache
def copper():
    """Traces, vias, pour fills and pads of the routed board, in KiCad page mm."""
    r = subprocess.run(
        ["git", "-C", str(ROOT), "show", f"{COPPER_REV}:{COPPER_FILE}"],
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    if r.returncode:
        sys.exit(f"Can't read {COPPER_FILE} at commit {COPPER_REV} (needs the full git history): {r.stderr.strip()}")
    tree = parse_sexpr(r.stdout)
    segs = [
        (one(t, "layer")[1], *nums(one(t, "start")), *nums(one(t, "end")), nums(one(t, "width"))[0], one(t, "net")[-1])
        for t in kids(tree, "segment")
    ]
    vias = [
        (*nums(one(v, "at"))[:2], nums(one(v, "size"))[0], nums(one(v, "drill"))[0], one(v, "net")[-1])
        for v in kids(tree, "via")
    ]
    zones = []
    for z in kids(tree, "zone"):
        for f in kids(z, "filled_polygon"):
            net = one(z, "net")[-1] if one(z, "net") else ""
            zones.append((one(f, "layer")[1], [tuple(nums(xy)) for xy in kids(one(f, "pts"), "xy")], net))
    pads = []
    for fp in kids(tree, "footprint"):
        fx, fy, *fa = nums(one(fp, "at"))
        ref = next((pr[2] for pr in kids(fp, "property") if pr[1] == "Reference"), "")
        t = math.radians(fa[0] if fa else 0.0)
        for pd in kids(fp, "pad"):
            px, py, *pa = nums(one(pd, "at"))
            w, h = nums(one(pd, "size"))[:2]
            drill = nums(one(pd, "drill")) if one(pd, "drill") else []
            rr = nums(one(pd, "roundrect_rratio"))[0] if one(pd, "roundrect_rratio") else 0.25
            pads.append(
                {
                    "x": fx + px * math.cos(t) + py * math.sin(t),
                    "y": fy - px * math.sin(t) + py * math.cos(t),
                    "w": w,
                    "h": h,
                    "angle": pa[0] if pa else (fa[0] if fa else 0.0),
                    "shape": pd[3],
                    "kind": pd[2],
                    "layers": one(pd, "layers")[1:],
                    "drill": drill,
                    "rr": rr,
                    "ref": ref,
                    "net": one(pd, "net")[-1] if one(pd, "net") else "",
                }
            )
    return segs, vias, zones, pads


def copper_items(side, ox, oy):
    """One copper layer under the solder mask, with its exposed pads, as seen from that side (bottom mirrored)."""
    layer, sign = ("F.Cu", 1) if side == "top" else ("B.Cu", -1)

    def p(kx, ky):
        x = kx - KICAD_X0
        return ox + (x if side == "top" else L.WIDTH - x), oy + ky - KICAD_Y0

    segs, vias, zones, pads = copper()
    out = [  # pours: the net colour, toned down so the traces on top stay readable
        f'<polygon points="{" ".join(f"{a:.3f},{b:.3f}" for a, b in (p(*xy) for xy in pts))}" '
        f'fill="{net_colour(net)}" fill-opacity="0.28"/>'
        for lay, pts, net in zones
        if lay == layer
    ]
    branches = line_branches(segs, pads)

    def trace(a, b, c, d, colour, w):
        return (
            f'<line x1="{a:.3f}" y1="{b:.3f}" x2="{c:.3f}" y2="{d:.3f}" stroke="{colour}" '
            f'stroke-width="{w:.3f}" stroke-linecap="round"/>'
        )

    for i, (lay, x1, y1, x2, y2, w, net) in enumerate(segs):
        if lay != layer:
            continue
        (a, b), (c, d) = p(x1, y1), p(x2, y2)
        w = max(w, 0.3)
        to = branches.get(i, set())
        if net.lstrip("/") in LINE_NETS and to == {"J6"}:
            out.append(trace(a, b, c, d, group_colour("LGR"), w))
        elif to == {"J5", "J6"}:  # shared trunk: Line out with an LGR core
            out += [trace(a, b, c, d, net_colour(net), w), trace(a, b, c, d, group_colour("LGR"), w * 0.4)]
        else:
            out.append(trace(a, b, c, d, net_colour(net), w))
    if side == "bottom":
        out += xray_traces(segs, vias, p)
    for x, y, size, drill, net in vias:  # solid circles in the net colour
        out.append(circle(*p(x, y), size / 2, fill=net_colour(net), stroke="#06170d", width=0.05))
    ended, ends = terminations(segs, vias, pads)
    for i, q in enumerate(pads):
        if not (layer in q["layers"] or "*.Cu" in q["layers"]) or q["kind"] == "np_thru_hole":
            if q["kind"] == "np_thru_hole" and q["drill"]:
                cx, cy = p(q["x"], q["y"])
                out.append(circle(cx, cy, q["drill"][0] / 2, fill=HOLE, stroke="none", width=0))
            continue
        w, h = q["w"], q["h"]
        rx = {"circle": min(w, h) / 2, "oval": min(w, h) / 2, "roundrect": q["rr"] * min(w, h)}.get(q["shape"], 0)
        rr = f"{rx:.3f}" if rx else None
        fill = net_colour(ended[i][0]) if side == "top" and i in ended else "url(#silver)"
        items = [rect(-w / 2, -h / 2, w, h, fill=fill, stroke="#6c757d", width=0.04, rx=rr)]
        if q["drill"]:
            dw = q["drill"][0]
            dh = q["drill"][1] if len(q["drill"]) > 1 else dw
            items.append(rect(-dw / 2, -dh / 2, dw, dh, fill=HOLE, stroke="none", width=0, rx=f"{min(dw, dh) / 2:.3f}"))
        cx, cy = p(q["x"], q["y"])
        out.append(group(items, cx, cy, -sign * q["angle"]))
    keep_out = []
    if side == "top":
        for blk in blocks():
            (bx0, by0), (bx1, by1) = p(KICAD_X0 + blk.x0, KICAD_Y0 + L.HEIGHT - blk.y1), p(
                KICAD_X0 + blk.x1, KICAD_Y0 + L.HEIGHT - blk.y0
            )
            keep_out.append((min(bx0, bx1) - 0.3, min(by0, by1) - 0.3, max(bx0, bx1) + 0.3, max(by0, by1) + 0.3))
    tags = net_tags(segs, layer, p, keep_out)
    if side == "bottom":  # squares: through-hole pins a trace ends on (either side), and other bottom trace ends
        marks = [
            (q["x"], q["y"], *ended[i][::-1]) for i, q in enumerate(pads) if i in ended and q["kind"] == "thru_hole"
        ]
        marks += [
            e for e in ends["B.Cu"] if not any(pad_contains(q, e[0], e[1]) for q in pads if q["kind"] == "thru_hole")
        ]
        for x, y, w, net in marks:
            cx, cy = p(x, y)
            a = max(2 * w, 0.7)
            out.append(rect(cx - a / 2, cy - a / 2, a, a, fill=net_colour(net), stroke="#06170d", width=0.05))
    return out + tags


LABELLED_NETS = r"BTN\d+|LED\d+(_G|_K)?|SD_(CS|SCK|MOSI|MISO|DAT\d)"  # tagged along their traces
NET_TAG_SIZE = 0.85  # mm text
NET_TAG_SPACING = 14.0  # mm between tags of one net on one side


def net_tag_text(net):
    net = net.lstrip("/")
    m = re.fullmatch(r"LED(\d+)_([GK])", net)
    if m:
        return f"LED{m.group(1)} {'gate' if m.group(2) == 'G' else 'K'}"
    return net.replace("SD_", "SD ")


def net_tags(segs, layer, p, keep_out):
    """Name tags on the longer runs of the button, LED and microSD nets, spaced along each net, reading left to
    right (or upwards). keep_out: sheet boxes to stay off (cut-out windows)."""
    out, placed, taken = [], {}, list(keep_out)
    size = NET_TAG_SIZE
    order = sorted(
        (sg for sg in segs if sg[0] == layer and re.fullmatch(LABELLED_NETS, sg[-1].lstrip("/"))),
        key=lambda sg: -math.hypot(sg[3] - sg[1], sg[4] - sg[2]),
    )
    for lay, x1, y1, x2, y2, w, net in order:
        label = net_tag_text(net)
        tl = len(label) * 0.6 * size + 0.8
        (a, b), (c, d) = p(x1, y1), p(x2, y2)
        length = math.hypot(c - a, d - b)
        if length < tl + 1.2:
            break  # sorted by length: the rest are shorter
        cx, cy = (a + c) / 2, (b + d) / 2
        if any(math.hypot(cx - px, cy - py) < NET_TAG_SPACING for px, py in placed.get(net, [])):
            continue
        ang = math.degrees(math.atan2(d - b, c - a))
        if ang > 90:
            ang -= 180
        elif ang <= -90:
            ang += 180
        t = math.radians(ang)
        hw = abs(tl / 2 * math.cos(t)) + abs(size * 0.6 * math.sin(t))
        hh = abs(tl / 2 * math.sin(t)) + abs(size * 0.6 * math.cos(t))
        box = (cx - hw, cy - hh, cx + hw, cy + hh)
        if any(box[2] > q[0] and box[0] < q[2] and box[3] > q[1] and box[1] < q[3] for q in taken):
            continue
        taken.append(box)
        placed.setdefault(net, []).append((cx, cy))
        colour = net_colour(net)
        out.append(
            f'<g transform="translate({cx:.3f} {cy:.3f}) rotate({ang:.1f})">'
            f'<rect x="{-tl / 2:.3f}" y="{-size * 0.62:.3f}" width="{tl:.3f}" height="{size * 1.24:.3f}" rx="0.3" '
            f'fill="{MASK}" stroke="{colour}" stroke-width="0.1"/>'
            f'<text x="0" y="{size * 0.36:.3f}" font-size="{size:g}" font-weight="bold" text-anchor="middle" '
            f'fill="{colour}">{escape(label)}</text></g>'
        )
    return out


def trace_ends(segs, vias, layer):
    """Where traces on this layer end (not at a via or another trace): [(x, y, width, net)], KiCad page mm."""
    count = {}
    for lay, x1, y1, x2, y2, w, net in segs:
        if lay == layer:
            for xy in ((x1, y1), (x2, y2)):
                k = (round(xy[0], 3), round(xy[1], 3))
                n, w0, _ = count.get(k, (0, 0.0, net))
                count[k] = (n + 1, max(w, w0), net)
    at_via = {(round(x, 3), round(y, 3)) for x, y, _, _, _ in vias}
    return [(*k, w, net) for k, (n, w, net) in count.items() if n == 1 and k not in at_via]


def pad_contains(q, x, y):
    t = math.radians(q["angle"])
    dx, dy = x - q["x"], y - q["y"]
    lx, ly = dx * math.cos(t) - dy * math.sin(t), dx * math.sin(t) + dy * math.cos(t)
    return abs(lx) <= q["w"] / 2 + 0.05 and abs(ly) <= q["h"] / 2 + 0.05


def terminations(segs, vias, pads):
    """Pads a trace ends on: {pad index: net}. A through-hole pin counts on both sides, whichever layer the trace
    is on; a surface pad only for traces on its own layer."""
    ends = {lay: trace_ends(segs, vias, lay) for lay in ("F.Cu", "B.Cu")}
    out = {}
    for i, q in enumerate(pads):
        if q["kind"] == "np_thru_hole":
            continue
        tht = q["kind"] == "thru_hole"
        layers = [lay for lay in ("F.Cu", "B.Cu") if tht or lay in q["layers"]]
        for lay in layers:
            hit = next((e for e in ends[lay] if pad_contains(q, e[0], e[1])), None)
            if hit:
                out[i] = (hit[3], hit[2])
                break
    return out, ends


def clip(x1, y1, x2, y2, rx0, ry0, rx1, ry1):
    """The part of a segment inside a rectangle (Liang-Barsky), or None."""
    t0, t1, dx, dy = 0.0, 1.0, x2 - x1, y2 - y1
    for pv, qv in ((-dx, x1 - rx0), (dx, rx1 - x1), (-dy, y1 - ry0), (dy, ry1 - y1)):
        if pv == 0:
            if qv < 0:
                return None
            continue
        r = qv / pv
        if pv < 0:
            t0 = max(t0, r)
        else:
            t1 = min(t1, r)
        if t0 > t1:
            return None
    return x1 + t0 * dx, y1 + t0 * dy, x1 + t1 * dx, y1 + t1 * dy


def xray_traces(segs, vias, p):
    """Bottom sticker: where a net vias up under a top-side part and runs on the top under it, follow that top
    trace with a dashed line in the net colour, up to the edge of the part."""
    out = []
    for b in blocks():
        # the part's footprint in KiCad page mm
        rx0, rx1 = KICAD_X0 + b.x0, KICAD_X0 + b.x1
        ry0, ry1 = KICAD_Y0 + L.HEIGHT - b.y1, KICAD_Y0 + L.HEIGHT - b.y0
        nets = {net for x, y, _, _, net in vias if rx0 <= x <= rx1 and ry0 <= y <= ry1}
        for lay, x1, y1, x2, y2, w, net in segs:
            if lay != "F.Cu" or net not in nets:
                continue
            c = clip(x1, y1, x2, y2, rx0, ry0, rx1, ry1)
            if c:
                (a, bb), (cc, d) = p(c[0], c[1]), p(c[2], c[3])
                out.append(
                    f'<line x1="{a:.3f}" y1="{bb:.3f}" x2="{cc:.3f}" y2="{d:.3f}" stroke="{net_colour(net)}" '
                    f'stroke-width="{max(w, 0.3):.3f}" stroke-dasharray="0.7 0.45"/>'
                )
    return out


# Board key rows: (symbol, small part to draw, label, what it means: for the descriptions document)
KEY_ROWS = [
    ("part", dict(footprint="R_SMD:R_0603_1608Metric", value=""), "Resistor (0603)", "black chip with silver ends"),
    ("part", dict(footprint="C_SMD:C_0805_2012Metric", value=""), "Capacitor (0402-0805)", "tan chip with silver ends"),
    ("part", dict(footprint="L_SMD:L_0603_1608Metric", value=""), "Ferrite bead (FB1)", "grey chip with silver ends"),
    (
        "part",
        dict(footprint="LED_SMD:LED_0603_1608Metric", value="red"),
        "LED (D1 red, D2 green)",
        "white chip with a coloured dot",
    ),
    (
        "part",
        dict(footprint="Package_TO_SOT_SMD:SOT-23", value=""),
        "Transistor / small IC (SOT-23)",
        "black body, three legs",
    ),
    (
        "part",
        dict(footprint="Package_DFN_QFN:TQFN-16", value=""),
        "IC (QFN, TSSOP)",
        "black body ringed with pads; the TSSOP DAC U6 is labelled PCM5102A",
    ),
    ("pad", None, "Exposed pad (silver)", "copper with no solder mask, where a part is soldered"),
    ("pin", None, "Through-hole pin", "silver ring with a dark drilled hole; goes through the board"),
    ("via", None, "Via (net colour)", "solid circle in its net's colour: a trace changing sides"),
    (
        "endpad",
        None,
        "Trace ends on pad (top)",
        "a pad a trace ends on is filled in that trace's colour; through-hole pins count from either side",
    ),
    (
        "end",
        None,
        "Trace ends (bottom)",
        "a square in the trace's colour where a bottom trace ends, or where a trace on either side ends on a through-hole pin",
    ),
    ("pour", None, "Ground pour (copper fill)", "pale blue fill: the GND copper on both sides"),
    (
        "keepout",
        None,
        "Keep-out / no fill (bare board)",
        "plain dark board with no copper, e.g. under the antenna end of U1",
    ),
    ("cut", None, "Cut out", "pink: cut these areas out"),
    ("xray", None, "Top-side part (x-ray)", "bottom only: solid white outline of a tall part on the top side"),
    (
        "dash",
        None,
        "Top trace under it (x-ray)",
        "bottom only: dashed line in the net colour, a top trace under that part, followed to its edge",
    ),
]
BOTTOM_ONLY = {"xray", "dash"}


def piece_key(x, y, width, bottom=False):
    """Key to the pieces drawn on the board stickers, symbols enlarged KEY_SCALE times: (items, height)."""
    from types import SimpleNamespace as NS

    k = KEY_SCALE
    out = [
        text(x, y + 3.0, "Board key", 3.0, weight="bold"),
        text(x, y + 6.2, "symbols enlarged", 2.0, fill="#6b7280"),
    ]
    rows = [
        (kind, NS(**part) if part else None, label)
        for kind, part, label, _ in KEY_ROWS
        if bottom or kind not in BOTTOM_ONLY
    ]
    tile_w, tile_h, row_h = 9.0, 4.4, 5.4
    yy = y + 9.0
    for kind, part, label in rows:
        cx, cy = x + tile_w / 2, yy + tile_h / 2
        out.append(rect(x, yy, tile_w, tile_h, fill=MASK, stroke="none", width=0))
        if kind == "part":
            items, hx, hy = small_part(part)
            sc = min(k, (tile_w - 1.2) / (2 * hx), (tile_h - 0.8) / (2 * hy))
            out.append(f'<g transform="translate({cx:.3f} {cy:.3f}) scale({sc:.3f})">' + "".join(items) + "</g>")
        elif kind == "pad":
            out.append(rect(cx - 2.0, cy - 1.2, 4.0, 2.4, fill="url(#silver)", stroke="#6c757d", width=0.08, rx="0.4"))
        elif kind == "pin":
            out += [
                circle(cx, cy, 1.7, fill="url(#silver)", stroke="#6c757d", width=0.08),
                circle(cx, cy, 0.9, fill=HOLE, stroke="none", width=0),
            ]
        elif kind == "via":
            for j, g in enumerate(("GND rail", "3V3 rail", "LED buttons: switch")):
                out.append(circle(cx - 2.6 + 2.6 * j, cy, 0.9, fill=group_colour(g), stroke="#06170d", width=0.08))
        elif kind == "endpad":
            out += [
                line(x + 0.8, cy, cx, cy, group_colour("LED buttons: switch"), 0.6),
                rect(
                    cx - 0.4,
                    cy - 1.2,
                    3.0,
                    2.4,
                    fill=group_colour("LED buttons: switch"),
                    stroke="#6c757d",
                    width=0.08,
                    rx="0.4",
                ),
            ]
        elif kind == "end":
            out += [
                line(x + 0.8, cy, cx, cy, group_colour("5 VDC rail"), 0.6),
                rect(cx - 0.9, cy - 0.9, 1.8, 1.8, fill=group_colour("5 VDC rail"), stroke="#06170d", width=0.08),
            ]
        elif kind == "pour":
            out.append(
                f'<rect x="{x + 0.6:.3f}" y="{yy + 0.6:.3f}" width="{tile_w - 1.2:.3f}" height="{tile_h - 1.2:.3f}" fill="{group_colour("GND rail")}" fill-opacity="0.28"/>'
            )
        elif kind == "keepout":
            out.append(
                rect(
                    x + 0.6,
                    yy + 0.6,
                    tile_w - 1.2,
                    tile_h - 1.2,
                    fill=MASK,
                    stroke="#6b7280",
                    width=0.12,
                    dash="0.5 0.4",
                )
            )
        elif kind == "cut":
            out.append(rect(x + 0.6, yy + 0.6, tile_w - 1.2, tile_h - 1.2, fill=PINK, stroke="#000", width=CUT))
        elif kind == "xray":
            out.append(rect(x + 1.0, yy + 0.8, tile_w - 2.0, tile_h - 1.6, stroke=SILK, width=0.18))
        elif kind == "dash":
            out.append(
                f'<line x1="{x + 0.8:.3f}" y1="{cy:.3f}" x2="{x + tile_w - 0.8:.3f}" y2="{cy:.3f}" stroke="{group_colour("3V3 rail")}" stroke-width="0.45" stroke-dasharray="0.7 0.45"/>'
            )
        out.append(text(x + tile_w + 1.5, cy + 0.75, label, 2.1, fill="#111827"))
        yy += row_h
    return out, yy - y


KEY_SCALE = 2.5


def board_sticker(ox, oy):
    """The board's top side at 1:1 with its bottom-left corner at sheet (ox, oy + HEIGHT)."""

    def p(x, y):
        return ox + x, oy + L.HEIGHT - y

    out = [poly([p(x, y) for x, y in L.outline()], fill=MASK, stroke="none", width=0)]
    out += copper_items("top", ox, oy)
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
    out.append(poly([p(x, y) for x, y in L.outline()], stroke="#000", width=CUT))  # cut line
    out += [circle(*p(x, y), L.HOLE_D / 2, fill=PINK) for _, x, y in L.HOLES]
    # Windows for the blocks
    for b in blocks():
        x, y = p(b.x0, b.y1)
        w, h = b.x1 - b.x0, b.y1 - b.y0
        out.append(rect(x, y, w, h, fill=PINK, stroke="#000", width=CUT))
        out.append(text(x + w / 2, y + h / 2 + 0.6, b.ref, fit(b.ref, w, h, 1.8), "middle", "bold", "#831843"))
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


def board_bottom(ox, oy):
    """The board's bottom side at 1:1, seen from below (mirrored left to right, so it lines up when stuck on)."""

    def p(x, y):
        return ox + L.WIDTH - x, oy + L.HEIGHT - y

    outline = [p(x, y) for x, y in L.outline()]
    out = [poly(outline, fill=MASK, stroke="none", width=0)]
    out += copper_items("bottom", ox, oy)
    # X-ray: the big parts on the top side, outlined in solid white where they sit above this side
    for b in blocks():
        (x0, y0), (x1, y1) = p(b.x0, b.y1), p(b.x1, b.y0)
        x0, x1 = min(x0, x1), max(x0, x1)
        out.append(rect(x0, y0, x1 - x0, y1 - y0, stroke=SILK, width=0.18))
        size = fit(b.ref, x1 - x0, y1 - y0, 1.6)
        out.append(
            f'<text x="{(x0 + x1) / 2:.3f}" y="{(y0 + y1) / 2 + size * 0.35:.3f}" font-size="{size:.2f}" '
            f'text-anchor="middle" font-weight="bold" fill="{SILK}" fill-opacity="0.75">{b.ref}</text>'
        )
    out.append(poly(outline, stroke="#000", width=CUT))
    out += [circle(*p(x, y), L.HOLE_D / 2, fill=PINK) for _, x, y in L.HOLES]
    out.append(text(ox + L.WIDTH / 2, oy + L.HEIGHT - 2.4, "BOTTOM · seen from below", 1.8, "middle", "bold", SILK))
    return out


def edge_pieces():
    """The outline's straight edges: (name, length)."""
    pts = L.outline()
    out = []
    for (x0, y0), (x1, y1) in zip(pts, pts[1:] + pts[:1]):
        name = (
            "front"
            if y0 == y1 == 0
            else (
                "back"
                if y0 == y1 == L.HEIGHT
                else "left" if x0 == x1 == 0 else "right" if x0 == x1 == L.WIDTH else "notch"
            )
        )
        out.append((name, round(math.hypot((x1 - x0) * BOARD_SX, (y1 - y0) * BOARD_SY), 2)))
    return out


def edge_strip(x, y, name, length):
    t = L.THICKNESS
    return [
        text(x, y - 0.6, f"{name} {length:g}", 1.8, fill="#374151"),
        rect(x, y, length, t, fill=FR4, stroke="none", width=0),
        line(x, y + 0.1, x + length, y + 0.1, MASK, 0.2),
        line(x, y + t - 0.1, x + length, y + t - 0.1, MASK, 0.2),
        rect(x, y, length, t, stroke="#000", width=0.12),
    ]


def edge_strips(x0, y0):
    """One set of strips for the board's edges ({THICKNESS} mm, the board thickness): (items, height)."""
    pieces = edge_pieces()
    rows = [[q for q in pieces if q[0] in ("front", "back")], [q for q in pieces if q[0] in ("left", "right")]]
    rows.append([q for q in pieces if q[0] == "notch"])
    out, y = [], y0 + 2.4
    for row in rows:
        x = x0
        for name, length in row:
            out += edge_strip(x, y, name, length)
            x += length + (8.0 if name != "notch" else 5.0)
        y += 5.5
    return out, y - y0


_clip_ids = iter(range(1, 10_000))


# ---- Numbered detail of a crowded part (J2, U1) ---------------------------------------------------------------------

# Rails keep fixed colours; every other net takes the next colour here, and a number in a key says which it is
DETAIL_FIXED = {"GND": "#868e96", "+3V3": "#ffffff", "VBUS": "#e03131"}
DETAIL_PALETTE = [
    "#ffd43b",
    "#4dabf7",
    "#69db7c",
    "#ff8787",
    "#da77f2",
    "#ffa94d",
    "#3bc9db",
    "#a9e34b",
    "#f783ac",
    "#748ffc",
    "#ffe8cc",
    "#20c997",
    "#e599f7",
    "#fab005",
    "#c0eb75",
    "#99e9f2",
]


def part_region(ref, margin=3.0):
    b = next(b for b in blocks() if b.ref == ref)
    return b, (
        max(0.0, b.x0 - margin),
        max(0.0, b.y0 - margin),
        min(L.WIDTH, b.x1 + margin),
        min(L.HEIGHT, b.y1 + margin),
    )


def detail_nets(ref, side):
    """The nets on this side in the part's area, numbered from the top left: [(net, colour, anchor u, v)], with
    u, v in region mm (mirrored for the bottom)."""
    segs, vias, _, pads = copper()
    b, (bx0, by0, bx1, by1) = part_region(ref)
    layer, other = ("F.Cu", "B.Cu") if side == "top" else ("B.Cu", "F.Cu")
    kx0, kx1, ky0, ky1 = KICAD_X0 + bx0, KICAD_X0 + bx1, KICAD_Y0 + L.HEIGHT - by1, KICAD_Y0 + L.HEIGHT - by0
    q = detail_map(side, bx0, by0, bx1, by1)
    # the part in region mm: on the top it's cut out, so markers stay outside it
    (pu0, pv0), (pu1, pv1) = q(KICAD_X0 + b.x0, KICAD_Y0 + L.HEIGHT - b.y1), q(
        KICAD_X0 + b.x1, KICAD_Y0 + L.HEIGHT - b.y0
    )
    pu0, pu1 = min(pu0, pu1), max(pu0, pu1)

    def hidden(u, v):
        return side == "top" and pu0 - 0.3 <= u <= pu1 + 0.3 and pv0 - 0.3 <= v <= pv1 + 0.3

    anchors = {}
    for lay, x1, y1, x2, y2, w, net in segs:
        if lay not in (layer, other if side == "bottom" else layer):
            continue
        c = clip(x1, y1, x2, y2, kx0, ky0, kx1, ky1)
        if not c:
            continue
        (a, bb), (cc, d) = q(c[0], c[1]), q(c[2], c[3])
        best = None  # the longest piece of this segment outside the part (top), sampled along it
        n = max(2, int(math.hypot(cc - a, d - bb) / 0.25))
        run = []
        for t in range(n + 1):
            u, v = a + (cc - a) * t / n, bb + (d - bb) * t / n
            if hidden(u, v):
                run = []
                continue
            run.append((u, v))
            if best is None or len(run) > len(best):
                best = list(run)
        if not best or len(best) < 2:
            continue
        length = math.hypot(best[-1][0] - best[0][0], best[-1][1] - best[0][1]) * (1.0 if lay == layer else 0.3)
        if length > anchors.get(net, (0,))[0]:
            mid = best[len(best) // 2]
            anchors[net] = (length, *mid)
    for x, y, _, _, net in vias:
        if kx0 <= x <= kx1 and ky0 <= y <= ky1 and net not in anchors and not hidden(*q(x, y)):
            anchors[net] = (0.0, *q(x, y))
    if side == "top":  # nets that only run under the part: mark them just outside the part's pad for that net
        for pd in pads:
            if pd["ref"] != ref or not pd["net"] or pd["net"] in anchors:
                continue
            u, v = q(pd["x"], pd["y"])
            edges = [
                (u - pu0, (pu0 - 1.0, v)),
                (pu1 - u, (pu1 + 1.0, v)),
                (v - pv0, (u, pv0 - 1.0)),
                (pv1 - v, (u, pv1 + 1.0)),
            ]
            anchors[pd["net"]] = (0.0, *min(edges)[1])
    nets = sorted(anchors, key=lambda n: (round(anchors[n][2] / 3), anchors[n][1]))
    out, k = [], 0
    for net in nets:
        name = net.lstrip("/")
        colour = DETAIL_FIXED.get(name)
        if colour is None:
            colour = DETAIL_PALETTE[k % len(DETAIL_PALETTE)]
            k += 1
        out.append((net, colour, anchors[net][1], anchors[net][2]))
    return out


def detail_map(side, bx0, by0, bx1, by1):
    """KiCad page mm -> region mm (origin at the region's top left as printed on that side's sticker)."""

    def q(kx, ky):
        bx, down = kx - KICAD_X0, ky - KICAD_Y0
        u = bx - bx0 if side == "top" else bx1 - bx
        return u, down - (L.HEIGHT - by1)

    return q


def numbered_detail(ref, side, ox, oy, scale, size, sy=None):
    """The part's area on one side, each net in its own colour with a numbered marker: (items, w, h, nets).
    sy: the y scale, if not scale (1:1 cards are stretched to the printed board)."""
    sx, sy = scale, scale if sy is None else sy
    segs, vias, zones, pads = copper()
    b, (bx0, by0, bx1, by1) = part_region(ref)
    layer = "F.Cu" if side == "top" else "B.Cu"
    q = detail_map(side, bx0, by0, bx1, by1)
    W, H = bx1 - bx0, by1 - by0
    nets = detail_nets(ref, side)
    colour = {n: c for n, c, _, _ in nets}
    kx0, kx1, ky0, ky1 = KICAD_X0 + bx0, KICAD_X0 + bx1, KICAD_Y0 + L.HEIGHT - by1, KICAD_Y0 + L.HEIGHT - by0
    cid = f"detail{next(_clip_ids)}"
    inner = [rect(0, 0, W, H, fill=MASK, stroke="none", width=0)]
    for lay, pts, net in zones:
        if lay == layer:
            pts_s = " ".join(f"{a:.3f},{c:.3f}" for a, c in (q(*xy) for xy in pts))
            inner.append(f'<polygon points="{pts_s}" fill="{colour.get(net, "#868e96")}" fill-opacity="0.18"/>')
    for lay, x1, y1, x2, y2, w, net in sorted(segs, key=lambda sg: sg[0] == layer):  # other side first, dashed
        if lay != layer and side == "top":
            continue  # the top sticker shows the top copper only
        c = clip(x1, y1, x2, y2, kx0, ky0, kx1, ky1)
        if not c or net not in colour:
            continue
        (a, bb), (cc, d) = q(c[0], c[1]), q(c[2], c[3])
        dash = "" if lay == layer else ' stroke-dasharray="0.7 0.45"'
        inner.append(
            f'<line x1="{a:.3f}" y1="{bb:.3f}" x2="{cc:.3f}" y2="{d:.3f}" stroke="{colour[net]}" '
            f'stroke-width="{max(w, 0.3):.3f}" stroke-linecap="round"{dash}/>'
        )
    for x, y, sz, _, net in vias:
        if kx0 - 1 <= x <= kx1 + 1 and ky0 - 1 <= y <= ky1 + 1:
            inner.append(circle(*q(x, y), sz / 2, fill=colour.get(net, "#868e96"), stroke="#06170d", width=0.05))
    if side == "top":  # the pads, in the colour of their net: which pin each trace goes to
        for pd in pads:
            if not (layer in pd["layers"] or "*.Cu" in pd["layers"]) or not (
                kx0 - 2 <= pd["x"] <= kx1 + 2 and ky0 - 2 <= pd["y"] <= ky1 + 2
            ):
                continue
            fill = colour.get(pd["net"], "url(#silver)")
            u, v = q(pd["x"], pd["y"])
            inner.append(
                group(
                    [rect(-pd["w"] / 2, -pd["h"] / 2, pd["w"], pd["h"], fill=fill, stroke="#343a40", width=0.05)],
                    u,
                    v,
                    -pd["angle"],
                )
            )
    # the part itself: cut out on the top (the card goes over the block), x-ray outline on the bottom
    (pu0, pv0), (pu1, pv1) = q(KICAD_X0 + b.x0, KICAD_Y0 + L.HEIGHT - b.y1), q(
        KICAD_X0 + b.x1, KICAD_Y0 + L.HEIGHT - b.y0
    )
    pu0, pu1 = min(pu0, pu1), max(pu0, pu1)
    if side == "top":
        inner.append(rect(pu0, pv0, pu1 - pu0, pv1 - pv0, fill=PINK, stroke="#000", width=CUT / min(sx, sy)))
    else:
        inner.append(rect(pu0, pv0, pu1 - pu0, pv1 - pv0, stroke=SILK, width=0.18))
    inner.append(
        text((pu0 + pu1) / 2, (pv0 + pv1) / 2 + 0.6, ref, 2.0, "middle", "bold", "#831843" if side == "top" else SILK)
    )
    out = [
        f'<g transform="translate({ox:.3f} {oy:.3f}) scale({sx:.5f} {sy:.5f})">'
        f'<clipPath id="{cid}"><rect width="{W:.3f}" height="{H:.3f}"/></clipPath>'
        f'<g clip-path="url(#{cid})">' + "".join(inner) + "</g></g>"
    ]
    r = size * 0.8
    for k, (net, c, u, v) in enumerate(nets, 1):
        cx, cy = ox + u * sx, oy + v * sy
        out += [
            circle(cx, cy, r, fill=c, stroke="#000", width=size * 0.08),
            text(cx, cy + size * 0.36, str(k), size, "middle", "bold", "#000"),
        ]
    return out, W * sx, H * sy, nets


def number_key(x, y, nets, size, cols, col_w):
    """Numbered key for a detail: (items, height)."""
    rows = math.ceil(len(nets) / cols)
    row_h = size * 1.5
    out = []
    for k, (net, c, _, _) in enumerate(nets):
        cx, cy = x + (k // rows) * col_w, y + (k % rows) * row_h
        out += [
            text(cx + size * 1.4, cy + size * 0.36, str(k + 1), size, "end", "bold"),
            rect(cx + size * 1.7, cy - size * 0.45, size * 1.4, size * 0.9, fill=c, stroke="#000", width=size * 0.05),
            text(cx + size * 3.4, cy + size * 0.36, net.lstrip("/"), size),
        ]
    return out, rows * row_h


def detail_page(ref, name, side, card_cols, big_cols):
    """A part's area on one side: two numbered 1:1 overlay cards and a 4× view."""
    seen = "top" if side == "top" else "bottom, seen from below"
    page = Page(
        f"{ref} {name}: {side}-side detail · overlay cards 1:1 · view 4×",
        [
            f"The {seen} round {ref}: every net in its own colour with a number, and the key says which net.",
            "White: 3V3, grey: GND, red: 5 V. "
            + (
                "Pads are filled in their net's colour."
                if side == "top"
                else "Dashed: traces on the top side, seen through the board."
            ),
            "Cut out a 1:1 card"
            + (
                f" and its pink {ref} window, and drop it over the {ref} block"
                if side == "top"
                else f" and lay it on the bottom sticker over {ref}'s white outline"
            )
            + "; lift it off to see the sticker again.",
            "The colours here are only for this card; the numbers are for reading it."
            + (" The 1:1 cards are sized to the printed board." if BOARD_SY != 1 or BOARD_SX != 1 else ""),
        ],
    )
    y = page.top + 6
    x = MARGIN + 2
    for k in range(2):
        items, w, h, nets = numbered_detail(ref, side, x, y, BOARD_SX, 0.95, BOARD_SY)
        key, kh = number_key(x + w + 1.5, y + 0.8, nets, 0.95, card_cols, 13.0)
        cw = w + 1.5 + card_cols * 13.0
        page.add(*items, *key, rect(x - 1.0, y - 1.0, cw + 2.0, max(h, kh) + 2.0, stroke="#000", width=CUT, rx="1"))
        page.add(text(x - 1.0, y - 2.0, f"Overlay card {k + 1} (1:1)", 2.2, weight="bold"))
        x += cw + 8
    y += max(h, kh) + 12
    page.add(text(MARGIN, y - 2.5, "Enlarged 4× (reference, not to cut)", 2.6, weight="bold"))
    items, w, h, nets = numbered_detail(ref, side, MARGIN + 2, y, 4.0, 2.2)
    key, kh = number_key(MARGIN + 2 + w + 5, y + 1.5, nets, 2.4, big_cols, 40.0)
    page.add(*items, *key)
    assert y + max(h, kh) < CONTENT_BOTTOM, f"{ref} page overflows"
    assert x - 8 <= PAGE_W - MARGIN + 1, f"{ref} cards overflow"
    return page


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
    w, d, h = (b.x1 - b.x0) * BOARD_SX, (b.y1 - b.y0) * BOARD_SY, b.height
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
    w, d, h = (b.x1 - b.x0) * BOARD_SX, (b.y1 - b.y0) * BOARD_SY, b.height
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
    body = body.replace('<g id="die-cut" fill="none"', f'<g id="die-cut" fill="{PINK}"')  # outline keeps fill="none"
    w = float(head.split('width="')[1].split("mm")[0])
    h = float(head.split('height="')[1].split("mm")[0])
    page = Page(
        "Lid overlay · 1:1 · two copies",
        [
            f"{stretch_note('lid', (w, h), (round(w * CASE_SX, 2), round(h * CASE_SY, 2)))}. Cut along the outer edge and cut out the 10 pink button openings.",
            "Punch out the pink BOOT / RESET pinholes. PWR / STATUS windows (blue dashed): cut them out or leave them.",
            "Glue it into the 0.3 mm recess on top of the lid (glue stick or spray mount), or print on sticker paper.",
            f"Artwork: {OVERLAY.relative_to(ROOT).as_posix()} (regenerate with make_enclosure.py).",
        ],
    )
    pw, ph = w * CASE_SX, h * CASE_SY
    x = (PAGE_W - pw) / 2
    for k in range(2):
        y = page.top + 4 + k * (ph + 14)
        page.add(
            f'<svg x="{x:.3f}" y="{y:.3f}" width="{pw:.3f}" height="{ph:.3f}" viewBox="0 0 {w:g} {h:g}" '
            f'preserveAspectRatio="none">{body}</svg>'
        )
    return page


def board_page():
    page = Page(
        "Board sticker, top · 1:1 · two copies",
        [
            f"Board top, {stretch_note('board', (L.WIDTH, L.HEIGHT), PRINTED_BOARD)}.",
            f"Parts under {L.MODEL_MIN_HEIGHT:g} mm tall are printed here; the 3D-printed board has the rest as blocks.",
            "Cut the outline and every pink area (the four holes and the block windows), slide it over the blocks, glue it.",
            f"Traces: the routed rev A board ({COPPER_FILE} at {COPPER_REV}). Small parts: pcb_design.py; blocks: board_layout.py.",
        ],
    )
    x = (PAGE_W - BOARD_W) / 2
    for k in range(2):
        y = page.top + 4 + k * (BOARD_H + 6)
        page.add(*stretched(board_sticker(x, y), x, y))
    key, key_h = piece_key(MARGIN, page.top + 4, x - MARGIN - 2)
    page.add(*key)
    assert key_h <= 2 * BOARD_H + 6, "board key overflows"
    items, h = legend(MARGIN, page.top + 4 + 2 * (BOARD_H + 6) - 2, PAGE_W - 2 * MARGIN)
    page.add(*items)
    assert page.top + 2 + 2 * (BOARD_H + 6) + h < CONTENT_BOTTOM, "top page overflows"
    return page


def bottom_page():
    page = Page(
        "Board sticker, bottom, and edge strips · 1:1 · two copies",
        [
            f"Bottom, {stretch_note('board', (L.WIDTH, L.HEIGHT), PRINTED_BOARD)}.",
            "Seen from below (mirrored), so it lines up when glued under the board. Cut out the pink holes. "
            "The board key says what each piece is.",
            f"Edge strips: {L.THICKNESS:g} mm tall, the board's thickness. Glue each round the matching edge of the printed board.",
            "Front edge: the button rows behind it; back edge: the audio connectors; left edge: USB-C and microSD. "
            "Copper colours: key on page 1.",
        ],
    )
    x = (PAGE_W - BOARD_W) / 2
    y = page.top + 4
    key, key_h = piece_key(MARGIN, y, x - MARGIN - 2, bottom=True)
    page.add(*key)
    assert key_h <= 2 * BOARD_H + 6, "board key overflows"
    for _ in range(2):
        page.add(*stretched(board_bottom(x, y), x, y))
        y += BOARD_H + 6
    for _ in range(2):
        items, h = edge_strips(MARGIN + 2, y)
        page.add(*items)
        y += h + 1
    assert y < CONTENT_BOTTOM, f"bottom page overflows ({y:.1f} mm)"
    return page


def wrap_pages():
    notes = [
        "A wrap for every block on the 3D-printed board (board top view in the middle, back edge up).",
        "Cut the solid outline, fold the four sides down on the dashed lines and glue it round the block.",
        "Top label only: cut along the dashed lines instead. The face with the opening drawn on it faces out of the wall.",
    ]
    if (BOARD_SX, BOARD_SY) != (1, 1):
        notes.append(
            f"Top faces are sized to the printed board ({BOARD_SX * 100:.1f} % across, {BOARD_SY * 100:.1f} % "
            "front to back); side heights are as designed."
        )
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


def colour_name(hex_):
    """A plain colour word for a #rrggbb, for the text document."""
    import colorsys

    r, g, b = (int(hex_[i : i + 2], 16) / 255 for i in (1, 3, 5))
    h, light, sat = colorsys.rgb_to_hls(r, g, b)
    if sat < 0.15 or (light > 0.93 and sat < 0.6):
        return "white" if light > 0.85 else "light grey" if light > 0.6 else "grey" if light > 0.35 else "black"
    hue = h * 360
    if 15 <= hue < 45 and (light < 0.45 or (sat < 0.4 and light < 0.6)):
        return "brown"
    names = [
        (12, "red"),
        (45, "orange"),
        (65, "yellow"),
        (90, "yellow-green"),
        (150, "green"),
        (178, "teal"),
        (200, "cyan"),
        (240, "blue"),
        (290, "violet"),
        (345, "pink"),
        (360, "red"),
    ]
    name = next(n for lim, n in names if hue < lim)
    return ("pale " if light > 0.85 else "light " if light > 0.72 else "dark " if light < 0.3 else "") + name


def readable_nets(pattern):
    """A net-group pattern as plain words: VBUS, LINE_L/R, BTNn, LEDn[_G/_K] ..."""

    def top_split(p):
        out, depth, cur = [], 0, ""
        for ch in p:
            depth += ch in "(["
            depth -= ch in ")]"
            if ch == "|" and depth == 0:
                out.append(cur)
                cur = ""
            else:
                cur += ch
        return out + [cur]

    words = []
    for part in top_split(pattern):
        part = part.replace("\\+", "+").replace("\\d+", "n").replace("\\d", "n").replace("\\w+", "*")
        part = re.sub(r"\[\+-\]", "+/-", part)
        part = re.sub(r"\[([A-Z])([A-Z])\]", r"\1/\2", part)
        part = re.sub(r"\(([^()]*)\)\?", lambda m: "[" + "/".join(m.group(1).split("|")) + "]", part)
        m = re.fullmatch(r"(\w*)\(([^()]*)\)(\w*)", part)
        if m:  # SD_(CS|SCK) -> SD_CS, SD_SCK
            words += [m.group(1) + alt + m.group(3) for alt in m.group(2).split("|")]
        else:
            words.append(part)
    return ", ".join(words)


def descriptions(sheets):
    """Every page's words, the colour legend and the keys, without the artwork: Markdown text."""
    md = [
        "# Darko MP3 Board mock-up: descriptions",
        "",
        "The words from the printable mock-up sheets, without the cut-outs. Generated by "
        "`software/tools/make_mockup_prints.py` with the PDFs; do not edit by hand.",
        "",
    ]
    for name, pages in sheets:
        md += [f"## {name}", ""]
        for k, page in enumerate(pages, 1):
            md += [f"### Page {k}: {page.title}", ""]
            md += [" ".join(page.notes), ""]
    md += [
        "## Copper colours (traces, vias and pours, by net)",
        "",
        BUTTON_LOOPS,
        "",
        "| Colour | Group | Nets | Runs |",
        "|---|---|---|---|",
    ]
    for name, colour, pattern, what in NET_GROUPS:
        nets = "the LINE_L/R trunk shared with Line out" if pattern == "(?!)" else readable_nets(pattern)
        md.append(f"| {colour_name(colour)} ({colour}) | {name} | {nets} | {what} |")
    md += [
        "",
        "Net name tags (small labels on the trace, in its colour) repeat along the longer runs of the "
        "button switch (`BTNn`), button LED (`LEDn`, `LEDn gate`, `LEDn K`) and microSD (`SD …`) nets.",
        "",
    ]
    md += ["## Board key", "", "| Piece | How it looks |", "|---|---|"]
    md += [f"| {label} | {what} |" for _, _, label, what in KEY_ROWS] + [""]
    for ref, name, side in (("J2", "microSD", "bottom"), ("U1", "ESP32-S3", "top"), ("U1", "ESP32-S3", "bottom")):
        md += [
            f"## {ref} ({name}) {side}-side card",
            "",
            "Numbers and colours on this card only; numbered from the "
            "top left as printed" + (" (the bottom is seen from below)." if side == "bottom" else "."),
            "",
            "| No. | Colour | Net |",
            "|---|---|---|",
        ]
        md += [
            f"| {k} | {colour_name(c)} ({c}) | {n.lstrip('/')} |"
            for k, (n, c, _, _) in enumerate(detail_nets(ref, side), 1)
        ]
        md.append("")
    return "\n".join(md)


def main():
    import pymupdf

    if not OVERLAY.exists():
        sys.exit(f"{OVERLAY.relative_to(ROOT)} is missing: run make_enclosure.py first")
    sheets = [
        ("darko_mockup_lid_overlay.pdf", [overlay_page()]),
        (
            "darko_mockup_board_sticker.pdf",
            [
                board_page(),
                bottom_page(),
                detail_page("J2", "microSD", "bottom", 1, 1),
                detail_page("U1", "ESP32-S3", "top", 3, 2),
                detail_page("U1", "ESP32-S3", "bottom", 3, 2),
            ],
        ),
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
    (OUT / DESCRIPTIONS).write_text(descriptions(sheets), encoding="utf-8", newline="\n")
    for f in sorted(OUT.glob("*.pdf")):
        print(f"Wrote {f.relative_to(ROOT)} ({f.stat().st_size // 1024} KB)")
    print(f"Wrote {(OUT / DESCRIPTIONS).relative_to(ROOT)}")
    print("Scale checked: every page is Letter and its scale bar measures 50.00 mm.")


if __name__ == "__main__":
    main()
