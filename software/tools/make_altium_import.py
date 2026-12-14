"""Write the Altium import package (hardware/pcb/import/) from software/tools/pcb_design.py and the rev A KiCad PCB.

Altium Designer 25 imports KiCad files with File » Import Wizard, but it reads KiCad 8 syntax. This writes:

  darko_mp3.kicad_pro / .kicad_sch   Master C, the hierarchy top: one sheet symbol per group, wired together
  <Group>.kicad_sch                  one page per group: parts wired together, ports (hierarchical labels)
                                     for nets that leave the page, power symbols for GND / +3V3 / VBUS
  darko_mp3.kicad_pcb                hardware/pcb/darko_mp3.kicad_pcb rewritten in KiCad 8 syntax (a numbered
                                     net table, net names without the "/" prefix, footprint links to the
                                     hierarchical sheets)
  docs/Master_A.kicad_sch            documentation: every group on one page, wired inside each group, net
                                     labels between groups
  docs/Master_B.kicad_sch            documentation: every group on one page, a net label on every pin

Master C plus the group pages is the compiled design; Masters A and B are imported on their own and get a
compile mask in Altium. Every part carries a visible "Friendly Name" (FRIENDLY below), its designator and
its value. After writing, the script checks the result with kicad-cli: the netlist of each schematic
against pcb_design.nets(), and a DRC with schematic parity on the PCB.

Altium is the master copy of the board from here on (see docs/pages/pcb.md); this script is a
one-time seed. Run it with any Python 3 (KiCad's symbol libraries must be installed for the symbols):

    python software/tools/make_altium_import.py
"""

import heapq
import json
import os
import re
import subprocess
import sys
import uuid
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import make_schematic as S  # noqa: E402
import pcb_design as P  # noqa: E402
from make_schematic import Q  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "hardware" / "pcb" / "kicad"  # rev A KiCad files: restore hardware/pcb/ from commit 2d0ecdc here to rerun
OUT = ROOT / "hardware" / "pcb" / "import"
NAME = "darko_mp3"
KICAD_CLI = S.KICAD / "bin" / "kicad-cli.exe"
G = 1.27  # routing grid, mm
CHAR = 1.15  # width of one character of 1.27 mm text, mm
POWER = {"GND": "power:GND", "+3V3": "power:+3V3", "VBUS": "power:VBUS"}
ROOT_UUID = str(uuid.uuid5(uuid.NAMESPACE_URL, "darko-mp3/root"))

# Groups: (sheet name, file stem, clusters of refs). Each cluster is laid out as a block of rows.
GROUPS = [
    ("Power", "Power", [["J1", "U4", "R1", "R2", "C1"], ["U3", "C2", "R10", "D1"]]),
    ("MCU", "MCU", [["U1"], ["C3", "C4", "R3", "C5", "SW3", "SW2"], ["R35", "D2"]]),
    ("microSD (SPI)", "MicroSD", [["J2"], ["R4", "R5", "R6", "R7", "R8", "C8", "C9"]]),
    ("Line out", "LineOut",
     [["U6", "FB1", "C12", "C15", "C13", "C14", "C16", "C17", "C18", "R34"], ["R32", "R33", "C19", "C20", "J5", "J6"]]),
    ("Speakers", "Speakers", [["U2", "C6", "C7", "R9", "J3"], ["U5", "C10", "C11", "R31", "J4"]]),
    ("Button ports", "ButtonPorts", [[f"J{6 + k}", f"R{10 + k}", f"Q{k}", f"R{20 + k}"] for k in range(1, 11)]),
    ("Mounting holes", "MountingHoles", [["H1", "H2", "H3", "H4"]]),
]  # fmt: skip

FRIENDLY = {
    "J1": "USB-C power/data in", "U4": "USB ESD protection", "R1": "USB-C CC1 pull-down",
    "R2": "USB-C CC2 pull-down", "C1": "VBUS bulk cap", "U3": "3.3 V LDO regulator", "C2": "3.3 V output cap",
    "D1": "Power LED", "R10": "Power LED resistor",
    "U1": "ESP32-S3 MCU module", "C3": "3.3 V bulk cap", "C4": "3.3 V decoupling cap", "R3": "EN pull-up",
    "C5": "EN reset delay cap", "SW2": "BOOT button", "SW3": "RESET button", "D2": "Status LED",
    "R35": "Status LED resistor",
    "J2": "Micro SD card mount", "R4": "SD MOSI pull-up", "R5": "SD MISO pull-up", "R6": "SD DAT1 pull-up",
    "R7": "SD DAT2 pull-up", "R8": "SD CS pull-up", "C8": "SD bulk cap", "C9": "SD decoupling cap",
    "U6": "Line-out DAC", "FB1": "DAC analog supply filter", "C12": "AVDD decoupling cap", "C15": "AVDD bulk cap",
    "C13": "DAC decoupling cap", "C14": "DAC decoupling cap", "C16": "DAC LDO output cap",
    "C17": "Charge pump flying cap", "C18": "Charge pump VNEG cap", "R34": "XSMT pull-up (unmute)",
    "R32": "Line out L series resistor", "R33": "Line out R series resistor", "C19": "Line out L filter cap",
    "C20": "Line out R filter cap", "J5": "3.5 mm line-out jack", "J6": "Line-out header",
    "U2": "Left speaker amp", "U5": "Right speaker amp", "C6": "Left amp bulk cap", "C10": "Right amp bulk cap",
    "C7": "Left amp decoupling cap", "C11": "Right amp decoupling cap", "R9": "Left amp channel select",
    "R31": "Right amp channel select", "J3": "Left speaker connector", "J4": "Right speaker connector",
}  # fmt: skip
for _k in range(1, 11):
    FRIENDLY[f"J{6 + _k}"] = f"Button port {_k}"
    FRIENDLY[f"Q{_k}"] = f"Port {_k} LED driver"
    FRIENDLY[f"R{10 + _k}"] = f"Port {_k} gate resistor"
    FRIENDLY[f"R{20 + _k}"] = f"Port {_k} gate pull-down"
for _k in range(1, 5):
    FRIENDLY[f"H{_k}"] = f"Mounting hole {_k}"

DIRS = {0: (1, 0), 90: (0, -1), 180: (-1, 0), 270: (0, 1)}  # screen angle -> (dx, dy), y down


def sym_uuid(ref):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f"darko-mp3/{ref}"))  # same as make_pcb.py


def sheet_uuid(stem):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f"darko-mp3/altium/sheet/{stem}"))


def snap(v, step=2.54):
    return round(round(v / step) * step, 4)


def text_w(s):
    return len(s) * CHAR + 1.0


# ---- Symbols ---------------------------------------------------------------------------------------------


def body_extent(sym):
    """Symbol bounding box (symbol coords, y up) from pins and every graphic item."""
    xs, ys = [], []
    for _, _, x, y, _ in S.pins(sym):
        xs.append(x)
        ys.append(y)
    for unit in S.find(sym, "symbol"):
        for g in unit[2:]:
            if not isinstance(g, list):
                continue
            if g[0] == "rectangle":
                for key in ("start", "end"):
                    pt = S.first(g, key)
                    xs.append(float(pt[1]))
                    ys.append(float(pt[2]))
            elif g[0] == "polyline":
                for xy in S.find(S.first(g, "pts"), "xy"):
                    xs.append(float(xy[1]))
                    ys.append(float(xy[2]))
            elif g[0] == "circle":
                c, r = S.first(g, "center"), float(S.first(g, "radius")[1])
                xs += [float(c[1]) - r, float(c[1]) + r]
                ys += [float(c[2]) - r, float(c[2]) + r]
            elif g[0] == "arc":
                for key in ("start", "mid", "end"):
                    pt = S.first(g, key)
                    xs.append(float(pt[1]))
                    ys.append(float(pt[2]))
    return min(xs), min(ys), max(xs), max(ys)


class Pin:
    """One connection point of a placed part (stacked pins merged), in part-relative screen mm."""

    def __init__(self, nums, net, dx, dy, out):
        self.nums, self.net, self.dx, self.dy, self.out = nums, net, dx, dy, out


def part_pins(p, sym):
    by_loc = {}
    for num, _, px, py, ang in S.pins(sym):
        key = (round(px, 4), round(-py, 4))
        by_loc.setdefault(key, []).append((num, int((ang + 180) % 360)))
    out = []
    for (dx, dy), items in by_loc.items():
        nets = {p.pins.get(n) or "" for n, _ in items}
        real = nets - {""}
        assert len(real) <= 1, f"{p.ref}: stacked pins {items} on different nets {real}"
        out.append(Pin([n for n, _ in items], real.pop() if real else "", dx, dy, items[0][1]))
    return out


# ---- Layout ----------------------------------------------------------------------------------------------


class Placed:
    """A part placed on a group page, with what decorates each of its pins."""

    def __init__(self, p, sym):
        self.p, self.sym = p, sym
        self.x0, y0, self.x1, y1 = body_extent(sym)
        self.top, self.bot = -y1, -y0  # screen offsets of the body's top and bottom
        self.pins = part_pins(p, sym)
        self.x = self.y = 0.0
        self.deco = {}  # pin index -> "nc" | "power" | "label" | "port" | "wire" | "wire+port"
        self.fields_side = 0
        self.halo = [0.0, 0.0, 0.0, 0.0]  # room needed right, top, left, bottom (mm)


def deco_len(kind, net, horizontal):
    if kind == "nc":
        return 0.0
    if kind == "power":
        return 2.54 + 2.54 + (1.5 + text_w(net) if horizontal else 2.6)
    if kind in ("label", "port", "wire+port"):
        return G + 2.0 + text_w(net)
    return G


def port_owners(group_refs, all_nets):
    """net -> the part on this page that carries the net's port: the one with the fewest pins (most room)."""
    out = {}
    for net, pads in all_nets.items():
        here = sorted({r for r, _ in pads if r in group_refs}, key=lambda r: (len(P.PARTS[r].pins), r))
        if here and not {r for r, _ in pads} <= group_refs:
            out[net] = here[0]
    return out


def decorate(pl, group_refs, mode, all_nets, owners, ported):
    """Pick a decoration per pin. mode 'wired': wires inside the group, ports for nets leaving it."""
    for i, pin in enumerate(pl.pins):
        net = pin.net
        if not net:
            kind = "nc"
        elif net in POWER:
            kind = "power"
        elif mode == "labels":
            kind = "label"
        else:
            refs = {r for r, _ in all_nets[net]}
            leaves = not refs <= group_refs
            local = sum(1 for r, _ in all_nets[net] if r in group_refs)
            if local < 2 and leaves:
                kind = "port"
            elif leaves and owners.get(net) == pl.p.ref and net not in ported:
                ported.add(net)
                kind = "wire+port"
            else:
                kind = "wire"
        pl.deco[i] = kind


def size_halo(pl):
    sides = {0: 0, 90: 1, 180: 2, 270: 3}
    pl.halo = [0.0, 0.0, 0.0, 0.0]
    for i, pin in enumerate(pl.pins):
        s = sides[pin.out]
        need = deco_len(pl.deco[i], pin.net, pin.out in (0, 180))
        edge = (pin.dx - pl.x1, -(pin.dy - pl.top), -(pin.dx - pl.x0), pin.dy - pl.bot)[s]  # pin tip past body
        pl.halo[s] = max(pl.halo[s], need + max(edge, 0.0))
    used = {sides[pin.out] for pin in pl.pins}
    fw = max(text_w(FRIENDLY[pl.p.ref]), text_w(pl.p.ref), text_w(pl.p.value))
    for s in (0, 1, 2, 3):
        if s not in used:
            pl.fields_side = s
            break
    else:
        pl.fields_side = 1
    s = pl.fields_side
    if s in (0, 2):
        pl.halo[s] = max(pl.halo[s], 1.27 + fw)
        pl.halo[1] = max(pl.halo[1], 1.27)
    else:
        pl.halo[s] += 3 * 2.54 + 1.27
        if fw > pl.x1 - pl.x0:
            pl.halo[0] = max(pl.halo[0], fw - (pl.x1 - pl.x0))


def flow(blocks, width, gap_x, gap_y):
    """blocks: [(w, h, payload)] -> [(x, y, payload)], left to right, wrapping at width; and total (w, h)."""
    out, x, y, row_h, w_max = [], 0.0, 0.0, 0.0, 0.0
    for w, h, payload in blocks:
        if x > 0 and x + w > width:
            x, y, row_h = 0.0, y + row_h + gap_y, 0.0
        out.append((x, y, payload))
        x += w + gap_x
        row_h = max(row_h, h)
        w_max = max(w_max, x - gap_x)
    return out, (w_max, y + row_h)


class GroupLayout:
    """A group's parts placed relative to (0, 0), and, in 'wired' mode, the routed wires."""

    def __init__(self, title, stem, clusters, mode, all_nets):
        self.title, self.stem, self.mode = title, stem, mode
        refs = {r for c in clusters for r in c}
        owners, ported = port_owners(refs, all_nets), set()
        self.parts, cluster_blocks = [], []
        for cluster in clusters:
            placed = []
            for ref in cluster:
                p = P.PARTS[ref]
                pl = Placed(p, S.resolve(p.symbol))
                decorate(pl, refs, mode, all_nets, owners, ported)
                size_halo(pl)
                placed.append(pl)
            items = [
                (pl.halo[2] + (pl.x1 - pl.x0) + pl.halo[0], pl.halo[1] + (pl.bot - pl.top) + pl.halo[3], pl)
                for pl in placed
            ]
            pos, (cw, ch) = flow(items, 190.0, 7.62, 7.62)
            cluster_blocks.append((cw, ch, pos))
        pos, (self.w, self.h) = flow(cluster_blocks, 380.0, 15.24, 12.7)
        for bx, by, cpos in pos:
            for x, y, pl in cpos:
                pl.x = snap(bx + x + pl.halo[2] - pl.x0)
                pl.y = snap(by + y + pl.halo[1] - pl.top)
                self.parts.append(pl)
        self.wires, self.junctions, self.fallback, self.net_labels = [], [], [], []
        if mode == "wired":
            self.route()

    # -- Obstacles and routing --

    def route(self):
        r = Router()
        terminals = {}  # net -> [stub end node]
        outs = {}  # stub end node -> outward direction
        for pl in self.parts:
            gx0, gy0 = r.node(pl.x + pl.x0, pl.y + pl.top)
            gx1, gy1 = r.node(pl.x + pl.x1, pl.y + pl.bot)
            r.block_rect(gx0, gy0, gx1, gy1)
            r.block_rect(*self.fields_rect(pl, grid=r))
            for i, pin in enumerate(pl.pins):
                kind = pl.deco[i]
                tip = r.node(pl.x + pin.dx, pl.y + pin.dy)
                dx, dy = DIRS[pin.out]
                end = (tip[0] + dx, tip[1] + dy)
                if kind == "nc":
                    r.hard[tip] = "~nc"
                    continue
                if kind.startswith("wire"):
                    r.claim_stub(tip, end, pin.net)
                    terminals.setdefault(pin.net, []).append(end)
                    outs[end] = pin.out
                else:
                    r.hard[tip] = r.hard[end] = pin.net
                if kind == "power":
                    end2 = (end[0] + dx, end[1] + dy)
                    r.hard[end2] = pin.net
                    n = 2 + (int(text_w(pin.net) / G) + 2 if pin.out in (0, 180) else 2)
                    r.block_ray(end2, pin.out, 1, n, 2)
                elif kind in ("port", "label", "wire+port"):
                    r.block_ray(end, pin.out, 1, int((2.0 + text_w(pin.net)) / G) + 1, 0)
        order = sorted(terminals, key=lambda n: _span(terminals[n]))
        ported = {pl.pins[i].net for pl in self.parts for i, k in pl.deco.items() if k == "wire+port"}
        for net in order:
            if r.route_net(net, terminals[net]):  # unreachable pins: label every pin of the net instead
                ports = {r.node(pl.x + pin.dx, pl.y + pin.dy) for pl in self.parts for i, pin in enumerate(pl.pins)
                         if pin.net == net and pl.deco[i] == "wire+port"}  # fmt: skip
                for node in terminals[net]:
                    tip = (node[0] - DIRS[outs[node]][0], node[1] - DIRS[outs[node]][1])
                    if tip not in ports:
                        self.fallback.append((net, node, outs[node]))
        for net in order:
            if net not in ported:
                spot = r.label_spot(net)
                if spot:
                    self.net_labels.append((net, spot[0] * G, spot[1] * G, spot[2]))
        self.wires = [((a[0] * G, a[1] * G), (b[0] * G, b[1] * G), net) for a, b, net in r.segments()]
        self.junctions = [(n[0] * G, n[1] * G) for n in r.junctions()]

    def fields_rect(self, pl, grid=None):
        """The field block (friendly name, designator, value) as a rectangle, mm or grid nodes."""
        fw = max(text_w(FRIENDLY[pl.p.ref]), text_w(pl.p.ref), text_w(pl.p.value))
        s = pl.fields_side
        if s == 0:
            x, y = pl.x + pl.x1 + 1.27, pl.y + pl.top
        elif s == 2:
            x, y = pl.x + pl.x0 - 1.27 - fw, pl.y + pl.top
        elif s == 1:
            x, y = pl.x + pl.x0, pl.y + pl.top - pl.halo[1] + 1.27
        else:
            x, y = pl.x + pl.x0, pl.y + pl.bot + pl.halo[3] - 3 * 2.54
        rect = (x, y, x + fw, y + 3 * 2.54)
        if grid is None:
            return rect
        a, b = grid.node(rect[0], rect[1], floor=True), grid.node(rect[2], rect[3], floor=False)
        return a[0], a[1], b[0], b[1]


def _span(nodes):
    xs, ys = [n[0] for n in nodes], [n[1] for n in nodes]
    return max(xs) - min(xs) + max(ys) - min(ys)


class Router:
    """Grid maze router for schematic wires. Nets may cross at right angles; they never touch otherwise."""

    BEND, CROSS, LIMIT = 4, 3, 400_000

    def __init__(self):
        self.blocked = set()
        self.nets_at = {}  # node -> set of nets with wire through it
        self.hard = {}  # node -> net with an end, bend, junction or pin there (no other net may touch)
        self.edges = {}  # (a, b) sorted -> net

    @staticmethod
    def node(x, y, floor=None):
        fx, fy = x / G, y / G
        if floor is True:
            return int(fx // 1), int(fy // 1)
        if floor is False:
            return -int(-fx // 1), -int(-fy // 1)
        return round(fx), round(fy)

    def block_rect(self, x0, y0, x1, y1):
        for x in range(min(x0, x1), max(x0, x1) + 1):
            for y in range(min(y0, y1), max(y0, y1) + 1):
                self.blocked.add((x, y))

    def block_ray(self, start, out, first, length, half):
        dx, dy = DIRS[out]
        for k in range(first, length + 1):
            cx, cy = start[0] + dx * k, start[1] + dy * k
            for w in range(-half, half + 1):
                self.blocked.add((cx + w, cy) if dx == 0 else (cx, cy + w))

    def claim_stub(self, tip, end, net):
        self._add_edge(tip, end, net)
        self.hard[tip] = net
        self.hard[end] = net

    def _add_edge(self, a, b, net):
        self.edges[tuple(sorted((a, b)))] = net
        self.nets_at.setdefault(a, set()).add(net)
        self.nets_at.setdefault(b, set()).add(net)

    def route_net(self, net, terms):
        """Connect terms (stub ends) into one tree. Returns the terminals that could not be reached."""
        tree = {terms[0]}
        failed = []
        rest = sorted(terms[1:], key=lambda t: abs(t[0] - terms[0][0]) + abs(t[1] - terms[0][1]))
        for t in rest:
            if t in tree:
                continue
            path = self._astar(t, tree, net)
            if path is None:
                failed.append(t)
                continue
            for a, b in zip(path, path[1:]):
                self._add_edge(a, b, net)
            for k, n in enumerate(path):
                tree.add(n)
                bend = 0 < k < len(path) - 1 and (path[k - 1][0] - n[0], path[k - 1][1] - n[1]) != (
                    n[0] - path[k + 1][0],
                    n[1] - path[k + 1][1],
                )
                if k in (0, len(path) - 1) or bend:
                    self.hard[n] = net
        return failed

    def _ok_goal(self, n, net, tree):
        return n in tree and self.nets_at.get(n, set()) <= {net}

    def _astar(self, start, tree, net):
        xs, ys = [n[0] for n in tree], [n[1] for n in tree]
        bx0, bx1, by0, by1 = min(xs), max(xs), min(ys), max(ys)

        def h(n):
            return max(bx0 - n[0], 0, n[0] - bx1) + max(by0 - n[1], 0, n[1] - by1)

        best = {(start, -1): 0}
        prev = {}
        heap = [(h(start), 0, start, -1, False)]
        count = 0
        while heap:
            f, g, n, d, straight = heapq.heappop(heap)
            if best.get((n, d), 1e9) < g:
                continue
            if n != start and self._ok_goal(n, net, tree):
                path = [n]
                st = (n, d)
                while st in prev:
                    st = prev[st]
                    path.append(st[0])
                return path[::-1]
            count += 1
            if count > self.LIMIT:
                return None
            for nd, (dx, dy) in enumerate(((1, 0), (-1, 0), (0, 1), (0, -1))):
                if straight and nd != d:
                    continue
                if d >= 0 and nd == (d ^ 1):
                    continue  # no U-turns
                m = (n[0] + dx, n[1] + dy)
                if m in self.blocked:
                    continue
                if m[0] < -40 or m[1] < -40 or m[0] > 1200 or m[1] > 900:
                    continue
                owner = self.edges.get(tuple(sorted((n, m))))
                if owner is not None and owner != net:
                    continue
                hn = self.hard.get(m)
                others = self.nets_at.get(m, set()) - {net}
                if hn is not None and hn != net:
                    continue
                if net in self.nets_at.get(m, set()) and not self._ok_goal(m, net, tree):
                    continue  # own net, but shared with a crossing: can't join there
                if hn == net and m not in tree:
                    continue  # another terminal stub of this net that isn't connected yet: don't run through
                cross = bool(others)
                cost = g + 1 + (self.BEND if d >= 0 and nd != d else 0) + (self.CROSS if cross else 0)
                if d >= 0 and nd != d and n in self.nets_at and self.nets_at[n] - {net}:
                    continue  # no bends on another net's wire
                st = (m, nd)
                if cost < best.get(st, 1e9):
                    best[st] = cost
                    prev[st] = (n, d)
                    heapq.heappush(heap, (cost + h(m), cost, m, nd, cross))
        return None

    def label_spot(self, net):
        """A point on the net's longest horizontal wire (else vertical) for its net label: (x, y, angle)."""
        best = None
        for a, b, n in self.segments():
            if n != net:
                continue
            length = abs(b[0] - a[0]) + abs(b[1] - a[1])
            horiz = a[1] == b[1]
            score = length + (100 if horiz else 0)
            if length < 2 or (best is not None and score <= best[0]):
                continue
            lo, hi = min(a, b), max(a, b)
            step = (1, 0) if horiz else (0, 1)
            for k in range(1, length):  # a plain point of this wire: no crossing, end or bend of any net
                pt = (lo[0] + step[0] * k, lo[1] + step[1] * k)
                if self.nets_at.get(pt, set()) == {net} and pt not in self.hard:
                    best = (score, pt[0], pt[1], 0 if horiz else 90)
                    break
        return best[1:] if best else None

    def segments(self):
        """Edges merged into straight wires, broken at every bend, end, junction and crossing-free stop."""
        adj = {}
        for (a, b), net in self.edges.items():
            adj.setdefault(a, []).append(b)
            adj.setdefault(b, []).append(a)
        net_of = dict(self.edges)
        done, out = set(), []
        for (a, b), net in self.edges.items():
            if (a, b) in done:
                continue
            horiz = a[1] == b[1]
            line = [a, b]

            def ext(end, step):
                while True:
                    nxt = (end[0] + step[0], end[1] + step[1])
                    e = tuple(sorted((end, nxt)))
                    if net_of.get(e) != net or self._stop(end, net, adj):
                        return end
                    done.add(e)
                    end = nxt

            done.add((a, b))
            lo = ext(a, (-1, 0) if horiz else (0, -1))
            hi = ext(b, (1, 0) if horiz else (0, 1))
            line = [lo, hi]
            out.append((line[0], line[1], net))
        return out

    def _stop(self, n, net, adj):
        """Wires break at a node of their net that isn't a plain straight pass."""
        own = [m for m in adj.get(n, []) if self.edges.get(tuple(sorted((n, m)))) == net]
        if len(own) != 2:
            return True
        a, b = own
        return not (a[0] == b[0] or a[1] == b[1])

    def junctions(self):
        deg = {}
        for (a, b), net in self.edges.items():
            deg[(a, net)] = deg.get((a, net), 0) + 1
            deg[(b, net)] = deg.get((b, net), 0) + 1
        return sorted({n for (n, _), k in deg.items() if k >= 3})


# ---- Writing sheets --------------------------------------------------------------------------------------


class Sheet:
    """Collects the items of one .kicad_sch file."""

    def __init__(self, stem, project, path, title):
        self.stem, self.project, self.path, self.title = stem, project, path, title
        self.items, self.libs, self.n = [], {}, 0

    def uid(self, key=None):
        self.n += 1
        return str(uuid.uuid5(uuid.NAMESPACE_URL, f"darko-mp3/altium/{self.stem}/{key or self.n}"))

    def lib(self, lib_id):
        self.libs.setdefault(lib_id, S.resolve(lib_id))

    def wire(self, a, b):
        self.items.append(["wire", ["pts", ["xy", round(a[0], 4), round(a[1], 4)], ["xy", round(b[0], 4), round(b[1], 4)]],
                           ["stroke", ["width", 0], ["type", "default"]], ["uuid", Q(self.uid())]])  # fmt: skip

    def junction(self, x, y):
        self.items.append(["junction", ["at", round(x, 4), round(y, 4)], ["diameter", 0], ["color", 0, 0, 0, 0],
                           ["uuid", Q(self.uid())]])  # fmt: skip

    def label(self, net, x, y, out, kind="label"):
        justify = "left" if out in (0, 90) else "right"
        node = [kind, Q(net)]
        if kind in ("hierarchical_label", "global_label"):
            node.append(["shape", "bidirectional"])
        node += [["at", round(x, 4), round(y, 4), out], S.effects(justify=justify), ["uuid", Q(self.uid())]]
        self.items.append(node)

    def line(self, a, b):
        """A drawn (non-electrical) line, wire-colored."""
        self.items.append(["polyline", ["pts", ["xy", round(a[0], 4), round(a[1], 4)], ["xy", round(b[0], 4), round(b[1], 4)]],
                           ["stroke", ["width", 0.1524], ["type", "solid"], ["color", 0, 132, 0, 1]],
                           ["fill", ["type", "none"]], ["uuid", Q(self.uid())]])  # fmt: skip

    def dot(self, x, y):
        self.items.append(["circle", ["center", round(x, 4), round(y, 4)], ["radius", 0.4],
                           ["stroke", ["width", 0], ["type", "default"], ["color", 0, 132, 0, 1]],
                           ["fill", ["type", "color"], ["color", 0, 132, 0, 1]], ["uuid", Q(self.uid())]])  # fmt: skip

    def note(self, s, x, y, justify="left"):
        self.items.append(["text", Q(s), ["at", round(x, 4), round(y, 4), 0],
                           ["effects", ["font", ["size", 1.27, 1.27]], ["justify", justify]], ["uuid", Q(self.uid())]])  # fmt: skip

    def no_connect(self, x, y):
        self.items.append(["no_connect", ["at", round(x, 4), round(y, 4)], ["uuid", Q(self.uid())]])

    def text(self, s, x, y, size=2.5):
        self.items.append(["text", Q(s), ["at", round(x, 4), round(y, 4), 0],
                           ["effects", ["font", ["size", size, size], "bold"], ["justify", "left"]],
                           ["uuid", Q(self.uid())]])  # fmt: skip

    def box(self, x0, y0, x1, y1):
        self.items.append(["rectangle", ["start", round(x0, 4), round(y0, 4)], ["end", round(x1, 4), round(y1, 4)],
                           ["stroke", ["width", 0.15], ["type", "dash"]], ["fill", ["type", "none"]],
                           ["uuid", Q(self.uid())]])  # fmt: skip

    def power(self, net, x, y, out, ref):
        lib_id = POWER[net]
        self.lib(lib_id)
        rot = (out - (270 if net == "GND" else 90)) % 360
        dx, dy = DIRS[out]
        vx, vy = x + dx * 4.4, y + dy * 4.4
        just = {0: "right", 180: "left"}.get(out)  # mirrored: the field turns with the symbol
        u = self.uid()
        val = ["property", Q("Value"), Q(net), ["at", round(vx, 4), round(vy, 4), rot % 180],
               S.effects(justify=just) if just else S.effects()]  # fmt: skip
        self.items.append(["symbol", ["lib_id", Q(lib_id)], ["at", round(x, 4), round(y, 4), rot], ["unit", 1],
                           ["exclude_from_sim", "no"], ["in_bom", "no"], ["on_board", "yes"], ["dnp", "no"],
                           ["uuid", Q(u)], S.prop("Reference", ref, x, y, hide=True), val,
                           S.prop("Footprint", "", x, y, hide=True), S.prop("Datasheet", "", x, y, hide=True),
                           ["pin", Q("1"), ["uuid", Q(self.uid())]],
                           ["instances", ["project", Q(self.project), ["path", Q(self.path), ["reference", Q(ref)],
                                                                         ["unit", 1]]]]])  # fmt: skip

    def part(self, pl, x, y, uid, fields):
        p = pl.p
        self.lib(p.symbol)
        fx, fy = fields
        node = [
            "symbol", ["lib_id", Q(p.symbol)], ["at", round(x, 4), round(y, 4), 0], ["unit", 1],
            ["exclude_from_sim", "no"], ["in_bom", "yes" if p.ref[0] != "H" else "no"], ["on_board", "yes"],
            ["dnp", "no" if p.fit else "yes"], ["uuid", Q(uid)],
            S.prop("Reference", p.ref, fx, fy + 2.54, justify="left"),
            S.prop("Value", p.value, fx, fy + 5.08, justify="left"),
            S.prop("Footprint", p.footprint, x, y, hide=True),
            S.prop("Datasheet", "", x, y, hide=True),
            S.prop("Description", FRIENDLY[p.ref], x, y, hide=True),
            S.prop("Friendly Name", FRIENDLY[p.ref], fx, fy, justify="left"),
        ]  # fmt: skip
        if p.mpn:
            node.append(S.prop("MPN", p.mpn, x, y, hide=True))
        if p.lcsc:
            node.append(S.prop("LCSC", p.lcsc, x, y, hide=True))
        for num, *_ in S.pins(pl.sym):
            node.append(["pin", Q(num), ["uuid", Q(self.uid(f"{p.ref}/pin/{num}"))]])
        node.append(["instances", ["project", Q(self.project), ["path", Q(self.path), ["reference", Q(p.ref)],
                                                                 ["unit", 1]]]])  # fmt: skip
        self.items.append(node)

    def save(self, file, extra=(), root=False, w=400.0, h=280.0, page="1"):
        paper = next(
            (["paper", Q(n)] for n, (pw, ph) in (("A4", (297, 210)), ("A3", (420, 297)), ("A2", (594, 420)),
                                                 ("A1", (841, 594)), ("A0", (1189, 841))) if pw >= w and ph >= h),
            ["paper", Q("User"), snap(w + 10, 10), snap(h + 10, 10)],
        )  # fmt: skip
        doc = [
            "kicad_sch", ["version", 20231120], ["generator", Q("darko_make_altium_import")],
            ["generator_version", Q("8.0")], ["uuid", Q(self.path.split("/")[-1] if root else self.uid("file"))],
            paper,
            ["title_block", ["title", Q(self.title)], ["rev", Q("A")], ["company", Q("Darko")],
             ["comment", 1, Q("Seeded by software/tools/make_altium_import.py; the Altium project is the master copy")]],
            ["lib_symbols"] + list(self.libs.values()),
        ] + self.items + list(extra)  # fmt: skip
        if root:
            doc.append(["sheet_instances", ["path", Q("/"), ["page", Q(page)]]])
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(S.dump(doc) + "\n", encoding="utf-8")


class PwrRefs:
    def __init__(self):
        self.n = 0

    def next(self):
        self.n += 1
        return f"#PWR{self.n:03d}"


def emit_group(sheet, gl, ox, oy, port_kind, pwr, uid_of):
    """Draw a group layout on a sheet at offset (ox, oy). port_kind: 'global_label' or 'label'."""
    for pl in gl.parts:
        x, y = ox + pl.x, oy + pl.y
        fx0, fy0, _, _ = gl.fields_rect(pl)
        sheet.part(pl, x, y, uid_of(pl.p.ref), (ox + fx0, oy + fy0 + 1.27))
        for i, pin in enumerate(pl.pins):
            kind = pl.deco[i]
            tx, ty = x + pin.dx, y + pin.dy
            dx, dy = DIRS[pin.out]
            if kind == "nc":
                if not any(n in pl.p.pins and pl.p.pins[n] == "" and _hidden(pl, n) for n in pin.nums):
                    sheet.no_connect(tx, ty)
                continue
            stub = 2.54 if kind == "power" else G
            ex, ey = tx + dx * stub, ty + dy * stub
            if kind == "power":
                sheet.wire((tx, ty), (ex, ey))
                sheet.power(pin.net, ex, ey, pin.out, pwr.next())
                continue
            if kind != "wire":
                if kind != "wire+port":
                    sheet.wire((tx, ty), (ex, ey))
                sheet.label(pin.net, ex, ey, pin.out, "label" if kind == "label" else port_kind)
    for a, b, _ in gl.wires:
        sheet.wire((ox + a[0], oy + a[1]), (ox + b[0], oy + b[1]))
    for x, y in gl.junctions:
        sheet.junction(ox + x, oy + y)
    for net, (nx, ny), out in gl.fallback:
        sheet.label(net, ox + nx * G, oy + ny * G, out)
    for net, x, y, ang in gl.net_labels:
        sheet.label(net, ox + x, oy + y, ang)


def _hidden(pl, num):
    for unit in S.find(pl.sym, "symbol"):
        for pp in S.find(unit, "pin"):
            if str(S.first(pp, "number")[1]) == num:
                return "hide" in pp or any(isinstance(i, list) and i and i[0] == "hide" for i in pp)
    return False


# ---- Master C: sheet symbols -----------------------------------------------------------------------------


def write_master_c(groups_wired, all_nets):
    """The hierarchy top: one sheet symbol per group. The lines between them show which nets join which groups;
    they are drawings, not wires. The group pages connect through global ports (by name), because Altium's KiCad
    importer stacks every sheet entry at the top of its sheet symbol, which shorts them all together."""
    page_nets = {}
    for gl in groups_wired:
        refs = {pl.p.ref for pl in gl.parts}
        page_nets[gl.stem] = sorted(
            {pin.net for pl in gl.parts for i, pin in enumerate(pl.pins) if pl.deco[i] in ("port", "wire+port")},
            key=_net_key,
        )
        assert all(not ({r for r, _ in all_nets[n]} <= refs) for n in page_nets[gl.stem])
    left, right, mid = ["Power", "MicroSD", "MountingHoles"], ["LineOut", "Speakers", "ButtonPorts"], "MCU"
    mcu_nets = page_nets[mid]
    left_nets = [n for s in left for n in page_nets[s]]
    mcu_left = [n for n in mcu_nets if n in left_nets]
    mcu_right = [n for n in mcu_nets if n not in left_nets]
    titles = {gl.stem: gl.title for gl in groups_wired}
    W = 45.72
    boxes = {}  # stem -> (x, y, w, h, [(net, side)])

    def h_of(n):
        return max(15.24, (n + 2) * 2.54)

    mcu_h = h_of(max(len(mcu_left), len(mcu_right)))
    col_x = {"L": 30.48, "M": 160.02, "R": 289.56}
    y0 = 40.64

    def stack(stems, side_pins):
        y = y0
        for s in stems:
            nets = page_nets[s]
            h = h_of(len(nets))
            boxes[s] = [col_x[side_pins], y, W, h, [(n, 0 if side_pins == "L" else 180) for n in nets]]
            y = snap(y + h + 12.7)
        return y

    yl = stack(left, "L")
    yr = stack(right, "R")
    mcu_y = snap(y0 + (max(yl, yr) - y0 - mcu_h) / 2)
    boxes[mid] = [col_x["M"], max(mcu_y, y0), W, mcu_h, [(n, 180) for n in mcu_left] + [(n, 0) for n in mcu_right]]

    sh = Sheet(NAME, NAME, "/" + ROOT_UUID, "Darko MP3 Board: Master C (block diagram)")
    sh.text("Master C: one sheet symbol per group (hierarchy top)", 25.4, 20.32)
    sh.note(
        "Lines show the nets that join groups (drawing only); the pages connect through their ports, by name.",
        25.4,
        25.4,
    )
    r = Router()
    terms = {}
    sheet_nodes = []
    for stem, (x, y, w, h, pins) in boxes.items():
        a, b = r.node(x, y), r.node(x + w, y + h)
        r.block_rect(a[0], a[1] - 2, b[0], b[1] + 2)
        yy = {0: y + 2.54, 180: y + 2.54}
        pin_nodes = []
        for net, out in pins:
            px = x + w if out == 0 else x
            py = yy[out]
            yy[out] = snap(py + 2.54)
            tip = r.node(px, py)
            dx, _ = DIRS[out]
            end = (tip[0] + dx, tip[1])
            r.claim_stub(tip, end, net)
            terms.setdefault(net, []).append(end)
            pin_nodes.append((net, px, py, out))
        sheet_nodes.append((stem, x, y, w, h, pin_nodes))
    fallback = []
    for net in sorted(terms, key=lambda n: _span(terms[n])):
        for node in r.route_net(net, terms[net]):
            fallback.append((net, node))
    for a, b, _ in r.segments():
        sh.line((a[0] * G, a[1] * G), (b[0] * G, b[1] * G))
    for n in r.junctions():
        sh.dot(n[0] * G, n[1] * G)
    for net, (nx, ny) in fallback:
        sh.note(net, nx * G, ny * G - 0.8)
    extra = []
    for page, (stem, x, y, w, h, pin_nodes) in enumerate(sheet_nodes, start=2):
        su = sheet_uuid(stem)
        node = ["sheet", ["at", x, y], ["size", w, h], ["fields_autoplaced", "yes"],
                ["stroke", ["width", 0.1524], ["type", "solid"]], ["fill", ["color", 0, 0, 0, 0.0]], ["uuid", Q(su)],
                ["property", Q("Sheetname"), Q(titles[stem]), ["at", x, round(y - 0.7, 4), 0],
                 ["effects", ["font", ["size", 1.27, 1.27]], ["justify", "left", "bottom"]]],
                ["property", Q("Sheetfile"), Q(f"{stem}.kicad_sch"), ["at", x, round(y + h + 0.6, 4), 0],
                 ["effects", ["font", ["size", 1.27, 1.27]], ["justify", "left", "top"], ["hide", "yes"]]]]  # fmt: skip
        for net, px, py, out in pin_nodes:  # the net's name inside the box, where a sheet entry would be
            sh.note(net, px - 1.27 if out == 0 else px + 1.27, py, "right" if out == 0 else "left")
        node.append(["instances", ["project", Q(NAME), ["path", Q("/" + ROOT_UUID), ["page", Q(str(page))]]]])
        extra.append(node)
    w_tot = col_x["R"] + W + 30
    h_tot = max(yl, yr, mcu_y + mcu_h) + 20
    sh.save(OUT / f"{NAME}.kicad_sch", extra, root=True, w=w_tot, h=h_tot)
    return [(stem, titles[stem], page) for page, (stem, *_rest) in enumerate(sheet_nodes, start=2)], len(fallback)


def _net_key(n):
    m = re.match(r"([A-Z_]+?)(\d+)$", n)
    if m:
        return (m.group(1)[:3], int(m.group(2)), n)
    return (n, 0, n)


# ---- Group pages and the doc masters ---------------------------------------------------------------------


def write_group_pages(layouts, pwr):
    fallback = 0
    for gl in layouts:
        su = sheet_uuid(gl.stem)
        sh = Sheet(gl.stem, NAME, f"/{ROOT_UUID}/{su}", f"Darko MP3 Board: {gl.title}")
        sh.text(gl.title, 25.4, 20.32)
        emit_group(sh, gl, 25.4, 33.02, "global_label", pwr, lambda ref: sym_uuid(ref))
        fallback += len(gl.fallback)
        sh.save(OUT / f"{gl.stem}.kicad_sch", w=gl.w + 60, h=gl.h + 60)
    return fallback


def write_master(stem, title, layouts, port_kind):
    """All groups on one page, each in a dashed box (documentation copy)."""
    file_uuid = str(uuid.uuid5(uuid.NAMESPACE_URL, f"darko-mp3/altium/{stem}"))
    sh = Sheet(stem, stem, "/" + file_uuid, f"Darko MP3 Board: {title}")
    sh.text(title, 25.4, 20.32)
    blocks = [(gl.w + 10.16, gl.h + 15.24, gl) for gl in layouts]
    pos, (w, h) = flow(blocks, 1000.0, 20.32, 20.32)
    pwr = PwrRefs()
    for x, y, gl in pos:
        bx, by = snap(25.4 + x), snap(38.1 + y)
        sh.text(gl.title, bx, by)
        sh.box(bx - 5.08, by - 5.08, bx + gl.w + 10.16, by + gl.h + 15.24)
        emit_group(sh, gl, bx, snap(by + 10.16), port_kind, pwr,
                   lambda ref, s=stem: str(uuid.uuid5(uuid.NAMESPACE_URL, f"darko-mp3/altium/{s}/sym/{ref}")))  # fmt: skip
    sh.save(OUT / "docs" / f"{stem}.kicad_sch", root=True, w=w + 60, h=h + 70)


# ---- PCB: KiCad 10 -> KiCad 8 syntax ---------------------------------------------------------------------


# KiCad 9+ renumbered the layers (technical layers now sit between 1 and 31). KiCad 8, and Altium's importer, read
# 0..31 as copper, so the layer table has to go back to the KiCad 8 numbers or every mask and silk layer becomes
# a signal layer in Altium.
KICAD8_LAYERS = [
    (0, "F.Cu", "signal", None), (31, "B.Cu", "signal", None), (32, "B.Adhes", "user", "B.Adhesive"),
    (33, "F.Adhes", "user", "F.Adhesive"), (34, "B.Paste", "user", None), (35, "F.Paste", "user", None),
    (36, "B.SilkS", "user", "B.Silkscreen"), (37, "F.SilkS", "user", "F.Silkscreen"), (38, "B.Mask", "user", None),
    (39, "F.Mask", "user", None), (40, "Dwgs.User", "user", "User.Drawings"), (41, "Cmts.User", "user", "User.Comments"),
    (42, "Eco1.User", "user", "User.Eco1"), (43, "Eco2.User", "user", "User.Eco2"), (44, "Edge.Cuts", "user", None),
    (45, "Margin", "user", None), (46, "B.CrtYd", "user", "B.Courtyard"), (47, "F.CrtYd", "user", "F.Courtyard"),
    (48, "B.Fab", "user", None), (49, "F.Fab", "user", None), (50, "User.1", "user", None), (51, "User.2", "user", None),
    (52, "User.3", "user", None), (53, "User.4", "user", None),
]  # fmt: skip


def kicad8_layers(text):
    present = set(re.findall(r'^\t\t\(\d+ "([^"]+)"', text[: text.index("\n\t(setup")], flags=re.M))
    known = {name for _, name, _, _ in KICAD8_LAYERS}
    assert present <= known, f"layers with no KiCad 8 number: {present - known}"
    rows = "".join(
        f'\t\t({n} "{name}" {kind}' + (f' "{alias}"' if alias else "") + ")\n"
        for n, name, kind, alias in KICAD8_LAYERS
        if name in present
    )
    text = re.sub(r"\n\t\(layers\n.*?\n\t\)\n", "\n\t(layers\n" + rows + "\t)\n", text, count=1, flags=re.S)
    # The plot layer masks are in KiCad 10's bit order: reset them to KiCad 8's defaults
    text = re.sub(r"\(layerselection [^)]*\)", "(layerselection 0x00010fc_ffffffff)", text)
    return re.sub(r"\(plot_on_all_layers_selection [^)]*\)", "(plot_on_all_layers_selection 0x0000000_00000000)", text)


def board_outline(text):
    """The Edge.Cuts lines and arcs chained into one closed polygon (arcs as 8 segments each)."""
    import math

    segs = []
    for kind, body in re.findall(r"\n\t\((gr_line|gr_arc)\n(.*?)\n\t\)", text, flags=re.S):
        if '(layer "Edge.Cuts")' not in body:
            continue
        pt = {k: (float(x), float(y)) for k, x, y in re.findall(r"\((start|mid|end) ([-\d.]+) ([-\d.]+)\)", body)}
        if kind == "gr_line":
            segs.append([pt["start"], pt["end"]])
            continue
        (ax, ay), (bx, by), (cx, cy) = pt["start"], pt["mid"], pt["end"]
        d = 2 * (ax * (by - cy) + bx * (cy - ay) + cx * (ay - by))
        ux = ((ax**2 + ay**2) * (by - cy) + (bx**2 + by**2) * (cy - ay) + (cx**2 + cy**2) * (ay - by)) / d
        uy = ((ax**2 + ay**2) * (cx - bx) + (bx**2 + by**2) * (ax - cx) + (cx**2 + cy**2) * (bx - ax)) / d
        r = math.hypot(ax - ux, ay - uy)
        a0, am, a1 = (math.atan2(p[1] - uy, p[0] - ux) for p in (pt["start"], pt["mid"], pt["end"]))
        sweep = (a1 - a0) % (2 * math.pi)
        if (am - a0) % (2 * math.pi) > sweep:  # mid isn't on the counter-clockwise way round: go clockwise
            sweep -= 2 * math.pi
        segs.append([(ux + r * math.cos(a0 + sweep * k / 8), uy + r * math.sin(a0 + sweep * k / 8)) for k in range(9)])
    key = lambda p: (round(p[0], 3), round(p[1], 3))  # noqa: E731
    loop = list(segs.pop(0))
    while segs:
        tail = key(loop[-1])
        for i, s in enumerate(segs):
            if key(s[0]) == tail:
                loop += s[1:]
                break
            if key(s[-1]) == tail:
                loop += s[::-1][1:]
                break
        else:
            raise ValueError("Edge.Cuts outline isn't one closed loop")
        segs.pop(i)
    assert key(loop[0]) == key(loop[-1]), "Edge.Cuts outline isn't closed"
    return loop[:-1]


def zones_to_board_outline(text):
    """GND pours get the board outline (KiCad trims fills to the edge itself; Altium pours the whole outline), and
    the stale KiCad fills are dropped so Altium pours fresh."""
    pts = " ".join(f"(xy {x:.4f} {y:.4f})" for x, y in board_outline(text))

    def fix(m):
        block = m.group(0)
        if "(net_name" not in block:
            return block  # keep-outs keep their own outline
        block = re.sub(r"\n\t\t\(filled_polygon\n.*?\n\t\t\)", "", block, flags=re.S)
        return re.sub(r"(\n\t\t\(polygon\n\t\t\t\(pts\n\t\t\t\t).*?(\n\t\t\t\))", lambda p: p.group(1) + pts + p.group(2),
                      block, count=1, flags=re.S)  # fmt: skip

    return re.sub(r"\n\t\(zone\n.*?\n\t\)", fix, text, flags=re.S)


def write_pcb():
    text = (SRC / f"{NAME}.kicad_pcb").read_text(encoding="utf-8")
    names = sorted({m for m in re.findall(r'\(net "([^"]*)"\)', text)}, key=lambda n: n.lstrip("/"))
    clean = {n: n.lstrip("/") for n in names}
    order = ["GND", "+3V3", "VBUS"] + sorted(set(clean.values()) - {"GND", "+3V3", "VBUS"}, key=_net_key)
    order = [n for n in order if n]
    num = {n: k + 1 for k, n in enumerate(order)}
    num[""] = 0
    text = re.sub(r"\(version \d+\)", "(version 20240108)", text, count=1)
    text = re.sub(r'\(generator_version "[^"]*"\)', '(generator_version "8.0")', text, count=1)

    # Zones carry (net N) (net_name "X"); pads (net N "X"); tracks and vias (net N)
    def zone_fix(m):
        block = m.group(0)
        return re.sub(r'\(net "([^"]*)"\)', lambda n: f'(net {num[clean[n.group(1)]]})\n\t\t(net_name "{clean[n.group(1)]}")',
                      block, count=1)  # fmt: skip

    text = re.sub(r"\n\t\(zone\n.*?\n\t\)", zone_fix, text, flags=re.S)
    text = re.sub(r"(\n\t\((?:segment|via|arc)\n(?:\t\t.*\n)*?\t\t)\(net \"([^\"]*)\"\)",
                  lambda m: f"{m.group(1)}(net {num[clean[m.group(2)]]})", text)  # fmt: skip
    text = re.sub(r'\(net "([^"]*)"\)', lambda m: f'(net {num[clean[m.group(1)]]} "{clean[m.group(1)]}")', text)
    table = '\t(net 0 "")\n' + "".join(f'\t(net {num[n]} "{n}")\n' for n in order)
    first_fp = text.index("\n\t(footprint ")
    text = text[: first_fp + 1] + table + text[first_fp + 1 :]
    # Footprints link to symbols on the group sheets
    sheet_of = {ref: stem for _, stem, clusters in GROUPS for c in clusters for ref in c}
    by_uuid = {sym_uuid(ref): ref for ref in P.PARTS}

    def path_fix(m):
        ref = by_uuid.get(m.group(1))
        if not ref:
            return m.group(0)
        return f'(path "/{sheet_uuid(sheet_of[ref])}/{m.group(1)}")'

    text = re.sub(r'\(path "/([0-9a-f-]{36})"\)', path_fix, text)
    text = kicad8_layers(text)
    text = zones_to_board_outline(text)
    (OUT / f"{NAME}.kicad_pcb").write_text(text, encoding="utf-8")
    return len(order)


def write_project(pages):
    data = json.loads((SRC / f"{NAME}.kicad_pro").read_text(encoding="utf-8"))
    data["sheets"] = [[ROOT_UUID, "Root"]] + [[sheet_uuid(stem), title] for stem, title, _ in pages]
    for pat in data.get("net_settings", {}).get("netclass_patterns") or []:
        pat["pattern"] = pat["pattern"].lstrip("/")  # the PCB's net names have no "/" prefix any more
    data.setdefault("meta", {})["filename"] = f"{NAME}.kicad_pro"
    (OUT / f"{NAME}.kicad_pro").write_text(json.dumps(data, indent=2), encoding="utf-8")


# ---- Checks ----------------------------------------------------------------------------------------------


def netlist(sch):
    out = OUT / ".check" / (sch.stem + ".xml")
    out.parent.mkdir(exist_ok=True)
    subprocess.run([str(KICAD_CLI), "sch", "export", "netlist", "--format", "kicadxml", "-o", str(out), str(sch)],
                   check=True, capture_output=True)  # fmt: skip
    groups = []
    for net in ET.parse(out).getroot().iter("net"):
        nodes = frozenset((n.get("ref"), n.get("pin")) for n in net.iter("node") if not n.get("ref").startswith("#"))
        if nodes:
            groups.append((net.get("name"), nodes))
    return groups


def check_netlist(sch):
    want = {frozenset((r, p) for r, p in pads): net for net, pads in P.nets().items()}
    got = netlist(sch)
    problems = []
    seen = set()
    for name, nodes in got:
        if len(nodes) < 2 and name.startswith("unconnected"):
            continue
        if nodes in want:
            seen.add(nodes)
            if name.split("/")[-1] != want[nodes]:
                problems.append(f"net {want[nodes]} is named {name}")
        elif len(nodes) > 1:
            problems.append(f"unexpected net {name}: {sorted(nodes)[:6]}")
    for nodes, net in want.items():
        if nodes not in seen:
            problems.append(f"net {net} not matched")
    return problems


def check_pcb():
    rpt = OUT / ".check" / "drc.json"
    subprocess.run([str(KICAD_CLI), "pcb", "drc", "--refill-zones", "--schematic-parity", "--format", "json", "-o", str(rpt),
                    str(OUT / f"{NAME}.kicad_pcb")], capture_output=True)  # fmt: skip
    d = json.loads(rpt.read_text(encoding="utf-8"))
    # Net names differ only by KiCad's sheet path ("/Power/CC1" vs "CC1"), the PCB has no Friendly Name field,
    # and unused pads have no net: none of that matters to Altium
    parity = []
    for item in d.get("schematic_parity", []):
        desc = item.get("description", "")
        if item.get("type") == "footprint_symbol_field_mismatch":
            continue
        m = re.match(r"Pad net \((.*)\) doesn't match net given by schematic \((.*)\)", desc)
        if m and m.group(2).split("/")[-1] == m.group(1):
            continue
        if desc.startswith("Pad missing net given by schematic (unconnected-"):
            continue
        parity.append(item)
    # Zone fills don't survive the KiCad 8 rewrite (Altium repours polygons anyway); the rest must match rev A
    known = {"silk_over_copper", "silk_overlap", "silk_edge_clearance", "lib_footprint_mismatch"}
    violations = [v for v in d.get("violations", []) if v["type"] not in known
                  and not any("Zone" in i.get("description", "") for i in v.get("items", []))]  # fmt: skip
    return len(d.get("unconnected_items", [])), parity, violations


def main():
    all_nets = P.nets()
    refs = [r for _, _, cl in GROUPS for c in cl for r in c]
    assert sorted(refs) == sorted(P.PARTS), set(P.PARTS) ^ set(refs)
    assert set(FRIENDLY) == set(P.PARTS), set(FRIENDLY) ^ set(P.PARTS)
    OUT.mkdir(parents=True, exist_ok=True)
    wired = [GroupLayout(t, s, c, "wired", all_nets) for t, s, c in GROUPS]
    labelled = [GroupLayout(t, s, c, "labels", all_nets) for t, s, c in GROUPS]
    pages, fb_c = write_master_c(wired, all_nets)
    fb = write_group_pages(wired, PwrRefs())
    write_master("Master_A", "Master A: all groups, wired inside each group, net labels between groups", wired, "label")
    write_master("Master_B", "Master B: all groups, a net label on every pin", labelled, "label")
    n_nets = write_pcb()
    write_project(pages)
    print(
        f"wrote {OUT.relative_to(ROOT)}: Master C + {len(wired)} group pages, Masters A and B, PCB with {n_nets} nets"
    )
    if fb or fb_c:
        print(f"note: {fb + fb_c} connections fell back to net labels (router found no path)")
    if not KICAD_CLI.exists():
        print("kicad-cli not found: skipped the netlist and PCB checks")
        return 0
    bad = 0
    for sch in (OUT / f"{NAME}.kicad_sch", OUT / "docs" / "Master_A.kicad_sch", OUT / "docs" / "Master_B.kicad_sch"):
        problems = check_netlist(sch)
        print(f"{sch.relative_to(OUT)}: {'netlist matches pcb_design' if not problems else 'NETLIST PROBLEMS'}")
        for p in problems[:20]:
            print("   ", p)
        bad += bool(problems)
    unconnected, parity, violations = check_pcb()
    print(f"{NAME}.kicad_pcb: {unconnected} unconnected, {len(parity)} schematic parity issues, "
          f"{len(violations)} new DRC violations (zone fills excluded)")  # fmt: skip
    for item in (parity + violations)[:20]:
        print("   ", item.get("description"), [i.get("description") for i in item.get("items", [])])
    return 1 if bad or unconnected or parity or violations else 0


if __name__ == "__main__":
    sys.exit(main())
