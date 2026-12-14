"""Write the KiCad schematic from software/tools/pcb_design.py: every part's library symbol, grouped by function,
with a net label on every pin (and a no-connect flag on unused pins). Same netlist as the PCB, so the two
match by construction; the footprint links use the same symbol UUIDs as make_pcb.py.

Called by make_pcb.py; runs under KiCad's Python or plain Python (no pcbnew needed).
"""

import os
import re
import uuid
from pathlib import Path

import pcb_design as P

KICAD = Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "KiCad" / "10.0"
SYM_DIR = KICAD / "share" / "kicad" / "symbols"
GRID = 2.54

# Function blocks, top to bottom, left to right: (title, refs)
BLOCKS = [
    ("Power: USB-C in, ESD, 3.3 V", ["J1", "U4", "R1", "R2", "C1", "U3", "C2", "D1", "R10"]),
    ("MCU: ESP32-S3, reset, boot, status", ["U1", "C3", "C4", "R3", "C5", "SW2", "SW3", "D2", "R35"]),
    ("microSD (SPI)", ["J2", "R4", "R5", "R6", "R7", "R8", "C8", "C9"]),
    ("Line out: PCM5102A DAC, J5 3.5 mm, J6 header",
     ["U6", "FB1", "C12", "C13", "C14", "C15", "C16", "C17", "C18", "R34", "R32", "R33", "C19", "C20", "J5", "J6"]),
    ("Speakers: 2x MAX98357A", ["U2", "C6", "C7", "R9", "J3", "U5", "C10", "C11", "R31", "J4"]),
] + [
    (f"Button port {k}", [f"J{6 + k}", f"R{10 + k}", f"Q{k}", f"R{20 + k}"]) for k in range(1, 11)
] + [("Mounting holes", ["H1", "H2", "H3", "H4"])]  # fmt: skip
PWR_FLAGS = ["VBUS", "GND", "AVDD"]

# ---- s-expressions -------------------------------------------------------------------------------

_TOK = re.compile(r'\s*(?:(\()|(\))|"((?:[^"\\]|\\.)*)"|([^\s()"]+))')


class Q(str):
    """A quoted string atom."""


def parse(text):
    stack, cur = [], []
    pos = 0
    while True:
        m = _TOK.match(text, pos)
        if not m or m.end() == pos:
            break
        pos = m.end()
        if m.group(1):
            stack.append(cur)
            cur = []
        elif m.group(2):
            done = cur
            cur = stack.pop()
            cur.append(done)
        elif m.group(3) is not None:
            cur.append(Q(m.group(3).replace('\\"', '"').replace("\\\\", "\\")))
        else:
            cur.append(m.group(4))
    return cur[0]


def dump(x, ind=0):
    if isinstance(x, list):
        flat = all(not isinstance(i, list) for i in x)
        if flat:
            return "(" + " ".join(dump(i) for i in x) + ")"
        pad = "\t" * (ind + 1)
        parts = [dump(i, ind + 1) for i in x]
        head = []
        while parts and not isinstance(x[len(head)], list):
            head.append(parts.pop(0))
        return "(" + " ".join(head) + "".join("\n" + pad + p for p in parts) + "\n" + "\t" * ind + ")"
    if isinstance(x, Q):
        return '"' + x.replace("\\", "\\\\").replace('"', '\\"') + '"'
    if isinstance(x, float):
        return f"{x:.4f}".rstrip("0").rstrip(".")
    return str(x)


def find(node, key):
    return [n for n in node if isinstance(n, list) and n and n[0] == key]


def first(node, key):
    found = find(node, key)
    return found[0] if found else None


# ---- Library symbols -----------------------------------------------------------------------------

_libs = {}


def lib_symbols(lib):
    if lib not in _libs:
        tree = parse((SYM_DIR / f"{lib}.kicad_sym").read_text(encoding="utf-8"))
        _libs[lib] = {s[1]: s for s in find(tree, "symbol")}
    return _libs[lib]


def resolve(lib_id):
    """The library symbol, flattened if it extends another, renamed to its full lib_id."""
    lib, name = lib_id.split(":")
    syms = lib_symbols(lib)
    sym = syms[name]
    ext = first(sym, "extends")
    if ext:
        parent = syms[ext[1]]
        props = {p[1]: p for p in find(sym, "property")}
        body = []
        for item in parent[2:]:
            if isinstance(item, list) and item[0] == "property" and item[1] in props:
                body.append(props.pop(item[1]))
            elif isinstance(item, list) and item[0] == "symbol":
                body.append([item[0], Q(item[1].replace(ext[1], name, 1))] + item[2:])
            else:
                body.append(item)
        body += list(props.values())
        sym = ["symbol", Q(name)] + body
    out = ["symbol", Q(lib_id)] + [i for i in sym[2:] if not (isinstance(i, list) and i[0] == "extends")]
    return out


def pins(sym):
    """[(number, name, x, y, angle)] in symbol coordinates (y up), all units."""
    out = []
    for unit in find(sym, "symbol"):
        for pin in find(unit, "pin"):
            at = first(pin, "at")
            num = first(pin, "number")[1]
            name = first(pin, "name")[1]
            out.append((str(num), str(name), float(at[1]), float(at[2]), float(at[3]) if len(at) > 3 else 0.0))
    return out


def extent(sym):
    xs, ys = [], []
    for _, _, x, y, _ in pins(sym):
        xs.append(x)
        ys.append(y)
    for unit in find(sym, "symbol"):
        for g in find(unit, "rectangle"):
            for key in ("start", "end"):
                pt = first(g, key)
                xs.append(float(pt[1]))
                ys.append(float(pt[2]))
    if not xs:
        return -2.54, -2.54, 2.54, 2.54
    return min(xs), min(ys), max(xs), max(ys)


# ---- Schematic -----------------------------------------------------------------------------------


def snap(v):
    return round(v / GRID) * GRID


def effects(size=1.27, justify=None, hide=False):
    e = ["effects", ["font", ["size", size, size]]]
    if justify:
        e.append(["justify", justify])
    if hide:
        e.append(["hide", "yes"])
    return e


def prop(name, value, x, y, hide=False, justify=None):
    return ["property", Q(name), Q(value), ["at", x, y, 0], effects(justify=justify, hide=hide)]


def write(path, sym_uuid):
    root = str(uuid.uuid5(uuid.NAMESPACE_URL, "darko-mp3/root"))
    project = path.stem
    used = {}
    items = []
    PAGE_W = 560.0
    # Lay out each block on its own (a title, then its parts in one row), then flow the blocks on the page
    blocks = []
    for title, refs in BLOCKS:
        placed, x, h_max = [], 0.0, 0.0
        for ref in refs:
            p = P.PARTS[ref]
            sym = used.setdefault(p.symbol, resolve(p.symbol))
            x0, y0, x1, y1 = extent(sym)
            rl, rr, rt, rb = label_room(p, sym)
            w = x1 - x0 + rl + rr + 6.0
            h = y1 - y0 + rt + rb + 8.0
            placed.append((p, sym, x + rl - x0, rt + y1))
            x += w
            h_max = max(h_max, h)
        blocks.append((title, placed, max(x, 3.0 * len(title)), h_max + 8.0))
    bx, by, row_h, width_max = 20.0, 30.0, 0.0, 0.0
    for title, placed, w, h in blocks:
        if bx + w > PAGE_W and bx > 20.0:
            bx, by, row_h = 20.0, by + row_h + 6.0, 0.0
        items.append(["text", Q(title), ["at", snap(bx), snap(by), 0],
                      ["effects", ["font", ["size", 2.5, 2.5], "bold"], ["justify", "left"]], ["uuid", Q(_uid(title))]])  # fmt: skip
        for p, sym, ox, oy in placed:
            sx, sy = snap(bx + ox), snap(by + 8.0 + oy)
            items.append(_instance(p, sym, sx, sy, sym_uuid[p.ref], root, project))
            items += _pin_labels(p, sym, sx, sy)
        if len(placed) > 1:
            items.append(["rectangle", ["start", snap(bx - 3), snap(by - 5)], ["end", snap(bx + w - 2), snap(by + h)],
                          ["stroke", ["width", 0.15], ["type", "dash"]], ["fill", ["type", "none"]],
                          ["uuid", Q(_uid("box/" + title))]])  # fmt: skip
        bx += w + 8.0
        row_h = max(row_h, h)
        width_max = max(width_max, bx)
    y = by + row_h + 6.0
    # Power flags so ERC knows the supply nets are driven
    used.setdefault("power:PWR_FLAG", resolve("power:PWR_FLAG"))
    fx = 20.0
    for k, net in enumerate(PWR_FLAGS):
        fx = 20.0 + k * 30.0
        u = _uid(f"flag/{net}")
        items.append(["symbol", ["lib_id", Q("power:PWR_FLAG")], ["at", snap(fx), snap(y + 6), 0], ["unit", 1],
                      ["exclude_from_sim", "no"], ["in_bom", "no"], ["on_board", "no"], ["dnp", "no"], ["uuid", Q(u)],
                      prop("Reference", f"#FLG0{k + 1}", snap(fx), snap(y + 2), hide=True),
                      prop("Value", "PWR_FLAG", snap(fx), snap(y + 2)),
                      prop("Footprint", "", snap(fx), snap(y + 6), hide=True),
                      prop("Datasheet", "", snap(fx), snap(y + 6), hide=True),
                      ["pin", Q("1"), ["uuid", Q(_uid(f"flag/{net}/1"))]],
                      ["instances", ["project", Q(project), ["path", Q("/" + root), ["reference", Q(f"#FLG0{k + 1}")],
                                                             ["unit", 1]]]]])  # fmt: skip
        items.append(_label(net, snap(fx), snap(y + 6), 270))
    y += 20.0
    paper = next(n for n, (pw, ph) in (("A3", (420, 297)), ("A2", (594, 420)), ("A1", (841, 594)), ("A0", (1189, 841)))
                 if pw >= width_max + 20 and ph >= y + 20)  # fmt: skip
    doc = [
        "kicad_sch", ["version", 20231120], ["generator", Q("darko_make_schematic")], ["generator_version", Q("8.0")],
        ["uuid", Q(root)], ["paper", Q(paper)],
        ["title_block", ["title", Q("Darko MP3 Board")], ["rev", Q("A")], ["company", Q("Darko")],
         ["comment", 1, Q("Generated by software/tools/make_schematic.py from software/tools/pcb_design.py: edit those, not this file")]],
        ["lib_symbols"] + list(used.values()),
    ] + items + [["sheet_instances", ["path", Q("/"), ["page", Q("1")]]]]  # fmt: skip
    path.write_text(dump(doc) + "\n", encoding="utf-8")
    return paper


def _uid(key):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, "darko-mp3/sch/" + key))


def _instance(p, sym, sx, sy, u, root, project):
    x0, y0, x1, y1 = extent(sym)
    node = [
        "symbol", ["lib_id", Q(p.symbol)], ["at", sx, sy, 0], ["unit", 1], ["exclude_from_sim", "no"],
        ["in_bom", "yes" if p.ref[0] != "H" else "no"], ["on_board", "yes"], ["dnp", "no" if p.fit else "yes"],
        ["uuid", Q(u)],
        prop("Reference", p.ref, sx + x1 + 1.27, sy - y1, justify="left"),
        prop("Value", p.value, sx + x1 + 1.27, sy - y1 + 2.54, justify="left"),
        prop("Footprint", p.footprint, sx, sy, hide=True),
        prop("Datasheet", "", sx, sy, hide=True),
    ]  # fmt: skip
    if p.mpn:
        node.append(prop("MPN", p.mpn, sx, sy, hide=True))
    if p.lcsc:
        node.append(prop("LCSC", p.lcsc, sx, sy, hide=True))
    for num, *_ in pins(sym):
        node.append(["pin", Q(num), ["uuid", Q(_uid(f"{p.ref}/{num}"))]])
    node.append(["instances", ["project", Q(project), ["path", Q("/" + root), ["reference", Q(p.ref)], ["unit", 1]]]])
    return node


def _label(net, x, y, angle):
    justify = "left" if angle in (0, 90) else "right"
    return ["label", Q(net), ["at", x, y, angle], effects(justify=justify), ["uuid", Q(_uid(f"label/{net}/{x}/{y}"))]]


def label_room(p, sym):
    """Room (mm) the pin labels need on the left, right, top and bottom of the symbol."""
    room = [2.0, 2.0, 2.0, 2.0]
    for num, _, _, _, ang in pins(sym):
        net = p.pins.get(num) or ""
        need = 2.0 + 1.05 * len(net) + 1.0
        side = {0: 0, 180: 1, 270: 2, 90: 3}[int(ang) % 360]  # pin pointing right sits on the left side, etc.
        room[side] = max(room[side], need)
    return room


def _pin_labels(p, sym, sx, sy):
    out = []
    for num, _, px, py, ang in pins(sym):
        x, y = round(sx + px, 4), round(sy - py, 4)
        net = p.pins.get(num)
        if net is None and num not in p.pins:
            net = ""
        if net:
            out.append(_label(net, x, y, int((ang + 180) % 360)))
        else:
            out.append(["no_connect", ["at", x, y], ["uuid", Q(_uid(f"nc/{p.ref}/{num}"))]])
    return out
