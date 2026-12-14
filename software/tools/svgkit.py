"""Tiny dependency-free SVG writer used by the diagram scripts."""

from html import escape
from pathlib import Path

FONT = "Segoe UI, Helvetica, Arial, sans-serif"
INK = "#1f2937"
MUTED = "#6b7280"


def _attrs(**kw):
    return " ".join(f'{k.replace("_", "-")}="{v}"' for k, v in kw.items() if v is not None)


class Svg:
    def __init__(self, width, height, bg="#ffffff"):
        self.w, self.h = width, height
        self.defs = []
        self.items = []
        if bg:
            self.rect(0, 0, width, height, fill=bg, stroke="none", width=0)

    def line(self, x1, y1, x2, y2, color=INK, width=2, dash=None, **extra):
        self.items.append(
            f"<line {_attrs(x1=x1, y1=y1, x2=x2, y2=y2, stroke=color, stroke_width=width, stroke_dasharray=dash, stroke_linecap='round', **extra)}/>"
        )

    def polyline(self, pts, color=INK, width=2, dash=None):
        p = " ".join(f"{x},{y}" for x, y in pts)
        self.items.append(
            f"<polyline {_attrs(points=p, fill='none', stroke=color, stroke_width=width, stroke_dasharray=dash, stroke_linejoin='round', stroke_linecap='round')}/>"
        )

    def polygon(self, pts, fill, stroke="none", width=1, opacity=None):
        p = " ".join(f"{x},{y}" for x, y in pts)
        self.items.append(
            f"<polygon {_attrs(points=p, fill=fill, stroke=stroke, stroke_width=width, opacity=opacity)}/>"
        )

    def rect(self, x, y, w, h, fill="none", stroke=INK, width=2, rx=0, dash=None, opacity=None):
        self.items.append(
            f"<rect {_attrs(x=x, y=y, width=w, height=h, rx=rx, fill=fill, fill_opacity=opacity, stroke=stroke, stroke_width=width, stroke_dasharray=dash)}/>"
        )

    def circle(self, cx, cy, r, fill=INK, stroke="none", width=1):
        self.items.append(f"<circle {_attrs(cx=cx, cy=cy, r=r, fill=fill, stroke=stroke, stroke_width=width)}/>")

    def text(
        self,
        x,
        y,
        s,
        size=13,
        anchor="start",
        weight="normal",
        color=INK,
        rotate=None,
        italic=False,
        opacity=None,
        family=FONT,
    ):
        tr = f"rotate({rotate} {x} {y})" if rotate else None
        self.items.append(
            f"<text {_attrs(x=x, y=y, font_family=family, font_size=size, text_anchor=anchor, font_weight=weight, fill=color, transform=tr, font_style='italic' if italic else None, opacity=opacity)}>{escape(s)}</text>"
        )

    def raw(self, element):
        """Appends an SVG element written by hand (paths, ellipses)."""
        self.items.append(element)

    def save(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        defs = f"<defs>{''.join(self.defs)}</defs>\n" if self.defs else ""
        path.write_text(
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.w}" height="{self.h}" '
            f'viewBox="0 0 {self.w} {self.h}">\n{defs}' + "\n".join(self.items) + "\n</svg>\n",
            encoding="utf-8",
        )
        print(f"Wrote {path}")
