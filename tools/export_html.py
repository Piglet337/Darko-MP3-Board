"""Export every Markdown file in the repo to a standalone .html next to it.

The .md files stay the source of truth; the .html copies are git-ignored and
just for convenient reading in a browser. Links to other .md files are
rewritten to point at their .html copies. Works offline (no web fonts/CDNs).

Requires: pip install markdown
Run:      python tools/export_html.py
"""
import html
import re
from pathlib import Path

import markdown

ROOT = Path(__file__).resolve().parent.parent
SKIP_DIRS = {".git", ".pio", ".vscode", "node_modules", "release", "__pycache__"}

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
        "<!DOCTYPE html>\n<html lang=\"en\">\n<head>\n<meta charset=\"utf-8\">\n"
        "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">\n"
        f"<title>{html.escape(title)}</title>\n<style>{CSS}</style>\n</head>\n<body>\n"
        f"<main>\n{body}\n</main>\n"
        f"<footer>Generated from {html.escape(rel)} by tools/export_html.py. "
        "Edit the .md file, not this one.</footer>\n</body>\n</html>\n",
        encoding="utf-8")
    return out


def main():
    for md in md_files():
        print(f"{md.relative_to(ROOT)} -> {export(md).relative_to(ROOT)}")


if __name__ == "__main__":
    main()
