"""Draws the design diagrams in docs/images/diagrams/ (architecture, use cases, state machines,
class diagrams, a sequence diagram). They're described in docs/DESIGN.md.

Run: python software/tools/make_design_diagrams.py
"""

import math
from pathlib import Path

from svgkit import INK, MUTED, Svg

OUT = Path(__file__).resolve().parents[2] / "docs" / "images" / "diagrams"
MONO = "Consolas, Cascadia Mono, monospace"

BLUE, BLUE_BG = "#2563eb", "#eff6ff"
GREEN, GREEN_BG = "#16a34a", "#f0fdf4"
AMBER, AMBER_BG = "#b45309", "#fffbeb"
PURPLE, PURPLE_BG = "#7c3aed", "#f5f3ff"
RED, RED_BG = "#dc2626", "#fef2f2"
GREY_BG = "#f9fafb"


# ---- Geometry ----------------------------------------------------------------


class Box:
    def __init__(self, x, y, w, h, shape="rect"):
        self.x, self.y, self.w, self.h, self.shape = x, y, w, h, shape

    @property
    def cx(self):
        return self.x + self.w / 2

    @property
    def cy(self):
        return self.y + self.h / 2

    def edge(self, tx, ty):
        """Point on the border in the direction of (tx, ty)."""
        dx, dy = tx - self.cx, ty - self.cy
        if dx == 0 and dy == 0:
            return self.cx, self.cy
        if self.shape == "circle":
            d = math.hypot(dx, dy)
            return self.cx + dx / d * self.w / 2, self.cy + dy / d * self.h / 2
        if self.shape == "diamond":
            t = 1 / (abs(dx) / (self.w / 2) + abs(dy) / (self.h / 2))
            return self.cx + dx * t, self.cy + dy * t
        sx = (self.w / 2) / abs(dx) if dx else float("inf")
        sy = (self.h / 2) / abs(dy) if dy else float("inf")
        t = min(sx, sy)
        return self.cx + dx * t, self.cy + dy * t

    def side(self, name, frac=0.5):
        """Point on a side: top, bottom, left, right; frac along it."""
        return {
            "top": (self.x + self.w * frac, self.y),
            "bottom": (self.x + self.w * frac, self.y + self.h),
            "left": (self.x, self.y + self.h * frac),
            "right": (self.x + self.w, self.y + self.h * frac),
        }[name]


# ---- Layout check: arrows must never pass through a block ---------------------

SHAPES = []  # blocks drawn in the current diagram
PATHS = []  # arrow polylines drawn in the current diagram
PROBLEMS = []


def shape(box, name=""):
    box.name = name
    SHAPES.append(box)
    return box


def inside(box, x, y, margin=3):
    """True if (x, y) is strictly inside the block (shrunk by margin)."""
    hw, hh = box.w / 2 - margin, box.h / 2 - margin
    if hw <= 0 or hh <= 0:
        return False
    dx, dy = abs(x - box.cx), abs(y - box.cy)
    if box.shape == "circle":
        return (dx / hw) ** 2 + (dy / hh) ** 2 < 1
    if box.shape == "diamond":
        return dx / hw + dy / hh < 1
    return dx < hw and dy < hh


def crosses(a1, a2, b1, b2):
    def orient(p, q, r):
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])

    d1, d2 = orient(b1, b2, a1), orient(b1, b2, a2)
    d3, d4 = orient(a1, a2, b1), orient(a1, a2, b2)
    return d1 * d2 < 0 and d3 * d4 < 0


def check(name):
    """Records arrows that pass through a block, and counts arrow crossings."""
    for pts in PATHS:
        hit = set()
        for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
            n = max(int(math.hypot(x2 - x1, y2 - y1) / 2), 1)
            for i in range(n + 1):
                x, y = x1 + (x2 - x1) * i / n, y1 + (y2 - y1) * i / n
                for box in SHAPES:
                    if inside(box, x, y):
                        hit.add(box.name or "{:.0f},{:.0f}".format(box.cx, box.cy))
        for h in sorted(hit):
            PROBLEMS.append("{}: arrow from ({:.0f},{:.0f}) passes through {}".format(name, *pts[0], h))
    segs = [(i, a, b) for i, pts in enumerate(PATHS) for a, b in zip(pts, pts[1:])]
    found = [
        (PATHS[i][0], PATHS[k][0])
        for j, (i, a, b) in enumerate(segs)
        for (k, c, d) in segs[j + 1 :]
        if i != k and crosses(a, b, c, d)
    ]
    where = "; ".join("({:.0f},{:.0f}) x ({:.0f},{:.0f})".format(*p, *q) for p, q in found)
    print("  {}: {} arrows, {} crossings {}".format(name, len(PATHS), len(found), where))
    SHAPES.clear()
    PATHS.clear()


def save(s, path):
    check(path.name)
    s.save(path)


def exit_point(box, start, toward):
    """Where the line from start (inside box) toward another point leaves the box."""
    lo, hi = 0.0, 1.0
    for _ in range(30):
        mid = (lo + hi) / 2
        x, y = start[0] + (toward[0] - start[0]) * mid, start[1] + (toward[1] - start[1]) * mid
        if inside(box, x, y, margin=0):
            lo = mid
        else:
            hi = mid
    return start[0] + (toward[0] - start[0]) * hi, start[1] + (toward[1] - start[1]) * hi


def text_w(text, size, mono=False):
    return len(text) * size * (0.55 if mono else 0.53)


def label(s, x, y, text, size=11, color=INK, bg="#ffffff"):
    lines = text.split("\n")
    w = max(text_w(line, size) for line in lines) + 8
    h = len(lines) * (size + 3) + 4
    s.rect(x - w / 2, y - h / 2, w, h, fill=bg, stroke="none", width=0, rx=3, opacity=0.92)
    for i, line in enumerate(lines):
        s.text(x, y - h / 2 + 2 + (i + 1) * (size + 3) - 3, line, size=size, anchor="middle", color=color)


def head(s, x1, y1, x2, y2, color=INK, kind="open"):
    """Arrow head at (x2, y2) pointing away from (x1, y1)."""
    a = math.atan2(y2 - y1, x2 - x1)
    size = 10
    left = (x2 - size * math.cos(a - 0.4), y2 - size * math.sin(a - 0.4))
    right = (x2 - size * math.cos(a + 0.4), y2 - size * math.sin(a + 0.4))
    if kind == "filled":
        s.polygon([(x2, y2), left, right], fill=color)
    elif kind == "triangle":
        left = (x2 - 14 * math.cos(a - 0.5), y2 - 14 * math.sin(a - 0.5))
        right = (x2 - 14 * math.cos(a + 0.5), y2 - 14 * math.sin(a + 0.5))
        s.polygon([(x2, y2), left, right], fill="#ffffff", stroke=color, width=1.5)
    elif kind in ("diamond", "hollow_diamond"):
        back = (x2 - 22 * math.cos(a), y2 - 22 * math.sin(a))
        mid_l = (x2 - 11 * math.cos(a) - 6 * math.sin(a), y2 - 11 * math.sin(a) + 6 * math.cos(a))
        mid_r = (x2 - 11 * math.cos(a) + 6 * math.sin(a), y2 - 11 * math.sin(a) - 6 * math.cos(a))
        fill = color if kind == "diamond" else "#ffffff"
        s.polygon([(x2, y2), mid_l, back, mid_r], fill=fill, stroke=color, width=1.5)
    else:
        s.line(x2, y2, *left, color=color, width=1.5)
        s.line(x2, y2, *right, color=color, width=1.5)


def arrow(
    s,
    a,
    b,
    text="",
    color=INK,
    via=(),
    dash=None,
    offset=0,
    at=None,
    end="filled",
    start=None,
    size=11,
    pa=None,
    pb=None,
):
    """Line from box a to box b (optionally through waypoints) with a label.
    offset shifts a straight line sideways (two arrows between the same boxes).
    pa / pb force the start / end point (e.g. box.side("top"))."""
    first = via[0] if via else (pb or (b.cx, b.cy))
    last = via[-1] if via else (pa or (a.cx, a.cy))
    if offset and not via:
        dx, dy = b.cx - a.cx, b.cy - a.cy
        d = math.hypot(dx, dy) or 1
        ox, oy = -dy / d * offset, dx / d * offset
        c1, c2 = (a.cx + ox, a.cy + oy), (b.cx + ox, b.cy + oy)
        p1, p2 = exit_point(a, c1, c2), exit_point(b, c2, c1)
    else:
        p1 = pa or a.edge(*first)
        p2 = pb or b.edge(*last)
    pts = [p1, *via, p2]
    PATHS.append(pts)
    s.polyline(pts, color=color, width=1.5, dash=dash)
    if end:
        head(s, *pts[-2], *pts[-1], color=color, kind=end)
    if start:
        head(s, *pts[1], *pts[0], color=color, kind=start)
    if text:
        if at:
            lx, ly = at
        else:
            i = (len(pts) - 1) // 2
            lx, ly = (pts[i][0] + pts[i + 1][0]) / 2, (pts[i][1] + pts[i + 1][1]) / 2
        label(s, lx, ly, text, size=size, color=color if color != INK else INK)


def self_loop(s, box, text, side="top", color=INK):
    if side == "top":
        x1, x2, y = box.cx - 24, box.cx + 24, box.y
        PATHS.append([(x1, y), (x1, y - 26), (x2, y - 26), (x2, y)])
        s.polyline(PATHS[-1], color=color, width=1.5)
        head(s, x2, y - 26, x2, y, color=color, kind="filled")
        label(s, box.cx, y - 36, text, color=color)
    else:
        x1, x2, y = box.cx - 24, box.cx + 24, box.y + box.h
        PATHS.append([(x1, y), (x1, y + 26), (x2, y + 26), (x2, y)])
        s.polyline(PATHS[-1], color=color, width=1.5)
        head(s, x2, y + 26, x2, y, color=color, kind="filled")
        label(s, box.cx, y + 38, text, color=color)


# ---- Shapes ------------------------------------------------------------------


def title(s, text, sub=""):
    s.text(24, 34, text, size=20, weight="bold")
    if sub:
        s.text(24, 56, sub, size=12, color=MUTED)


def state(s, x, y, w, h, name, lines=(), color=BLUE, bg=BLUE_BG, sub=False):
    s.rect(x, y, w, h, fill=bg, stroke=color, width=1.8, rx=14)
    total = 1 + len(lines)
    top = y + h / 2 - (total * 16) / 2 + 12
    s.text(x + w / 2, top, name, size=13, anchor="middle", weight="bold", color=INK)
    for i, line in enumerate(lines):
        s.text(x + w / 2, top + 16 * (i + 1), line, size=11, anchor="middle", color=MUTED)
    if sub:  # sub-machine marker (two linked states)
        bx, by = x + w - 30, y + h - 16
        s.rect(bx, by, 9, 7, stroke=color, width=1.2, rx=2)
        s.rect(bx + 15, by, 9, 7, stroke=color, width=1.2, rx=2)
        s.line(bx + 9, by + 3.5, bx + 15, by + 3.5, color=color, width=1.2)
    return shape(Box(x, y, w, h), name)


def start_dot(s, x, y):
    s.circle(x, y, 8, fill=INK)
    return shape(Box(x - 8, y - 8, 16, 16, "circle"), "start")


def end_dot(s, x, y, text=""):
    s.circle(x, y, 11, fill="#ffffff", stroke=INK, width=1.8)
    s.circle(x, y, 6, fill=INK)
    if text:
        s.text(x, y + 26, text, size=11, anchor="middle", color=MUTED)
    return shape(Box(x - 11, y - 11, 22, 22, "circle"), "end " + text)


def choice(s, cx, cy, text="", w=34, h=34, side="top"):
    s.polygon(
        [(cx, cy - h / 2), (cx + w / 2, cy), (cx, cy + h / 2), (cx - w / 2, cy)], fill="#ffffff", stroke=INK, width=1.6
    )
    if text and side == "left":
        s.text(cx - w / 2 - 6, cy - 10, text, size=11, anchor="end", color=MUTED)
    elif text and side == "right":
        s.text(cx + w / 2 + 6, cy - 10, text, size=11, color=MUTED)
    elif text:
        s.text(cx, cy - h / 2 - 8, text, size=11, anchor="middle", color=MUTED)
    return shape(Box(cx - w / 2, cy - h / 2, w, h, "diamond"), "choice " + text)


def note(s, x, y, w, lines, color=AMBER, bg=AMBER_BG):
    h = 14 + len(lines) * 16
    s.polygon([(x, y), (x + w - 12, y), (x + w, y + 12), (x + w, y + h), (x, y + h)], fill=bg, stroke=color, width=1.2)
    for i, line in enumerate(lines):
        s.text(x + 10, y + 20 + i * 16, line, size=11, color=INK)
    return shape(Box(x, y, w, h), "note")


def cls(s, x, y, name, attrs=(), ops=(), stereo="", color=BLUE, bg=BLUE_BG, w=None):
    """UML class box; returns its Box. Members are drawn in a monospace font."""
    size = 11
    lines = [name, stereo] + list(attrs) + list(ops)
    width = w or max(text_w(line, size, mono=True) for line in lines) + 24
    head_h = 26 + (14 if stereo else 0)
    h = head_h + 8 + 15 * len(attrs) + (8 + 15 * len(ops) if ops else 0) + 4
    s.rect(x, y, width, h, fill="#ffffff", stroke=color, width=1.6, rx=4)
    s.rect(x, y, width, head_h, fill=bg, stroke=color, width=1.6, rx=4)
    if stereo:
        s.text(x + width / 2, y + 15, stereo, size=10, anchor="middle", color=MUTED, italic=True)
    s.text(x + width / 2, y + head_h - 9, name, size=12, anchor="middle", weight="bold")
    cy = y + head_h + 4
    for a in attrs:
        cy += 15
        s.text(x + 10, cy, a, size=size, family=MONO)
    if ops:
        cy += 8
        s.line(x, cy - 4, x + width, cy - 4, color=color, width=1)
        for o in ops:
            cy += 15
            s.text(x + 10, cy, o, size=size, family=MONO)
    return shape(Box(x, y, width, h), name)


def package(s, x, y, w, h, name, color=MUTED):
    s.rect(x, y - 22, min(len(name) * 8 + 24, w), 22, fill=GREY_BG, stroke=color, width=1.2, rx=3)
    s.text(x + 10, y - 6, name, size=12, weight="bold", color=INK)
    s.rect(x, y, w, h, fill="none", stroke=color, width=1.2, rx=4)


def actor(s, x, y, name):
    s.circle(x, y, 11, fill="#ffffff", stroke=INK, width=1.8)
    s.line(x, y + 11, x, y + 42, width=1.8)
    s.line(x - 18, y + 22, x + 18, y + 22, width=1.8)
    s.line(x, y + 42, x - 14, y + 64, width=1.8)
    s.line(x, y + 42, x + 14, y + 64, width=1.8)
    for i, line in enumerate(name.split("\n")):
        s.text(
            x,
            y + 82 + i * 15,
            line,
            size=12,
            anchor="middle",
            weight="bold" if i == 0 else "normal",
            color=INK if i == 0 else MUTED,
        )
    return shape(Box(x - 20, y - 11, 40, 80), name.split("\n")[0])


def usecase(s, cx, cy, text, w=250, h=40, color=BLUE, bg=BLUE_BG):
    s.raw(f'<ellipse cx="{cx}" cy="{cy}" rx="{w / 2}" ry="{h / 2}" fill="{bg}" stroke="{color}" stroke-width="1.6"/>')
    s.text(cx, cy + 4, text, size=12, anchor="middle")
    return shape(Box(cx - w / 2, cy - h / 2, w, h, "circle"), text)


def block(s, x, y, w, h, name, lines=(), color=BLUE, bg=BLUE_BG):
    s.rect(x, y, w, h, fill=bg, stroke=color, width=1.6, rx=8)
    s.text(x + w / 2, y + 22, name, size=13, anchor="middle", weight="bold")
    for i, line in enumerate(lines):
        s.text(x + w / 2, y + 40 + i * 15, line, size=11, anchor="middle", color=MUTED)
    return shape(Box(x, y, w, h), name)


def legend(s, x, y, items):
    for i, (text, kind, color, dash) in enumerate(items):
        yy = y + i * 20
        s.line(x, yy, x + 40, yy, color=color, width=1.5, dash=dash)
        head(s, x, yy, x + 40, yy, color=color, kind=kind)
        s.text(x + 52, yy + 4, text, size=11, color=MUTED)


# ---- Architecture ------------------------------------------------------------


def architecture():
    s = Svg(1180, 700)
    title(
        s,
        "Architecture",
        "Hardware, ESP32 glue (src/) and the hardware-independent player logic (lib/DarkoMP3Board, unit-tested on the PC)",
    )

    s.rect(16, 74, 1148, 132, fill=GREY_BG, stroke="#d1d5db", width=1, rx=10)
    s.text(30, 94, "Hardware", size=13, weight="bold", color=MUTED)
    hw = [
        block(
            s,
            40,
            104,
            200,
            86,
            "Audio outputs (I2S)",
            ["2× MAX98357A speaker amps", "PCM5102A line out L/R"],
            AMBER,
            AMBER_BG,
        ),
        block(s, 262, 104, 200, 86, "microSD card", ["SPI, FAT32", "*.wav, *.m3u, tracks.ini"], AMBER, AMBER_BG),
        block(
            s,
            484,
            104,
            200,
            86,
            "LED buttons p1–p10",
            ["switch GPIO (pull-up)", "LED PWM / sigma-delta, MOSFET"],
            AMBER,
            AMBER_BG,
        ),
        block(s, 706, 104, 200, 86, "USB-C", ["power, serial console", "first flash"], AMBER, AMBER_BG),
        block(s, 928, 104, 216, 86, "ESP32-S3 flash", ["two OTA app slots", "(firmware.bin updates)"], AMBER, AMBER_BG),
    ]

    s.rect(16, 230, 1148, 150, fill=GREY_BG, stroke="#d1d5db", width=1, rx=10)
    s.text(30, 250, "ESP32 glue  (src/, Arduino-ESP32)", size=13, weight="bold", color=MUTED)
    backend = block(
        s, 40, 262, 200, 100, "Esp32SdBackend", ["WAV file → I2S driver", "gain, mono, speed"], GREEN, GREEN_BG
    )
    main = block(
        s,
        262,
        262,
        422,
        100,
        "main.cpp",
        ["setup / loop, card scan (tracks, .m3u, tracks.ini),", "button & LED I/O, serial console, error log output"],
        GREEN,
        GREEN_BG,
    )
    update = block(
        s, 928, 262, 216, 100, "sd_update", ["firmware.bin → OTA slot", "rename to .applied / .failed"], GREEN, GREEN_BG
    )
    config = block(
        s, 706, 262, 200, 100, "config.h", ["GPIO / PIN / LED_BUTTON", "names, button table, ranges"], GREEN, GREEN_BG
    )

    s.rect(16, 404, 1148, 280, fill=GREY_BG, stroke="#d1d5db", width=1, rx=10)
    s.text(
        30, 424, "DarkoMP3Board  (lib/DarkoMP3Board/src, plain C++11, no Arduino)", size=13, weight="bold", color=MUTED
    )
    player = block(
        s, 40, 436, 230, 100, "PlayerController", ["state, navigation, settings,", "end-of-track modes, PlayerInfo"]
    )
    library = block(
        s, 300, 436, 230, 100, "Library · Playlist · Track", ["playlists, play order,", "per-track overrides"]
    )
    console = block(
        s, 560, 436, 250, 100, "CommandProcessor", ["serial console commands", "→ player, playlists, LEDs, errors"]
    )
    panel = block(
        s, 840, 436, 304, 100, "ButtonPanel", ["ButtonDetector (press/hold/release),", "LedController, PatternLibrary"]
    )
    audio = block(
        s, 40, 562, 230, 100, "AudioBackend «interface»", ["audio_format (WAV headers)", "speaker_layout (mixing)"]
    )
    settings = block(s, 300, 562, 230, 100, "Adjustable · TrackSettings", ["ranged settings,", "tracks.ini parsing"])
    errors = block(
        s,
        560,
        562,
        250,
        100,
        "Error · ErrorLog",
        ["error codes and definitions,", "recent errors, handler"],
        RED,
        RED_BG,
    )
    buttons = block(
        s,
        840,
        562,
        304,
        100,
        "buttons · LedButton · ButtonDef",
        ["actions & groups, selectors,", "event → action mapping"],
    )

    for h, g in [(hw[0], backend), (hw[1], backend), (hw[1], main), (hw[2], main), (hw[3], main), (hw[4], update)]:
        arrow(s, g, h, end="filled", start="filled", color=MUTED)
    arrow(s, main, player, color=MUTED)
    arrow(s, main, console, color=MUTED)
    arrow(s, main, panel, via=[(800, 395), (990, 395)], color=MUTED, pa=main.side("bottom", 0.9))
    arrow(
        s,
        backend,
        audio,
        text="implements",
        end="triangle",
        dash="6 4",
        color=GREEN,
        via=[(28, 312), (28, 612)],
        pa=backend.side("left"),
        pb=audio.side("left"),
        at=(28, 470),
    )
    arrow(s, player, library, color=BLUE)
    arrow(
        s,
        console,
        library,
        color=BLUE,
    )
    arrow(s, player, audio, color=BLUE)
    arrow(s, player, settings, color=BLUE)
    arrow(s, console, errors, color=BLUE)
    arrow(s, panel, buttons, color=BLUE)
    arrow(s, console, panel, color=BLUE)
    save(s, OUT / "architecture.svg")


# ---- Use cases -----------------------------------------------------------------


def use_cases():
    s = Svg(1180, 760)
    title(s, "Use cases", "Who uses the board and what for")
    s.rect(250, 76, 680, 664, fill=GREY_BG, stroke=INK, width=1.5, rx=12)
    s.text(590, 100, "Darko MP3 Board", size=14, anchor="middle", weight="bold")

    listener = actor(s, 110, 150, "Listener\n(LED buttons)")
    operator = actor(s, 110, 470, "Operator\n(serial console)")
    author = actor(s, 1070, 150, "Content author\n(microSD card)")
    maint = actor(s, 1070, 470, "Maintainer\n(firmware, config)")

    left = [
        "Control playback (play, pause, stop)",
        "Navigate tracks (next, prev, random)",
        "Skip within a track",
        "Adjust volume, speed, skip amount",
        "Switch playlist and play order",
        "Set end-of-track mode (loop, next)",
        "Control LEDs and LED patterns",
        "Check status, tracks and errors",
    ]
    right = [
        "Load WAV tracks",
        "Make .m3u playlists",
        "Set per-track overrides (tracks.ini)",
        "Rescan the card",
        "Update firmware from the card",
        "Assign button functions and pins",
        "Run tests and the formatter",
    ]
    lu = [usecase(s, 430, 140 + i * 70, t, w=300) for i, t in enumerate(left)]
    ru = [usecase(s, 760, 140 + i * 70, t, w=270, color=GREEN, bg=GREEN_BG) for i, t in enumerate(right)]
    report = usecase(s, 760, 630, "Report errors (E codes)", w=270, color=RED, bg=RED_BG)

    for u in lu[:4]:
        arrow(s, listener, u, end=None, color=MUTED)
    for u in lu[4:]:
        arrow(s, operator, u, end=None, color=MUTED)
    # The operator can also do everything the listener can (generalization)
    arrow(s, operator, listener, end="triangle", pa=(110, 459), pb=(110, 262))
    for u in ru[:4]:
        arrow(s, author, u, end=None, color=MUTED)
    for u in ru[4:7]:
        arrow(s, maint, u, end=None, color=MUTED)
    # «include»: one bus between the two columns
    bus = 602
    arrow(
        s,
        lu[0],
        report,
        dash="5 4",
        color=RED,
        end="open",
        pa=lu[0].side("right"),
        via=[(bus, lu[0].cy), (bus, report.cy)],
        pb=report.side("left"),
    )
    for u in (ru[2], ru[4]):
        arrow(
            s,
            u,
            report,
            dash="5 4",
            color=RED,
            end="open",
            pa=u.side("left"),
            via=[(bus, u.cy), (bus, report.cy)],
            pb=report.side("left"),
        )
    label(s, bus, 595, "«include»", color=RED)
    save(s, OUT / "use_cases.svg")


# ---- State machines ----------------------------------------------------------


def state_player():
    s = Svg(1180, 660)
    title(
        s,
        "State machine: player",
        "PlayerController (lib/DarkoMP3Board/src/player_controller.*). ⧉ = sub-state machine, drawn separately",
    )
    init = start_dot(s, 60, 300)
    idle = state(s, 110, 260, 190, 80, "Idle", ["no track open"])
    opening = state(s, 470, 110, 230, 80, "Opening track", ["sub-machine: open track"], PURPLE, PURPLE_BG, sub=True)
    playing = state(s, 470, 360, 230, 80, "Playing", ["backend.update() each loop"], GREEN, GREEN_BG)
    paused = state(s, 880, 360, 200, 80, "Paused", ["I2S silenced"], AMBER, AMBER_BG)
    ended = state(s, 880, 110, 230, 80, "Track ended", ["sub-machine: completion"], PURPLE, PURPLE_BG, sub=True)

    arrow(s, init, idle, "boot / scan card", at=(70, 250))
    arrow(s, idle, opening, "play, restart", offset=-10, at=(330, 196))
    arrow(s, opening, idle, "nothing playable", offset=-10, color=RED, at=(440, 252))
    arrow(s, opening, playing, "opened", pa=opening.side("bottom", 0.35), pb=playing.side("top", 0.35))
    arrow(
        s,
        playing,
        opening,
        "next, prev, select,\nrandom, restart,\nplaylist",
        pa=playing.side("top", 0.7),
        pb=opening.side("bottom", 0.7),
        at=(625, 275),
    )
    arrow(s, playing, paused, "pause, toggle", offset=-10)
    arrow(s, paused, playing, "resume, toggle, play", offset=-10)
    arrow(s, playing, idle, "stop", pa=playing.side("left", 0.5), pb=idle.side("bottom", 0.7), via=[(243, 400)])
    arrow(s, paused, idle, "stop", pa=paused.side("bottom"), via=[(980, 530), (160, 530)], pb=idle.side("bottom", 0.26))
    arrow(
        s,
        paused,
        opening,
        "next, prev, select, random",
        pa=paused.side("top", 0.15),
        pb=opening.side("bottom", 0.9),
        via=[(910, 265), (677, 265)],
        at=(845, 265),
    )
    arrow(
        s,
        playing,
        ended,
        "end of track\n(or skip past the end)",
        pa=playing.side("right", 0.25),
        via=[(780, 380), (780, 175)],
        pb=ended.side("left", 0.8),
        at=(780, 300),
    )
    arrow(s, ended, opening, "replay / next track", offset=-8)
    arrow(
        s,
        ended,
        idle,
        "stop mode, count reached,\nend of playlist",
        pa=ended.side("top"),
        via=[(995, 84), (205, 84)],
        pb=idle.side("top"),
        at=(600, 84),
        color=MUTED,
    )
    self_loop(s, playing, "fwd, back (seek), volume, speed, output", side="bottom")
    note(
        s,
        110,
        550,
        270,
        [
            "Errors: a track that can't be opened is",
            "skipped (lastError, failureCount) and",
            "logged by main.cpp as E1xx / E2xx.",
            "In Idle, next / prev / select / random",
            "only move the selection.",
        ],
    )
    save(s, OUT / "state_player.svg")


def state_open_track():
    s = Svg(1180, 500)
    title(
        s,
        "Sub-state machine: open track",
        "PlayerController::openCurrent(replay, direction): entered from Idle, Playing, Paused or Track ended",
    )
    init = start_dot(s, 40, 140)
    close = state(s, 80, 100, 170, 80, "Close current", ["if not Idle"], PURPLE, PURPLE_BG)
    opn = state(s, 300, 100, 190, 80, "Open file", ["backend.open(track)"], PURPLE, PURPLE_BG)
    ok = choice(s, 560, 140, "opened?")
    length = state(s, 630, 100, 170, 80, "Learn length", ["setTrackLength"], PURPLE, PURPLE_BG)
    rep = choice(s, 860, 140, "replay?")
    apply = state(s, 920, 210, 200, 80, "Apply overrides", ["track's tracks.ini settings"], PURPLE, PURPLE_BG)
    push = state(s, 920, 330, 200, 80, "Push to backend", ["volume, speed"], PURPLE, PURPLE_BG)
    playing = end_dot(s, 1020, 450, "Playing (playNumber set)")
    record = state(s, 300, 250, 190, 80, "Record error", ["failures++, lastError"], RED, RED_BG)
    more = choice(s, 395, 395, "tries left?", side="left")
    move = state(s, 80, 250, 170, 80, "Move", ["next / previous track", "(skip direction)"], PURPLE, PURPLE_BG)
    idle = end_dot(s, 560, 395, "Idle (nothing playable)")

    arrow(s, init, close)
    arrow(s, close, opn)
    arrow(s, opn, ok)
    arrow(s, ok, length, "yes")
    arrow(s, length, rep)
    arrow(s, rep, apply, "no", pa=(877, 140), via=[(1020, 140)], pb=apply.side("top"))
    arrow(s, rep, push, "yes (loop)", pa=(860, 157), via=[(860, 370)], pb=push.side("left"), at=(860, 260))
    arrow(s, apply, push)
    arrow(s, push, playing)
    arrow(s, ok, record, "no", pa=(560, 157), via=[(560, 290)], pb=record.side("right"))
    arrow(s, record, more)
    arrow(s, more, move, "yes", pa=(378, 395), via=[(165, 395)], pb=move.side("bottom"))
    arrow(s, move, opn, pa=move.side("top", 0.7), via=[(199, 215), (395, 215)], pb=opn.side("bottom"))
    arrow(s, more, idle, "no (or direction 0)")
    save(s, OUT / "state_open_track.svg")


def state_completion():
    s = Svg(1180, 600)
    title(
        s,
        "Sub-state machine: completion (track ended)",
        "PlayerController::onTrackFinished(): what happens when a track plays to the end",
    )
    init = start_dot(s, 40, 300)
    reset = state(s, 80, 260, 200, 80, "Reset volume", ["only if volreset on"], PURPLE, PURPLE_BG)
    mode = choice(s, 360, 300, "end-of-track mode?", w=44, h=44)
    s.line(382, 300, 440, 300, width=1.5)
    s.line(440, 110, 440, 440, width=1.5)

    def branch(y, target_point, text):
        arrow(s, None, None, text, pa=(440, y), pb=target_point, at=(495, y))

    idle1 = end_dot(s, 640, 110, "Idle")
    replay = state(s, 620, 160, 200, 70, "Replay", ["playNumber + 1"], PURPLE, PURPLE_BG)
    count = choice(s, 620, 300, "playNumber < N?", side="right")
    idle2 = end_dot(s, 880, 300, "Idle")
    nxt = choice(s, 620, 440, "next track? (wrap)", side="right")
    open_next = state(s, 800, 405, 220, 70, "Open next track", ["skips unplayable forward"], PURPLE, PURPLE_BG)
    first = state(s, 660, 505, 200, 70, "Stop, select first", ["ready to play again"], PURPLE, PURPLE_BG)
    idle3 = end_dot(s, 940, 540, "Idle")
    opening = end_dot(s, 1060, 300)
    s.text(1078, 304, "Opening track", size=11, color=MUTED)

    arrow(s, init, reset)
    arrow(s, reset, mode)
    branch(110, idle1.side("left"), "Stop")
    branch(195, replay.side("left"), "LoopForever")
    branch(300, count.side("left"), "LoopCount")
    branch(440, nxt.side("left"), "Next")
    arrow(s, count, replay, "yes", pa=(620, 283), pb=(720, 230), via=[(620, 255), (720, 255)], at=(640, 270))
    arrow(s, count, idle2, "no", pa=(637, 300), pb=idle2.side("left"), at=(800, 300))
    arrow(s, nxt, open_next, "yes", pa=(637, 440), pb=open_next.side("left"), at=(765, 440))
    arrow(s, nxt, first, "no", pa=(620, 457), pb=first.side("left"), via=[(620, 540)], at=(620, 495))
    arrow(s, first, idle3)
    arrow(s, replay, opening, pa=replay.side("right"), via=[(1060, 195)], pb=(1060, 289))
    arrow(s, open_next, opening, pa=open_next.side("right"), via=[(1060, 440)], pb=(1060, 311))
    save(s, OUT / "state_completion.svg")


def state_button():
    s = Svg(1180, 520)
    title(
        s,
        "State machine: button (one per LED button)",
        "ButtonDetector::update(raw, now) (button_detector.*) and the event → action mapping (actionForEvent)",
    )
    init = start_dot(s, 50, 170)
    released = state(s, 90, 130, 180, 80, "Released", ["pressed() = false"], GREEN, GREEN_BG)
    bounce_in = state(s, 380, 130, 200, 80, "Settling (down)", ["raw down < debounceMs"], AMBER, AMBER_BG)
    pressed = state(s, 700, 130, 190, 80, "Pressed", ["emits Press"], BLUE, BLUE_BG)
    holding = state(s, 700, 330, 190, 80, "Holding", ["emits Hold once"], BLUE, BLUE_BG)
    bounce_out = state(s, 380, 330, 200, 80, "Settling (up)", ["raw up < debounceMs"], AMBER, AMBER_BG)

    arrow(s, init, released)
    arrow(s, released, bounce_in, "raw down\n(edge time saved)", offset=-10)
    arrow(s, bounce_in, released, "raw up again", offset=-10)
    arrow(s, bounce_in, pressed, "stable ≥ debounceMs\n/ Press")
    arrow(s, pressed, holding, "held ≥ holdMs\n/ Hold", offset=10)
    arrow(s, pressed, bounce_out, "raw up", pa=pressed.side("bottom", 0.2), pb=bounce_out.side("top", 0.85))
    arrow(s, holding, bounce_out, "raw up")
    arrow(
        s,
        bounce_out,
        released,
        "stable ≥ debounceMs\n/ Release(heldMs, wasHeld)",
        pa=bounce_out.side("left"),
        via=[(180, 370)],
        pb=released.side("bottom"),
        at=(180, 300),
    )
    arrow(
        s,
        bounce_out,
        pressed,
        "raw down again",
        pa=bounce_out.side("top", 0.6),
        pb=pressed.side("bottom", 0.05),
        at=(560, 270),
        color=MUTED,
    )
    note(
        s,
        930,
        120,
        230,
        ["Held times count from the first", "raw edge, so the debounce delay", "isn't added (heldMs, lastHeldMs)."],
    )
    note(
        s,
        90,
        432,
        800,
        [
            "Event → action (actionForEvent):  Hold → the hold action (or the press action if hold is None).",
            "Release before the hold time → the press action.  Release after a hold → nothing.  Press → logged only.",
        ],
        BLUE,
        BLUE_BG,
    )
    save(s, OUT / "state_button.svg")


def state_led():
    s = Svg(1180, 520)
    title(
        s,
        "State machine: LED (one per LED button)",
        "LedController source per LED (led_controller.*); brightness comes from its Adjustable",
    )
    init = start_dot(s, 60, 120)
    current = state(s, 110, 80, 210, 80, "On (current)", ["current brightness"], GREEN, GREEN_BG)
    off = state(s, 110, 310, 210, 80, "Off", ["level 0"], MUTED, GREY_BG)
    mx = state(s, 520, 80, 210, 80, "Max", ["max brightness"], AMBER, AMBER_BG)
    mn = state(s, 520, 310, 210, 80, "Min", ["min brightness"], AMBER, AMBER_BG)
    pattern = state(
        s,
        880,
        170,
        260,
        130,
        "Pattern",
        [
            "Wave: rise → high → fall → low",
            "Flicker: random level & hold",
            "synced (global clock) or",
            "restarts when set",
        ],
        PURPLE,
        PURPLE_BG,
    )

    arrow(s, init, current, "boot: LEDs on", at=(72, 96))
    arrow(s, current, off, "off, toggle onoff", offset=-12, at=(150, 235))
    arrow(s, off, current, "on, toggle onoff", offset=-12, at=(285, 235))
    arrow(s, off, mx, "toggle maxoff", offset=8, at=(405, 250))
    arrow(s, mx, off, "toggle maxoff (from max)", offset=8, at=(502, 166))
    arrow(s, mx, mn, "toggle maxmin", offset=-12, at=(700, 235))
    arrow(s, mn, mx, "toggle maxmin", offset=-12, at=(555, 235))
    arrow(s, current, mx, "toggle maxoff / maxmin")
    arrow(s, mn, off, "off")
    arrow(s, mx, pattern, "pattern <id>")
    arrow(s, pattern, off, "off", pa=pattern.side("bottom", 0.5), via=[(1010, 430), (215, 430)], pb=off.side("bottom"))
    arrow(s, pattern, current, "on", pa=pattern.side("top", 0.5), via=[(1010, 66), (215, 66)], pb=current.side("top"))
    note(
        s,
        520,
        450,
        380,
        [
            "Any state → Pattern with  led <buttons> pattern <id>.",
            "bright up / down / set changes the level in every state.",
        ],
    )
    save(s, OUT / "state_led.svg")


def state_boot():
    s = Svg(1180, 470)
    title(s, "State machine: board (boot and main loop)", "src/main.cpp setup() and loop()")
    init = start_dot(s, 40, 130)
    start = state(s, 80, 90, 190, 80, "Start", ["serial, error log,", "buttons & LED PWM"], GREEN, GREEN_BG)
    mount = state(s, 320, 90, 170, 80, "Mount SD", ["E101 if no card"], GREEN, GREEN_BG)
    fw = choice(s, 545, 130, "firmware.bin?")
    update = state(s, 610, 90, 210, 80, "Firmware update", ["sub-machine"], PURPLE, PURPLE_BG, sub=True)
    reboot = end_dot(s, 900, 130, "reboot into new firmware")
    audio = state(s, 320, 250, 170, 80, "Start audio", ["I2S driver (E205)"], GREEN, GREEN_BG)
    scan = state(s, 560, 250, 210, 80, "Scan card", ["sub-machine"], PURPLE, PURPLE_BG, sub=True)
    run = state(
        s,
        860,
        250,
        280,
        100,
        "Running",
        ["loop: player.update, log failures,", "buttons, LEDs (5 ms), console"],
        BLUE,
        BLUE_BG,
    )

    arrow(s, init, start)
    arrow(s, start, mount)
    arrow(s, mount, fw)
    arrow(s, fw, update, "yes")
    arrow(s, update, reboot, "Updated")
    arrow(
        s,
        update,
        audio,
        "Failed (E1xx / E5xx)",
        pa=update.side("bottom", 0.4),
        via=[(694, 205), (440, 205)],
        pb=audio.side("top", 0.7),
        at=(630, 205),
        color=RED,
    )
    arrow(
        s,
        fw,
        audio,
        "no / no card",
        pa=(545, 147),
        via=[(545, 205), (440, 205)],
        pb=audio.side("top", 0.7),
        at=(545, 180),
    )
    arrow(s, audio, scan)
    arrow(s, scan, run, "autoplay if set")
    arrow(
        s,
        run,
        scan,
        "rescan, or a button press\nwith an empty library",
        pa=run.side("bottom", 0.3),
        via=[(944, 410), (665, 410)],
        pb=scan.side("bottom"),
        at=(805, 410),
    )
    self_loop(s, run, "console command / button event", side="top")
    save(s, OUT / "state_boot.svg")


def state_update():
    s = Svg(1180, 500)
    title(
        s,
        "Sub-state machine: firmware update from the card",
        'sdupdate::applyFromSd(fs, "/firmware.bin", error) (src/sd_update.*)',
    )
    init = start_dot(s, 40, 120)
    exists = choice(s, 110, 120, "file exists?")
    nofile = end_dot(s, 110, 220, "NoFile")
    rename = state(s, 180, 80, 190, 80, "Rename", ["→ firmware.bin.inprogress"], PURPLE, PURPLE_BG)
    opn = state(s, 420, 80, 150, 80, "Open image", [], PURPLE, PURPLE_BG)
    begin = state(s, 620, 80, 170, 80, "Update.begin", ["size > 0"], PURPLE, PURPLE_BG)
    write = state(s, 840, 80, 150, 80, "Write stream", ["to OTA slot"], PURPLE, PURPLE_BG)
    verify = state(s, 840, 230, 200, 80, "Verify & switch", ["Update.end(true)"], PURPLE, PURPLE_BG)
    applied = state(s, 840, 370, 200, 80, "Rename", ["→ firmware.bin.applied"], GREEN, GREEN_BG)
    updated = end_dot(s, 1110, 410, "Updated")
    failed_name = state(s, 420, 300, 230, 80, "Rename", ["→ firmware.bin.failed"], RED, RED_BG)
    failed = end_dot(s, 330, 340, "Failed")
    ro = end_dot(s, 275, 230, "Failed (card read-only)")

    arrow(s, init, exists)
    arrow(s, exists, nofile, "no")
    arrow(s, exists, rename, "yes")
    arrow(s, rename, opn)
    arrow(s, opn, begin)
    arrow(s, begin, write)
    arrow(s, write, verify)
    arrow(s, verify, applied, "ok")
    arrow(s, applied, updated)
    arrow(s, rename, ro, "E102", color=RED)
    arrow(s, opn, failed_name, "E103", color=RED, pa=opn.side("bottom"), pb=failed_name.side("top", 0.13))
    arrow(
        s, begin, failed_name, "E501 empty / E502", color=RED, pa=begin.side("bottom"), pb=failed_name.side("top", 0.7)
    )
    arrow(
        s,
        write,
        failed_name,
        "E503 short write\n(abort)",
        color=RED,
        pa=write.side("bottom", 0.2),
        via=[(870, 200), (640, 250)],
        pb=failed_name.side("right", 0.2),
        at=(760, 200),
    )
    arrow(s, verify, failed_name, "E504 invalid", color=RED, pb=failed_name.side("right", 0.7))
    arrow(s, failed_name, failed)
    note(
        s,
        40,
        400,
        520,
        [
            "Renaming first proves the card is writable, so a good image is",
            "never flashed on every boot. Errors go to the error log.",
        ],
    )
    save(s, OUT / "state_update.svg")


def state_scan():
    s = Svg(1180, 420)
    title(
        s,
        "Sub-state machine: scan card",
        "scanCard() in src/main.cpp: at boot, on 'rescan', or on a button press with an empty library",
    )
    init = start_dot(s, 40, 130)
    stop = state(s, 80, 90, 160, 80, "Stop player", ["remount SD"], PURPLE, PURPLE_BG)
    mounted = choice(s, 300, 130, "card?")
    empty = state(s, 230, 230, 180, 70, "Empty library", ["E101, playlist 0"], RED, RED_BG)
    listing = state(s, 360, 90, 200, 80, "List card root", ["*.wav → tracks", "*.m3u → playlists"], PURPLE, PURPLE_BG)
    load = state(s, 600, 90, 180, 80, "Library.load", ["playlist 0 + .m3u"], PURPLE, PURPLE_BG)
    ini = state(s, 820, 90, 190, 80, "Read tracks.ini", ["overrides (E3xx)"], PURPLE, PURPLE_BG)
    lengths = state(s, 820, 230, 190, 80, "Read WAV headers", ["track lengths"], PURPLE, PURPLE_BG)
    pick = state(
        s,
        520,
        230,
        250,
        80,
        "Choose playlist",
        ["boot: playlist.m3u, else 0", "rescan: same name, else 0"],
        PURPLE,
        PURPLE_BG,
    )
    done = end_dot(s, 645, 370, "player.setPlaylist(...)")

    arrow(s, init, stop)
    arrow(s, stop, mounted)
    arrow(s, mounted, empty, "no")
    arrow(s, mounted, listing, "yes")
    arrow(s, listing, load)
    arrow(s, load, ini)
    arrow(s, ini, lengths)
    arrow(s, lengths, pick)
    arrow(s, pick, done)
    arrow(s, empty, done, pa=empty.side("bottom"), via=[(320, 370)])
    save(s, OUT / "state_scan.svg")


# ---- Class diagrams ------------------------------------------------------------


def class_overview():
    s = Svg(1180, 640)
    title(s, "Class diagram: overview", "Packages and how they depend on each other (details in the sub-diagrams)")
    package(s, 30, 100, 330, 200, "Player")
    cls(s, 50, 120, "PlayerController", w=180)
    cls(s, 50, 180, "PlayerInfo", w=130)
    cls(s, 200, 180, "Adjustable", w=140)
    cls(s, 50, 240, "player_modes (enums)", w=290)

    package(s, 420, 100, 330, 200, "Library")
    cls(s, 440, 120, "Library", w=130)
    cls(s, 600, 120, "Playlist", w=130)
    cls(s, 440, 180, "Track", w=130)
    cls(s, 600, 180, "TrackSettings", w=130)
    cls(s, 440, 240, "SettingOverride · Opt<T>", w=290)

    package(s, 810, 100, 340, 200, "Buttons & LEDs")
    cls(s, 830, 120, "ButtonPanel", w=140)
    cls(s, 990, 120, "ButtonDetector", w=140)
    cls(s, 830, 180, "ButtonDef · LedButton", w=300)
    cls(s, 830, 240, "LedController · PatternLibrary", w=300)

    package(s, 30, 380, 330, 140, "Audio")
    cls(s, 50, 400, "AudioBackend", stereo="«interface»", w=180)
    cls(s, 50, 470, "audio_format · speaker_layout", w=290)

    package(s, 420, 380, 330, 140, "Console & errors")
    cls(s, 440, 400, "CommandProcessor", w=200)
    cls(s, 440, 460, "Error · ErrorLog", w=200)

    package(s, 810, 380, 340, 220, "Board (src/, ESP32)", color=GREEN)
    cls(s, 830, 400, "Esp32SdBackend", color=GREEN, bg=GREEN_BG, w=170)
    cls(s, 830, 460, "main.cpp", color=GREEN, bg=GREEN_BG, w=170)
    cls(s, 1010, 400, "sd_update", color=GREEN, bg=GREEN_BG, w=120)
    cls(s, 1010, 460, "config.h (cfg)", color=GREEN, bg=GREEN_BG, w=120)
    cls(s, 830, 520, "Button · Led · LedButton constants", color=GREEN, bg=GREEN_BG, w=300)

    # Package-to-package dependencies; arrows run in the gaps between packages.
    arrow(s, None, None, "Playlist*", end="open", pa=(360, 200), pb=(420, 200), at=(390, 185))
    arrow(s, None, None, "AudioBackend&", end="open", pa=(250, 300), pb=(250, 380), at=(250, 335))
    arrow(
        s,
        None,
        None,
        "PlayerController&",
        end="open",
        pa=(420, 440),
        via=[(390, 440), (390, 260)],
        pb=(360, 260),
        at=(390, 350),
    )
    arrow(s, None, None, "Library*", end="open", pa=(680, 380), pb=(680, 300), at=(680, 335))
    arrow(
        s,
        None,
        None,
        "ButtonPanel*",
        end="open",
        pa=(750, 400),
        via=[(780, 400), (780, 260)],
        pb=(810, 260),
        at=(780, 335),
    )
    arrow(s, None, None, "owns", end="open", color=GREEN, pa=(810, 470), pb=(750, 470))
    arrow(
        s,
        None,
        None,
        "implements",
        end="triangle",
        dash="6 4",
        color=GREEN,
        pa=(810, 590),
        via=[(250, 590)],
        pb=(250, 520),
        at=(530, 590),
    )
    save(s, OUT / "class_overview.svg")


def class_player():
    s = Svg(1180, 700)
    title(
        s, "Class diagram: player", "player_controller.h, player_info.h, player_modes.h, adjustable.h, audio_backend.h"
    )
    ctl = cls(
        s,
        360,
        80,
        "PlayerController",
        attrs=[
            "- backend_ : AudioBackend&",
            "- playlist_ : Playlist*",
            "- volume_, speed_, skip_ : Slot",
            "- state_ : PlayState",
            "- mode_ : CompletionMode",
            "- layout_ : Layout",
            "- loopCount_, playNumber_, failures_",
            "- lastError_ : Error",
        ],
        ops=[
            "+ start() restart() pause() resume() stop()",
            "+ next() previous() select(n) selectRandom()",
            "+ skipForward() skipBackward()",
            "+ adjust(Setting, Adjust, value) : bool",
            "+ setPlaylist(Playlist&) : bool",
            "+ setCompletion(mode, count)  setLayout(l)",
            "+ update()   info() : PlayerInfo",
            "- openCurrent(replay, dir)  applyTrack()",
        ],
    )
    slot = cls(
        s,
        40,
        80,
        "Slot",
        attrs=["+ base : Adjustable", "+ active : Adjustable", "+ override : SettingOverride"],
        stereo="nested in PlayerController",
    )
    adj = cls(
        s,
        40,
        290,
        "Adjustable",
        attrs=["- value_, min_, max_", "- step_, default_ : float"],
        ops=["+ set(v) up() down() reset()", "+ setMin/Max/Step/Default(v)"],
    )
    info = cls(
        s,
        860,
        80,
        "PlayerInfo",
        attrs=[
            "+ track : Track",
            "+ playlistId, playlistName",
            "+ state, loopType, output",
            "+ volume, speed, skip",
            "+ positionMs, durationMs",
            "+ loopCount, playNumber",
            "+ trackPosition, hasTrack",
            "+ wrap, resetVolumeOnComplete",
        ],
        stereo="snapshot",
    )
    settings = cls(
        s,
        40,
        470,
        "PlayerSettings",
        attrs=["+ volumeMin/Max/Step/Default", "+ speedMin/Max/Step/Default", "+ skipMin/Max/Step/Default"],
    )
    backend = cls(
        s,
        420,
        470,
        "AudioBackend",
        stereo="«interface»",
        ops=[
            "+ open(track) close() update()",
            "+ setPaused() seekMs() positionMs()",
            "+ durationMs() setVolume() setSpeed()",
            "+ setLayout(l)   lastError() : Error",
        ],
        color=GREEN,
        bg=GREEN_BG,
    )
    esp = cls(
        s,
        800,
        470,
        "Esp32SdBackend",
        stereo="src/ (ESP32, I2S)",
        attrs=["- file_ : File", "- fmt_ : PcmFormat", "- mix_ : MixMatrix"],
        ops=["+ begin(pins, maxGain) : Error"],
        color=GREEN,
        bg=GREEN_BG,
    )
    fake = cls(s, 800, 620, "FakeBackend", stereo="test/support", color=MUTED, bg=GREY_BG)
    enums = cls(
        s,
        860,
        300,
        "player_modes",
        stereo="enums",
        attrs=[
            "PlayState { Idle, Playing, Paused }",
            "CompletionMode { Stop,",
            "  LoopForever, LoopCount, Next }",
            "Setting { Volume, Speed, Skip }",
            "Adjust { Set, Up, Down, Reset, ... }",
        ],
        color=MUTED,
        bg=GREY_BG,
    )

    arrow(s, ctl, slot, "3", end="diamond", pa=(360, 120), pb=(slot.x + slot.w, 120))
    arrow(s, slot, adj, "2", end="diamond", pa=(110, 290), pb=(110, slot.y + slot.h))
    arrow(s, ctl, backend, "uses", end="open", pa=(560, ctl.y + ctl.h), pb=(560, 470))
    arrow(s, esp, backend, "", end="triangle", dash="6 4", color=GREEN)
    arrow(s, fake, backend, "", end="triangle", dash="6 4", color=MUTED, pa=(fake.x, 640), via=[(700, 640), (700, 560)])
    arrow(s, ctl, info, "creates", end="open", dash="5 4", pa=(ctl.x + ctl.w, 120), pb=(860, 120))
    arrow(
        s,
        ctl,
        settings,
        "built from",
        end="open",
        dash="5 4",
        pa=(360, ctl.y + ctl.h - 20),
        via=[(300, ctl.y + ctl.h - 20), (300, 500)],
        pb=(settings.x + settings.w, 500),
    )
    arrow(s, ctl, enums, "", end="open", dash="5 4", pa=(ctl.x + ctl.w, 330), pb=(860, 330))
    label(s, 760, 230, "Playlist* → class diagram: library", color=MUTED)
    save(s, OUT / "class_player.svg")


def class_library():
    s = Svg(1180, 560)
    title(s, "Class diagram: library, playlists and tracks", "library.h, playlist.h, track.h, track_settings.h, opt.h")
    lib = cls(
        s,
        40,
        90,
        "Library",
        attrs=["- playlists_ : vector<unique_ptr<Playlist>>", "- settings_ : TrackSettingsMap"],
        ops=[
            "+ load(names, m3u)",
            "+ at(id) : Playlist&   size()",
            "+ find(idOrName) : int",
            "+ setTrackSettings(map)",
            "+ setTrackLength(name, ms)",
        ],
    )
    pl = cls(
        s,
        470,
        90,
        "Playlist",
        attrs=[
            "- id_ : int   name_ : string",
            "- tracks_ : vector<Track>",
            "- order_ : Order",
            "- order_idx_ : vector<int>",
            "- current_ : int",
            "- preset_, settings_",
        ],
        ops=[
            "+ setTracks(names)  setTrackList(tracks)",
            "+ setPresetOrder(names)  setOrder(o)",
            "+ shuffle(random)",
            "+ track(pos) at(pos) current()",
            "+ select(pos) next(wrap) previous(wrap)",
            "+ currentTrack() : const Track*",
        ],
    )
    track = cls(
        s,
        900,
        90,
        "Track",
        attrs=[
            "+ name : string",
            "+ settings : TrackSettings",
            "+ lengthMs : uint32_t",
            "+ index : int (alphabetical)",
        ],
    )
    ts = cls(
        s,
        900,
        290,
        "TrackSettings",
        attrs=["+ volume : SettingOverride", "+ speed : SettingOverride", "+ skip : SettingOverride"],
        ops=["+ any() : bool"],
    )
    so = cls(s, 900, 440, "SettingOverride", attrs=["+ min, max, step : Opt<float>", "+ defaultValue : Opt<float>"])
    opt = cls(s, 560, 440, "Opt<T>", attrs=["+ value : T", "+ has : bool"], stereo="template")
    order = cls(
        s,
        470,
        360,
        "Playlist::Order",
        attrs=["Alphabetical, Preset, Shuffled"],
        color=MUTED,
        bg=GREY_BG,
        stereo="enum (playback method)",
    )
    parse = cls(
        s,
        40,
        360,
        "track_settings functions",
        ops=["+ parseTrackSettings(text, map, errors)", "+ describeOverrides(s)"],
        color=MUTED,
        bg=GREY_BG,
        stereo="free functions",
    )

    arrow(s, lib, pl, "1..*  (0 = all tracks)", end="diamond", pa=(lib.x + lib.w, 130), pb=(470, 130), start=None)
    arrow(s, pl, track, "*", end="diamond", pa=(pl.x + pl.w, 130), pb=(900, 130))
    arrow(s, track, ts, "1", end="diamond", pa=(1000, track.y + track.h), pb=(1000, 290))
    arrow(s, ts, so, "3", end="diamond", pa=(1000, ts.y + ts.h), pb=(1000, 440))
    arrow(s, so, opt, "4", end="open", dash="5 4")
    arrow(s, pl, order, "", end="open", dash="5 4", pa=(600, pl.y + pl.h), pb=(600, 360))
    arrow(
        s,
        parse,
        ts,
        "fills TrackSettingsMap",
        end="open",
        dash="5 4",
        pa=(parse.x + 110, parse.y + parse.h),
        via=[(parse.x + 110, 540), (1160, 540), (1160, 330)],
        pb=(ts.x + ts.w, 330),
        at=(380, 540),
    )
    save(s, OUT / "class_library.svg")


def class_buttons():
    s = Svg(1180, 720)
    title(
        s,
        "Class diagram: buttons and LEDs",
        "button_panel.h, buttons.h, button_detector.h, led_controller.h, led_pattern*.h, led_shape.h",
    )
    panel = cls(
        s,
        430,
        80,
        "ButtonPanel",
        attrs=[
            "+ buttons : vector<ButtonDef>",
            "+ switches : vector<ButtonDetector>",
            "+ patterns : PatternLibrary",
            "+ leds : LedController",
        ],
        ops=["+ feed(i, raw) : ButtonEvent"],
    )
    bdef = cls(
        s,
        40,
        80,
        "ButtonDef",
        attrs=["+ port, switchGpio, ledGpio", "+ label : string", "+ press, hold : Action"],
        ops=["+ ButtonDef(LedButton, label, press, hold)"],
    )
    ledbtn = cls(s, 40, 270, "LedButton", attrs=["+ button : Button", "+ led : Led"], ops=["+ port() : int"])
    btn = cls(s, 40, 420, "Button", attrs=["+ port, gpio"])
    led = cls(s, 200, 420, "Led", attrs=["+ port, gpio (-1 = none)"])
    action = cls(
        s,
        40,
        540,
        "buttons functions",
        stereo="free functions",
        ops=[
            "+ actionForEvent(def, event) : Action",
            "+ performAction(a, player) : bool",
            "+ selectButtons(defs, selector, err)",
            "+ actionName(a)  actionGroups(a)",
        ],
        color=MUTED,
        bg=GREY_BG,
    )
    det = cls(
        s,
        860,
        80,
        "ButtonDetector",
        attrs=["- debounceMs_, holdMs_", "- raw_, pressed_, holdFired_", "- rawChangedAt_, pressedAt_"],
        ops=["+ update(raw, now) : ButtonEvent", "+ pressed() holding()", "+ heldMs(now) lastHeldMs()"],
    )
    ev = cls(s, 860, 300, "ButtonEvent", attrs=["+ type : ButtonEventType", "+ heldMs : uint32_t", "+ wasHeld : bool"])
    ledc = cls(
        s,
        430,
        300,
        "LedController",
        attrs=["- leds_ : vector<Led>  (nested)", "- patterns_ : const PatternLibrary&"],
        ops=[
            "+ on(sel) off(sel) toggle(sel, mode)",
            "+ adjustBrightness(sel, op, v)",
            "+ setPattern(sel, id, now)",
            "+ setSync(sel, on)  level(i, now)",
        ],
    )
    lib = cls(
        s,
        430,
        520,
        "PatternLibrary",
        attrs=["- patterns_ : vector<LedPattern>"],
        ops=["+ at(id) find(nameOrId)", "+ update(nameOrId, u, err)"],
    )
    pat = cls(s, 820, 520, "LedPattern", attrs=["+ id : int (1-based)", "+ name : string", "+ params : PatternParams"])
    params = cls(s, 820, 640, "PatternParams", attrs=["+ kind, rise/high/fall/lowMs, shapes"], w=330)

    arrow(s, panel, bdef, "*", end="diamond", pa=(430, 120), pb=(bdef.x + bdef.w, 120))
    arrow(s, panel, det, "*", end="diamond", pa=(panel.x + panel.w, 120), pb=(860, 120))
    arrow(s, panel, ledc, "1", end="diamond", pa=(560, panel.y + panel.h), pb=(560, 300))
    arrow(
        s,
        panel,
        lib,
        "1",
        end="diamond",
        pa=(panel.x + panel.w, 180),
        via=[(780, 180), (780, 540)],
        pb=(lib.x + lib.w, 540),
    )
    arrow(s, ledc, lib, "uses", end="open", pa=(560, ledc.y + ledc.h), pb=(560, 520))
    arrow(s, lib, pat, "*", end="diamond", pa=(lib.x + lib.w, 590), pb=(820, 590))
    arrow(s, pat, params, "", end="diamond", pa=(950, pat.y + pat.h), pb=(950, 640))
    arrow(s, det, ev, "creates", end="open", dash="5 4", pa=(980, det.y + det.h), pb=(980, 300))
    arrow(s, bdef, ledbtn, "built from", end="open", dash="5 4", pa=(120, bdef.y + bdef.h), pb=(120, 270))
    arrow(s, ledbtn, btn, "", end="diamond", pa=(80, ledbtn.y + ledbtn.h), pb=(80, 420))
    arrow(s, ledbtn, led, "", end="diamond", pa=(200, ledbtn.y + ledbtn.h), via=[(260, 400)], pb=(260, 420))
    label(
        s,
        300,
        520,
        "config.h: BUTTON_n, LED_n, LED_BUTTON_n,\nVOLUME_UP_LED_BUTTON, ... are\nconstexpr instances",
        color=GREEN,
    )
    save(s, OUT / "class_buttons_leds.svg")


def class_errors_console():
    s = Svg(1180, 560)
    title(s, "Class diagram: errors and console", "error.h, error_log.h, commands.h")
    err = cls(
        s,
        40,
        90,
        "Error",
        attrs=["- code_ : ErrorCode", "- detail_ : string"],
        ops=[
            "+ ok()  operator bool()",
            "+ code() detail() area() severity()",
            "+ text() message() describe()",
            "+ withDetail(context) : Error",
        ],
        color=RED,
        bg=RED_BG,
    )
    info = cls(
        s,
        40,
        330,
        "ErrorInfo",
        attrs=["+ name, text : const char*", "+ code : ErrorCode", "+ area : ErrorArea", "+ severity : ErrorSeverity"],
        color=RED,
        bg=RED_BG,
    )
    enums = cls(
        s,
        420,
        330,
        "error enums",
        stereo="enums",
        attrs=[
            "ErrorCode { None, SdMountFailed = 101, ...",
            "  NotWav = 201, ..., UpdateInvalidImage = 504 }",
            "ErrorArea { SdCard=1, Audio, Settings, Leds, Update }",
            "ErrorSeverity { Warning, Error }",
        ],
        color=MUTED,
        bg=GREY_BG,
    )
    log = cls(
        s,
        420,
        90,
        "ErrorLog",
        attrs=["- recent_ : deque<LoggedError>", "- capacity_ (16), total_", "- handler_ : Handler"],
        ops=["+ record(error, nowMs)  clear()", "+ recent() total() last()", "+ setHandler(fn)"],
        color=RED,
        bg=RED_BG,
    )
    logged = cls(s, 420, 250, "LoggedError", attrs=["+ error : Error   atMs : uint32_t"], color=RED, bg=RED_BG)
    con = cls(
        s,
        820,
        90,
        "CommandProcessor",
        attrs=[
            "- player_ : PlayerController&",
            "- panel_ : ButtonPanel*",
            "- library_ : Library*",
            "- errors_ : ErrorLog*",
        ],
        ops=["+ execute(line) : string", "+ setErrorLog(log)"],
    )
    table = cls(
        s,
        820,
        330,
        "error.cpp",
        stereo="definitions",
        ops=["+ errorTable() : vector<ErrorInfo>", "+ errorInfo(code)", "+ errorAreaName(area)"],
        color=MUTED,
        bg=GREY_BG,
    )

    arrow(s, log, logged, "*", end="diamond", pa=(520, log.y + log.h), pb=(520, 250))
    arrow(s, logged, err, "", end="diamond", pa=(420, 266), via=[(380, 266), (380, 130)], pb=(err.x + err.w, 130))
    arrow(s, err, info, "looks up", end="open", dash="5 4", pa=(150, err.y + err.h), pb=(150, 330))
    arrow(s, info, enums, "", end="open", dash="5 4", pa=(info.x + info.w, 380), pb=(420, 380))
    arrow(s, con, log, "shows (errors)", end="open", pa=(820, 150), pb=(log.x + log.w, 150))
    arrow(
        s,
        table,
        info,
        "",
        end="diamond",
        pa=(820, 380),
        via=[(800, 380), (800, 470), (150, 470)],
        pb=(150, info.y + info.h),
    )
    note(
        s,
        820,
        450,
        330,
        [
            "Producers: parseWavHeader, AudioBackend,",
            "PlayerController, parseTrackSettings,",
            "sd_update, main.cpp (SD, I2S, LEDs).",
        ],
    )
    save(s, OUT / "class_errors_console.svg")


# ---- Sequence ----------------------------------------------------------------


def sequence_button():
    s = Svg(1180, 640)
    title(
        s,
        "Sequence: a button press skips to the next track",
        "Button p3 (Next) is pressed and released; the next track can't be opened, so the one after it plays",
    )
    names = [
        "Button p3",
        "loop()",
        "ButtonDetector",
        "buttons",
        "PlayerController",
        "Playlist",
        "AudioBackend",
        "ErrorLog",
    ]
    xs = [70 + i * 148 for i in range(len(names))]
    for x, n in zip(xs, names):
        s.rect(x - 64, 76, 128, 32, fill=BLUE_BG, stroke=BLUE, width=1.5, rx=4)
        s.text(x, 97, n, size=12, anchor="middle", weight="bold")
        s.line(x, 108, x, 620, color=MUTED, width=1, dash="4 4")

    def msg(y, a, b, text, ret=False, color=INK):
        x1, x2 = xs[a], xs[b]
        s.line(x1, y, x2, y, color=color, width=1.4, dash="5 4" if ret else None)
        head(s, x1, y, x2, y, color=color, kind="open" if ret else "filled")
        s.text((x1 + x2) / 2, y - 6, text, size=11, anchor="middle", color=color)

    def self_msg(y, a, text):
        x = xs[a]
        s.polyline([(x, y), (x + 34, y), (x + 34, y + 16), (x, y + 16)], width=1.4)
        head(s, x + 34, y + 16, x, y + 16, kind="filled")
        s.text(x + 40, y + 12, text, size=11)

    msg(140, 0, 1, "switch closes (raw low)")
    msg(166, 1, 2, "feed → update(raw, now)")
    msg(192, 2, 1, "Press (after debounce): logged", ret=True)
    msg(226, 0, 1, "switch opens")
    msg(252, 1, 2, "update(raw, now)")
    msg(278, 2, 1, "Release(heldMs, wasHeld = false)", ret=True)
    msg(312, 1, 3, "actionForEvent(def, event) → Next")
    msg(338, 1, 4, "performAction(Next) → next()")
    msg(364, 4, 5, "next(wrap = true)")
    msg(390, 4, 6, 'close(); open("c.wav")')
    msg(416, 6, 4, "false, lastError() = E203", ret=True, color=RED)
    self_msg(428, 4, "failures++, lastError_")
    msg(470, 4, 5, "next(true)  (skip forward)")
    msg(496, 4, 6, 'open("d.wav") → true; setVolume, setSpeed')
    msg(530, 1, 4, "logPlayerFailures(): failureCount changed")
    msg(556, 1, 7, "record(lastError, millis())", color=RED)
    msg(582, 7, 1, 'handler: "[error] E203 unsupported WAV format: c.wav (audio)"', ret=True, color=RED)
    save(s, OUT / "sequence_button_next.svg")


if __name__ == "__main__":
    architecture()
    use_cases()
    state_player()
    state_open_track()
    state_completion()
    state_button()
    state_led()
    state_boot()
    state_update()
    state_scan()
    class_overview()
    class_player()
    class_library()
    class_buttons()
    class_errors_console()
    sequence_button()
    for p in PROBLEMS:
        print("LAYOUT: " + p)
    if PROBLEMS:
        raise SystemExit("{} arrows pass through blocks".format(len(PROBLEMS)))
