"""Generate hardware/board_outline.dxf (DXF R12, millimetres) for Altium import.

Layers in the DXF:
  BOARD_OUTLINE   rounded-rectangle board edge
  MOUNTING_HOLES  hole circles (drill diameter)

Edit the parameters below, then run:  python tools/make_board_outline.py
"""
from pathlib import Path

WIDTH_MM = 60.0          # X
HEIGHT_MM = 40.0         # Y
CORNER_RADIUS_MM = 2.0
HOLE_DIAMETER_MM = 3.2   # M3 clearance
HOLE_INSET_MM = 3.5      # hole centre distance from each edge

OUT = Path(__file__).resolve().parent.parent / "hardware" / "board_outline.dxf"


def group(code, value):
    return f"{code}\n{value}\n"


def line(layer, x1, y1, x2, y2):
    return (group(0, "LINE") + group(8, layer) + group(10, x1) + group(20, y1)
            + group(30, 0.0) + group(11, x2) + group(21, y2) + group(31, 0.0))


def arc(layer, cx, cy, r, start_deg, end_deg):
    return (group(0, "ARC") + group(8, layer) + group(10, cx) + group(20, cy)
            + group(30, 0.0) + group(40, r) + group(50, start_deg) + group(51, end_deg))


def circle(layer, cx, cy, r):
    return (group(0, "CIRCLE") + group(8, layer) + group(10, cx) + group(20, cy)
            + group(30, 0.0) + group(40, r))


def main():
    w, h, r = WIDTH_MM, HEIGHT_MM, CORNER_RADIUS_MM
    edge = "BOARD_OUTLINE"
    ents = [
        line(edge, r, 0, w - r, 0),
        arc(edge, w - r, r, r, 270, 360),
        line(edge, w, r, w, h - r),
        arc(edge, w - r, h - r, r, 0, 90),
        line(edge, w - r, h, r, h),
        arc(edge, r, h - r, r, 90, 180),
        line(edge, 0, h - r, 0, r),
        arc(edge, r, r, r, 180, 270),
    ]
    i = HOLE_INSET_MM
    for x, y in [(i, i), (w - i, i), (w - i, h - i), (i, h - i)]:
        ents.append(circle("MOUNTING_HOLES", x, y, HOLE_DIAMETER_MM / 2))

    dxf = (group(0, "SECTION") + group(2, "HEADER")
           + group(9, "$ACADVER") + group(1, "AC1009")
           + group(9, "$INSUNITS") + group(70, 4)  # 4 = millimetres
           + group(0, "ENDSEC")
           + group(0, "SECTION") + group(2, "ENTITIES") + "".join(ents)
           + group(0, "ENDSEC") + group(0, "EOF"))
    OUT.write_text(dxf, newline="\r\n")
    print(f"Wrote {OUT} ({w} x {h} mm, R{r} corners, 4x {HOLE_DIAMETER_MM} mm holes)")
    write_svg()


def write_svg():
    """Dimensioned picture of the outline with the proposed placement."""
    from svgkit import MUTED, Svg

    w, h, r, i = WIDTH_MM, HEIGHT_MM, CORNER_RADIUS_MM, HOLE_INSET_MM
    S, ox, oy = 10, 110, 110  # px per mm, board origin offset
    bw, bh = w * S, h * S
    s = Svg(int(ox + bw + 70), int(oy + bh + 125))
    s.defs.append('<marker id="arr" viewBox="0 0 10 10" refX="10" refY="5" markerWidth="8" '
                  'markerHeight="8" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" '
                  'fill="#334155"/></marker>')

    def P(x, y):  # board mm (origin bottom-left) -> svg px
        return ox + x * S, oy + (h - y) * S

    s.text(30, 40, "Darko MP3 Board: board outline (proposed)", size=20, weight="bold")
    s.text(30, 62, f"{w:g} × {h:g} mm · 1.6 mm FR-4, 2-layer · R{r:g} corners · "
           "dashed boxes = proposed placement", size=13, color=MUTED)

    s.rect(ox, oy, bw, bh, fill="#1f6f43", stroke="#0f3d24", width=2, rx=r * S)

    def zone(x0, y0, x1, y1, label, sub=None, size=12):
        px, py = P(x0, y1)
        s.rect(px, py, (x1 - x0) * S, (y1 - y0) * S, fill="#ffffff", opacity=0.12,
               stroke="#ffffff", width=1.5, dash="5 4")
        cx, cy = P((x0 + x1) / 2, (y0 + y1) / 2)
        s.text(cx, cy + (0 if sub else 4), label, size=size, anchor="middle", weight="bold", color="#ffffff")
        if sub:
            s.text(cx, cy + 15, sub, size=10, anchor="middle", color="#d1fae5")

    # U1 with antenna keep-out at the top edge
    ux0, ux1 = w / 2 - 9, w / 2 + 9
    zone(ux0, h - 25.5, ux1, h - 6, "U1 ESP32-S3", "WROOM-1 module")
    px, py = P(ux0, h)
    s.rect(px, py, 18 * S, 6 * S, fill="#ef4444", opacity=0.45, stroke="#ffffff", width=1.5, dash="5 4")
    s.text(px + 9 * S, py + 34, "antenna keep-out", size=11, anchor="middle", weight="bold", color="#ffffff")
    zone(0, h / 2 - 4.5, 7.5, h / 2 + 4.5, "J1", "USB-C")
    zone(w - 14, h / 2 - 7.5, w, h / 2 + 7.5, "J2", "microSD")
    zone(w * 0.75 - 3, 0, w * 0.75 + 3, 6, "J3", size=11)
    zone(w * 0.75 - 1.5, 9, w * 0.75 + 1.5, 12, "U2", size=9)
    zone(w * 0.25 - 2.6, 1, w * 0.25 + 2.6, 6.2, "SW1", size=10)
    zone(10, h - 9.2, 15.2, h - 4, "SW2", size=10)
    zone(10, h - 17.2, 15.2, h - 12, "SW3", size=10)
    cx, cy = P(w / 2, 6)
    s.text(cx, cy, "DARKO MP3", size=16, anchor="middle", weight="bold", color="#ffffff", opacity=0.85)

    for hx, hy in [(i, i), (w - i, i), (w - i, h - i), (i, h - i)]:
        cx, cy = P(hx, hy)
        s.circle(cx, cy, 3.0 * S, fill="#d4a017")
        s.circle(cx, cy, HOLE_DIAMETER_MM / 2 * S, fill="#ffffff")

    # Hole callout
    hx, hy = P(w - i, h - i)
    s.line(hx, hy - 3.0 * S, hx, oy - 22, color="#334155", width=1.2)
    s.text(hx - 6, oy - 26, f"4× Ø{HOLE_DIAMETER_MM:g} mm (M3), {i:g} mm from edges",
           size=12, anchor="end", color="#334155")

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

    s.text(30, oy + bh + 108, "Origin (0, 0) is the bottom-left corner. Generated by "
           "tools/make_board_outline.py; edit the parameters there and re-run.", size=12, color=MUTED)
    s.save(OUT.parent.parent / "docs" / "images" / "board_outline.svg")


if __name__ == "__main__":
    main()
