"""Export every Markdown file in the repo to a standalone .html next to it, and
build docs/diagrams.html: every diagram on one page, for proofing by scrolling.

The .md files stay the source of truth; the .html copies are git-ignored and
just for convenient reading in a browser. Links to other .md files are
rewritten to point at their .html copies. Works offline (no web fonts/CDNs).

Requires: pip install markdown
Run:      python software/tools/export_html.py
"""

import html
import os
import re
from pathlib import Path

import markdown

ROOT = Path(__file__).resolve().parents[2]
SKIP_DIRS = {".git", ".pio", ".vscode", "node_modules", "bin", "__pycache__"}

CSS = """
:root { color-scheme: light; }
body { margin: 0; background: #f6f7f9; color: #1f2937;
       font: 15px/1.6 "Segoe UI", Helvetica, Arial, sans-serif; }
main { max-width: 960px; margin: 32px auto; padding: 32px 44px; background: #fff;
       border: 1px solid #e5e7eb; border-radius: 10px; }
h1, h2, h3 { line-height: 1.25; margin: 1.6em 0 0.6em; }
h1 { font-size: 2em; margin-top: 0; padding-bottom: .3em; border-bottom: 1px solid #e5e7eb; }
h2 { font-size: 1.45em; padding-bottom: .25em; border-bottom: 1px solid #eef0f3; }
h3 { font-size: 1.15em; }
a { color: #1d4ed8; text-decoration: none; } a:hover { text-decoration: underline; }
code { font-family: Consolas, "Cascadia Mono", monospace; font-size: .9em;
       background: #f3f4f6; padding: .15em .35em; border-radius: 4px; }
pre { background: #f3f4f6; padding: 12px 16px; border-radius: 6px; overflow-x: auto; }
pre code { background: none; padding: 0; }
table { border-collapse: collapse; margin: 1em 0; display: block; overflow-x: auto; }
th, td { border: 1px solid #d1d5db; padding: 6px 12px; text-align: left; vertical-align: top; }
th { background: #f3f4f6; }
tr:nth-child(even) td { background: #fafafa; }
img { max-width: 100%; height: auto; border: 1px solid #e5e7eb; border-radius: 6px; }
blockquote { margin: 1em 0; padding: 0 1em; color: #4b5563; border-left: 4px solid #d1d5db; }
footer { max-width: 960px; margin: 0 auto 32px; color: #9ca3af; font-size: 12px; text-align: center; }
"""

MD_LINK = re.compile(r'href="(?![a-z]+://|#|mailto:)([^"#]+)\.md(#[^"]*)?"', re.I)


def md_files():
    for p in sorted(ROOT.rglob("*.md")):
        if not SKIP_DIRS.intersection(p.relative_to(ROOT).parts):
            yield p


def export(md_path: Path) -> Path:
    text = md_path.read_text(encoding="utf-8")
    body = markdown.markdown(text, extensions=["tables", "fenced_code", "sane_lists", "toc"])
    body = MD_LINK.sub(lambda m: f'href="{m.group(1)}.html{m.group(2) or ""}"', body)

    title_match = re.search(r"^#\s+(.+)$", text, re.M)
    title = title_match.group(1).strip() if title_match else md_path.stem
    rel = md_path.relative_to(ROOT).as_posix()

    out = md_path.with_suffix(".html")
    out.write_text(
        '<!DOCTYPE html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        f"<title>{html.escape(title)}</title>\n<style>{CSS}</style>\n</head>\n<body>\n"
        f"<main>\n{body}\n</main>\n"
        f"<footer>Generated from {html.escape(rel)} by software/tools/export_html.py. "
        "Edit the .md file, not this one.</footer>\n</body>\n</html>\n",
        encoding="utf-8",
    )
    return out


# Every folder of generated drawings, and the script that draws each one (first matching key wins)
IMAGE_DIRS = [
    ROOT / "docs" / "images",
    ROOT / "hardware" / "pcb" / "design",
    ROOT / "hardware" / "enclosure" / "engineering" / "drawings",
]
GENERATORS = [
    ("interconnect", "software/tools/make_engineering.py"),
    ("diagrams/", "software/tools/make_design_diagrams.py"),
    ("board_outline", "software/tools/make_board_outline.py"),
    ("renders/", "software/tools/make_enclosure.py"),
    ("drawings/", "software/tools/make_enclosure.py"),
    ("", "software/tools/make_wiring_diagrams.py"),
]
PROOF_CSS = """
body { margin: 0; background: #e5e7eb; color: #1f2937; font: 14px/1.5 "Segoe UI", Helvetica, Arial, sans-serif; }
header { position: sticky; top: 0; z-index: 1; background: #1f2937; color: #f9fafb; padding: 10px 24px; }
header h1 { font-size: 18px; margin: 0 0 6px; }
header nav { display: flex; flex-wrap: wrap; gap: 4px 12px; font-size: 12px; }
header a { color: #93c5fd; text-decoration: none; } header a:hover { text-decoration: underline; }
section { margin: 24px; padding: 16px 20px; background: #fff; border-radius: 8px; border: 1px solid #d1d5db;
          scroll-margin-top: 110px; overflow-x: auto; }
section h2 { font-size: 16px; margin: 0 0 4px; }
.meta { color: #6b7280; font-size: 12px; margin-bottom: 12px; }
.meta a { color: #1d4ed8; text-decoration: none; }
section img { display: block; border: 1px dashed #d1d5db; background: #fff; }
footer { margin: 0 24px 24px; color: #6b7280; font-size: 12px; }
"""


def diagram_order():
    """Every generated SVG, in the order docs/pages/firmware-design.md shows them, the rest after."""
    svgs = sorted(p.resolve() for d in IMAGE_DIRS for p in d.rglob("*.svg"))
    design = ROOT / "docs" / "pages" / "firmware-design.md"
    seen = []
    if design.exists():
        for ref in re.findall(r"!\[[^\]]*\]\(([^)]+\.svg)\)", design.read_text(encoding="utf-8")):
            path = (design.parent / ref).resolve()
            if path in svgs and path not in seen:
                seen.append(path)
    return seen + [p for p in svgs if p not in seen]


def export_proof() -> Path:
    """docs/diagrams.html: all diagrams at full size, each with its file, generator and where it's used."""
    out = ROOT / "docs" / "diagrams.html"
    docs = [(md, md.read_text(encoding="utf-8")) for md in md_files()]
    nav, sections = [], []
    for i, svg in enumerate(diagram_order(), 1):
        rel = svg.relative_to(ROOT).as_posix()
        name = rel
        anchor = "d" + str(i)
        size = re.search(r'width="(\d+)" height="(\d+)"', svg.read_text(encoding="utf-8")[:400])
        tool = next(t for key, t in GENERATORS if key in name)
        used = []
        for md, text in docs:
            if any((md.parent / ref).resolve() == svg for ref in re.findall(r"\(([^)]+\.svg)\)", text)):
                page = os.path.relpath(md.with_suffix(".html"), out.parent).replace(os.sep, "/")
                used.append(f'<a href="{page}">{html.escape(md.relative_to(ROOT).as_posix())}</a>')
        src = os.path.relpath(svg, out.parent).replace(os.sep, "/")
        tool_link = os.path.relpath(ROOT / tool, out.parent).replace(os.sep, "/")
        nav.append(f'<a href="#{anchor}">{i}. {html.escape(svg.stem)}</a>')
        sections.append(
            f'<section id="{anchor}"><h2>{i}. {html.escape(name)}</h2>\n'
            f'<div class="meta"><a href="{src}">{html.escape(rel)}</a>'
            + (f" · {size.group(1)} × {size.group(2)}" if size else "")
            + f' · drawn by <a href="{tool_link}">{tool}</a>'
            + f" · used in: {', '.join(used) if used else '<b>not used in any document</b>'}</div>\n"
            f'<a href="{src}"><img src="{src}" alt="{html.escape(name)}"></a></section>'
        )
    out.write_text(
        '<!DOCTYPE html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n'
        f"<title>Darko MP3 Board: all diagrams</title>\n<style>{PROOF_CSS}</style>\n</head>\n<body>\n"
        f"<header><h1>Darko MP3 Board: all diagrams ({len(sections)})</h1><nav>{''.join(nav)}</nav></header>\n"
        + "\n".join(sections)
        + "\n<footer>Generated by software/tools/export_html.py from the generated drawings. Diagrams are shown at full size; "
        "click one to open the original file.</footer>\n</body>\n</html>\n",
        encoding="utf-8",
    )
    return out


def main():
    for md in md_files():
        print(f"{md.relative_to(ROOT)} -> {export(md).relative_to(ROOT)}")
    print(f"all diagrams -> {export_proof().relative_to(ROOT)}")


if __name__ == "__main__":
    main()
