"""Generate hardware/pcb/design/board_outline.dxf (DXF R12, millimetres) for Altium import,
and hardware/pcb/design/board_outline.svg (dimensioned outline with the placement).

Layers in the DXF:
  BOARD_OUTLINE   board edge: rectangle with square corner notches, every corner filleted
  MOUNTING_HOLES  hole circles (drill diameter)

The geometry and placement come from software/tools/board_layout.py. Run:
  python software/tools/make_board_outline.py
"""

import math
from pathlib import Path

import board_layout as L

OUT = Path(__file__).resolve().parents[2] / "hardware" / "pcb" / "design" / "board_outline.dxf"


def group(code, value):
    return f"{code}\n{value}\n"


def line(layer, x1, y1, x2, y2):
    return (
        group(0, "LINE")
        + group(8, layer)
        + group(10, x1)
        + group(20, y1)
        + group(30, 0.0)
        + group(11, x2)
        + group(21, y2)
        + group(31, 0.0)
    )


def arc(layer, cx, cy, r, start_deg, end_deg):
    return (
        group(0, "ARC")
        + group(8, layer)
        + group(10, cx)
        + group(20, cy)
        + group(30, 0.0)
        + group(40, r)
        + group(50, start_deg)
        + group(51, end_deg)
    )


def circle(layer, cx, cy, r):
    return group(0, "CIRCLE") + group(8, layer) + group(10, cx) + group(20, cy) + group(30, 0.0) + group(40, r)


def filleted(points, r):
    """Fillets every corner of an axis-aligned counter-clockwise polygon.

    Returns a list of segments: ("line", p, q) and ("arc", centre, start, end, ccw)."""
    n = len(points)
    corners = []
    for i, v in enumerate(points):
        a, b = points[i - 1], points[(i + 1) % n]
        d1 = ((v[0] - a[0]) / math.dist(a, v), (v[1] - a[1]) / math.dist(a, v))
        d2 = ((b[0] - v[0]) / math.dist(v, b), (b[1] - v[1]) / math.dist(v, b))
        p1 = (v[0] - d1[0] * r, v[1] - d1[1] * r)
        p2 = (v[0] + d2[0] * r, v[1] + d2[1] * r)
        centre = (v[0] + (d2[0] - d1[0]) * r, v[1] + (d2[1] - d1[1]) * r)
        ccw = d1[0] * d2[1] - d1[1] * d2[0] > 0  # left turn = convex corner
        corners.append((p1, p2, centre, ccw))
    segs = []
    for i, (p1, p2, centre, ccw) in enumerate(corners):
        segs.append(("arc", centre, p1, p2, ccw))
        segs.append(("line", p2, corners[(i + 1) % n][0]))
    return segs


def angle(c, p):
    return math.degrees(math.atan2(p[1] - c[1], p[0] - c[0])) % 360


def main():
    edge = "BOARD_OUTLINE"
    ents = []
    for seg in filleted(L.outline(), L.FILLET):
        if seg[0] == "line":
            ents.append(line(edge, *seg[1], *seg[2]))
        else:
            _, c, p1, p2, ccw = seg
            a1, a2 = angle(c, p1), angle(c, p2)
            ents.append(arc(edge, c[0], c[1], L.FILLET, a1, a2) if ccw else arc(edge, c[0], c[1], L.FILLET, a2, a1))
    for _, x, y in L.HOLES:
        ents.append(circle("MOUNTING_HOLES", x, y, L.HOLE_D / 2))

    dxf = (
        group(0, "SECTION")
        + group(2, "HEADER")
        + group(9, "$ACADVER")
        + group(1, "AC1009")
        + group(9, "$INSUNITS")
        + group(70, 4)  # 4 = millimetres
        + group(0, "ENDSEC")
        + group(0, "SECTION")
        + group(2, "ENTITIES")
        + "".join(ents)
        + group(0, "ENDSEC")
        + group(0, "EOF")
    )
    OUT.write_text(dxf, newline="\r\n")
    print(
        f"Wrote {OUT} ({L.WIDTH:g} x {L.HEIGHT:g} mm, {L.NOTCH:g} mm corner notches, "
        f"{len(L.HOLES)}x {L.HOLE_D:g} mm holes)"
    )
    write_svg()


def outline_path(P, S):
    """SVG path of the filleted outline; P maps board mm to px."""
    segs = filleted(L.outline(), L.FILLET)
    start = P(*segs[0][2])
    d = [f"M{start[0]:.1f},{start[1]:.1f}"]
    for seg in segs:
        if seg[0] == "line":
            x, y = P(*seg[2])
            d.append(f"L{x:.1f},{y:.1f}")
        else:
            x, y = P(*seg[3])
            # y is flipped on screen, so a counter-clockwise board arc is clockwise on screen (sweep 0)
            d.append(f"A{L.FILLET * S:.1f},{L.FILLET * S:.1f} 0 0 {0 if seg[4] else 1} {x:.1f},{y:.1f}")
    return " ".join(d) + " Z"


def write_svg():
    """Dimensioned picture of the outline with the placement from board_layout.py."""
    from svgkit import MUTED, Svg

    w, h = L.WIDTH, L.HEIGHT
    S, ox, oy = 10, 110, 110  # px per mm, board origin offset
    bw, bh = w * S, h * S
    s = Svg(int(ox + bw + 70), int(oy + bh + 140))
    s.defs.append(
        '<marker id="arr" viewBox="0 0 10 10" refX="10" refY="5" markerWidth="8" '
        'markerHeight="8" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" '
        'fill="#334155"/></marker>'
    )

    def P(x, y):  # board mm (origin bottom-left) -> svg px
        return ox + x * S, oy + (h - y) * S

    s.text(30, 40, "Darko MP3 Board: board outline and placement", size=20, weight="bold")
    s.text(
        30,
        62,
        f"{w:g} × {h:g} mm · 1.6 mm FR-4, 2-layer · {L.NOTCH:g} mm corner notches for the enclosure's lid screws · "
        f"R{L.FILLET:g} on every corner · dashed boxes = placement (software/tools/board_layout.py)",
        size=13,
        color=MUTED,
    )
    s.raw(f'<path d="{outline_path(P, S)}" fill="#1f6f43" stroke="#0f3d24" stroke-width="2"/>')

    def zone(x0, y0, x1, y1, label, sub=None, size=12, fill="#ffffff", opacity=0.12):
        px, py = P(x0, y1)
        s.rect(
            px, py, (x1 - x0) * S, (y1 - y0) * S, fill=fill, opacity=opacity, stroke="#ffffff", width=1.5, dash="5 4"
        )
        cx, cy = P((x0 + x1) / 2, (y0 + y1) / 2)
        s.text(cx, cy + (0 if sub else 4), label, size=size, anchor="middle", weight="bold", color="#ffffff")
        if sub:
            s.text(cx, cy + 15, sub, size=10, anchor="middle", color="#d1fae5")

    zone(L.U1.x0, L.U1.y0, L.U1.x1, L.U1.y1, "U1 ESP32-S3", "WROOM-1 module")
    a = L.ANTENNA
    zone(a.x0, a.y0, a.x1, a.y1, "antenna keep-out", size=11, fill="#ef4444", opacity=0.45)
    for c in L.CONNECTORS:
        x0, y0, x1, y1 = c.rect()
        small = c.width < 8 or c.depth < 8
        sub = c.label if c.ref not in ("J5",) else "LINE 3.5"
        zone(x0, y0, x1, y1, c.ref, sub, size=10 if small else 11)
    for p in L.OTHER_PARTS[1:] + [L.SW_BOOT, L.SW_RESET]:
        zone(p.x0, p.y0, p.x1, p.y1, p.ref, size=8 if p.x1 - p.x0 < 4 else 10)
    for p, color in [(L.LED_POWER, "#ef4444"), (L.LED_STATUS, "#22c55e")]:
        px, py = P(p.x0, p.y1)
        s.rect(px, py, (p.x1 - p.x0) * S, (p.y1 - p.y0) * S, fill=color, stroke="#ffffff", width=1)
        tx, ty = P(p.x0 - 0.8, (p.y0 + p.y1) / 2)
        s.text(tx, ty + 4, f"{p.ref} {p.note.split(',')[0]}", size=10, anchor="end", weight="bold", color="#ffffff")

    cx, cy = P(42, 48.3)
    s.text(cx, cy, "DARKO MP3", size=22, anchor="middle", weight="bold", color="#ffffff", opacity=0.85)
    cx, cy = P(42, 45.0)
    s.text(
        cx, cy, "10 LED button ports · 4 audio outputs · PWR + STATUS LEDs", size=12, anchor="middle", color="#d1fae5"
    )

    for ref, hx, hy in L.HOLES:
        cx, cy = P(hx, hy)
        s.circle(cx, cy, L.HOLE_PAD_D / 2 * S, fill="#d4a017")
        s.circle(cx, cy, L.HOLE_D / 2 * S, fill="#ffffff")
        s.text(cx, cy - L.HOLE_PAD_D / 2 * S - 4, ref, size=10, anchor="middle", weight="bold", color="#ffffff")

    # Hole callout and notch callout
    s.text(
        30,
        oy - 26,
        "Holes (M3, Ø" + f"{L.HOLE_D:g} mm): " + ", ".join(f"{r} ({x:g}, {y:g})" for r, x, y in L.HOLES),
        size=12,
        color="#334155",
    )
    nx, ny = P(L.WIDTH - L.NOTCH / 2, L.HEIGHT - L.NOTCH / 2)
    s.text(nx, ny - 4, "notch", size=10, anchor="middle", color="#334155")
    s.text(nx, ny + 9, f"{L.NOTCH:g}×{L.NOTCH:g}", size=10, anchor="middle", color="#334155")

    # Width dimension
    yd = oy + bh + 45
    s.line(ox, oy + bh + 6, ox, yd + 6, color="#94a3b8", width=1)
    s.line(ox + bw, oy + bh + 6, ox + bw, yd + 6, color="#94a3b8", width=1)
    s.line(ox, yd, ox + bw, yd, color="#334155", width=1.5, marker_start="url(#arr)", marker_end="url(#arr)")
    s.text(ox + bw / 2, yd + 22, f"{w:.1f} mm", size=14, anchor="middle", weight="bold")
    # Height dimension
    xd = ox - 45
    s.line(ox - 6, oy, xd - 6, oy, color="#94a3b8", width=1)
    s.line(ox - 6, oy + bh, xd - 6, oy + bh, color="#94a3b8", width=1)
    s.line(xd, oy, xd, oy + bh, color="#334155", width=1.5, marker_start="url(#arr)", marker_end="url(#arr)")
    s.text(xd - 12, oy + bh / 2, f"{h:.1f} mm", size=14, anchor="middle", weight="bold", rotate=-90)

    s.text(
        30,
        oy + bh + 108,
        "Origin (0, 0) is the bottom-left corner. USB-C, microSD and all the audio outputs face out through the "
        "enclosure walls (side entry);",
        size=12,
        color=MUTED,
    )
    s.text(
        30,
        oy + bh + 126,
        "the ten button headers are vertical, in two rows under the lid's connector block. Generated by "
        "software/tools/make_board_outline.py from software/tools/board_layout.py.",
        size=12,
        color=MUTED,
    )
    s.save(OUT.with_suffix(".svg"))


if __name__ == "__main__":
    main()
