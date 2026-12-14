"""Build the KiCad PCB (and schematic) from software/tools/pcb_design.py and software/tools/board_layout.py.

Run with KiCad's Python (it has the pcbnew module):
    "%LOCALAPPDATA%\\Programs\\KiCad\\10.0\\bin\\python.exe" software/tools/make_pcb.py [--route] [--fab]

Steps:
  place   outline, footprints at their board_layout.py positions, nets, net classes, GND pours, antenna keep-out
  --route export Specctra DSN, autoroute with Freerouting, import the session, refill the pours
  --fab   DRC, Gerbers, drill, JLCPCB BOM and pick-and-place, renders for review
Output: hardware/pcb/
"""

import argparse
import math
import os
import shutil
import subprocess
import sys
import uuid
from pathlib import Path

import pcbnew

sys.path.insert(0, str(Path(__file__).resolve().parent))
import board_layout as L  # noqa: E402
import pcb_design as P  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "hardware" / "pcb" / "kicad"  # frozen rev A generator; Altium is the master copy
NAME = "darko_mp3"
KICAD = Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "KiCad" / "10.0"
FP_DIR = KICAD / "share" / "kicad" / "footprints"
CLI = KICAD / "bin" / "kicad-cli.exe"
FREEROUTING = Path.home() / "tools" / "freerouting" / "freerouting-2.6.0.jar"
JAVA = Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Eclipse Adoptium"

OX, OY = 50.0, 50.0  # board origin on the KiCad page (mm)

# Fab rules (JLCPCB standard 2-layer, with margin)
CLEARANCE = 0.2
TRACK = 0.25
VIA_D, VIA_DRILL = 0.6, 0.3
POWER_NETS = {"VBUS": 0.8, "GND": 0.5, "+3V3": 0.5, "SPKL+": 0.6, "SPKL-": 0.6, "SPKR+": 0.6, "SPKR-": 0.6}
EDGE = {"J1": "left", "J2": "left", "J3": "top", "J4": "top", "J5": "top", "J6": "top"}
EDGE_BY_COURTYARD = {"J2"}  # the fab outline includes the inserted card


def mm(v):
    return pcbnew.FromMM(v)


def kpt(x, y):
    """Board mm (origin bottom-left, +y up) -> KiCad VECTOR2I."""
    return pcbnew.VECTOR2I(mm(OX + x), mm(OY + L.HEIGHT - y))


def bbox(fp, layer):
    xs, ys = [], []
    for g in fp.GraphicalItems():
        if g.GetLayer() == layer:
            b = g.GetBoundingBox()
            xs += [b.GetLeft(), b.GetRight()]
            ys += [b.GetTop(), b.GetBottom()]
    if not xs:
        return None
    return min(xs), min(ys), max(xs), max(ys)


def body_box(fp, ref):
    layer = pcbnew.F_CrtYd if ref in EDGE_BY_COURTYARD else pcbnew.F_Fab
    return bbox(fp, layer) or bbox(fp, pcbnew.F_CrtYd)


# ---- Board ---------------------------------------------------------------------------------------


def outline(board):
    """Edge.Cuts: the notched outline with R=FILLET on every corner."""
    pts = L.outline()
    r = L.FILLET
    n = len(pts)
    segs = []
    for i in range(n):
        p0, p, p1 = pts[i - 1], pts[i], pts[(i + 1) % n]
        d1 = ((p[0] - p0[0]) / math.dist(p0, p), (p[1] - p0[1]) / math.dist(p0, p))
        d2 = ((p1[0] - p[0]) / math.dist(p, p1), (p1[1] - p[1]) / math.dist(p, p1))
        a = (p[0] - d1[0] * r, p[1] - d1[1] * r)
        b = (p[0] + d2[0] * r, p[1] + d2[1] * r)
        c = (p[0] + (d2[0] - d1[0]) * r, p[1] + (d2[1] - d1[1]) * r)
        k = math.dist(c, p)
        m = (c[0] + (p[0] - c[0]) / k * r, c[1] + (p[1] - c[1]) / k * r)
        segs.append((a, m, b))
    for i in range(n):
        a, m, b = segs[i]
        arc = pcbnew.PCB_SHAPE(board, pcbnew.SHAPE_T_ARC)
        arc.SetArcGeometry(kpt(*a), kpt(*m), kpt(*b))
        arc.SetLayer(pcbnew.Edge_Cuts)
        arc.SetWidth(mm(0.05))
        board.Add(arc)
        line = pcbnew.PCB_SHAPE(board, pcbnew.SHAPE_T_SEGMENT)
        line.SetStart(kpt(*b))
        line.SetEnd(kpt(*segs[(i + 1) % n][0]))
        line.SetLayer(pcbnew.Edge_Cuts)
        line.SetWidth(mm(0.05))
        board.Add(line)


def rules(board):
    ds = board.GetDesignSettings()
    ds.SetCopperLayerCount(2)
    ds.m_MinClearance = mm(0.15)
    ds.m_TrackMinWidth = mm(0.15)
    ds.m_ViasMinSize = mm(0.5)
    ds.m_MinThroughDrill = mm(0.2)  # the module's thermal vias; JLCPCB drills 0.2 mm
    ds.m_HoleClearance = mm(0.15)  # USB-C footprint: shell pads sit close to the locating holes
    ds.m_CopperEdgeClearance = mm(0.3)
    ns = ds.m_NetSettings
    default = ns.GetDefaultNetclass()
    default.SetClearance(mm(CLEARANCE))
    default.SetTrackWidth(mm(TRACK))
    default.SetViaDiameter(mm(VIA_D))
    default.SetViaDrill(mm(VIA_DRILL))
    for width in sorted(set(POWER_NETS.values())):
        nc = pcbnew.NETCLASS(f"W{int(width * 100)}")
        nc.SetClearance(mm(CLEARANCE))
        nc.SetTrackWidth(mm(width))
        nc.SetViaDiameter(mm(0.8))
        nc.SetViaDrill(mm(0.4))
        ns.SetNetclass(nc.GetName(), nc)
    for net, width in POWER_NETS.items():
        ns.SetNetclassPatternAssignment("/" + net, f"W{int(width * 100)}")


def place(board, sym_uuid):
    nets = {}
    for name in sorted(P.nets()):
        ni = pcbnew.NETINFO_ITEM(board, "/" + name)  # the schematic's local labels give "/NAME"
        board.Add(ni)
        nets[name] = ni
    for p in P.PARTS.values():
        lib, name = p.footprint.split(":")
        fp = pcbnew.FootprintLoad(str(FP_DIR / f"{lib}.pretty"), name)
        if fp is None:
            raise SystemExit(f"footprint not found: {p.footprint}")
        fp.SetReference(p.ref)
        fp.SetValue(p.value)
        fp.SetFPIDAsString(p.footprint)
        fp.SetOrientationDegrees(p.rot)
        fp.SetPosition(pcbnew.VECTOR2I(0, 0))
        board.Add(fp)
        x0, y0, x1, y1 = body_box(fp, p.ref)
        tx, ty = kpt(p.x, p.y).x, kpt(p.x, p.y).y
        cx, cy = (x0 + x1) // 2, (y0 + y1) // 2
        dx, dy = tx - cx, ty - cy
        edge = EDGE.get(p.ref)
        if edge:
            c = next(c for c in L.CONNECTORS if c.ref == p.ref)
            if edge == "left":
                dx, dy = mm(OX) - x0, kpt(0, c.center).y - cy
            else:
                dx, dy = kpt(c.center, 0).x - cx, mm(OY) - y0
        fp.SetPosition(pcbnew.VECTOR2I(dx, dy))
        fp.SetPath(pcbnew.KIID_PATH(f"/{sym_uuid[p.ref]}"))
        for pad in fp.Pads():
            net = p.pins.get(pad.GetNumber())
            if net:
                pad.SetNet(nets[net])
        for prop, val in (("MPN", p.mpn), ("LCSC", p.lcsc)):
            if val:
                fp.SetField(prop, val)
                fp.GetField(prop).SetVisible(False)
        fp.Reference().SetTextSize(pcbnew.VECTOR2I(mm(0.8), mm(0.8)))
        fp.Reference().SetTextThickness(mm(0.12))
    return nets


def zone_rect(board, layer_set, x0, y0, x1, y1, net=None, keepout=False, name=""):
    z = pcbnew.ZONE(board)
    z.SetLayerSet(layer_set)
    poly = z.Outline()
    poly.NewOutline()
    for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
        poly.Append(kpt(x, y).x, kpt(x, y).y)
    if keepout:
        z.SetIsRuleArea(True)
        z.SetDoNotAllowTracks(True)
        z.SetDoNotAllowVias(True)
        z.SetDoNotAllowZoneFills(True)
        z.SetDoNotAllowPads(False)
        z.SetDoNotAllowFootprints(False)
    else:
        z.SetNet(net)
        z.SetLocalClearance(mm(0.3))
        z.SetMinThickness(mm(0.25))
        z.SetThermalReliefGap(mm(0.3))
        z.SetThermalReliefSpokeWidth(mm(0.4))
        z.SetPadConnection(pcbnew.ZONE_CONNECTION_THT_THERMAL)  # SMD pads solid, through-hole pads relieved
        z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
    if name:
        z.SetZoneName(name)
    board.Add(z)
    return z


def pours(board, nets):
    both = pcbnew.LSET()
    both.AddLayer(pcbnew.F_Cu)
    both.AddLayer(pcbnew.B_Cu)
    a = L.ANTENNA
    zone_rect(board, both, a.x0 - 1.0, a.y0, a.x1 + 1.0, L.HEIGHT + 1, keepout=True, name="antenna keep-out")
    for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
        ls = pcbnew.LSET()
        ls.AddLayer(layer)
        zone_rect(board, ls, -1, -1, L.WIDTH + 1, L.HEIGHT + 1, net=nets["GND"], name="GND")


def trim_module_keepout(board):
    """The ESP32 footprint's antenna keep-out reaches 15 mm either side of the antenna (Espressif's
    recommendation). J5's jack sits about 5 mm from the antenna, inside it: the firmware uses no radio,
    so the keep-out is trimmed to stop at J5 (no tracks, vias or pours closer). Review if Wi-Fi/BLE is added."""
    j5 = next(c for c in L.CONNECTORS if c.ref == "J5")
    x_max = j5.center - 5.9  # just left of J5's courtyard
    u1 = board.FindFootprintByReference("U1")
    # Courtyard: the module body (the footprint's own one also takes in the 15 mm keep-out)
    for g in list(u1.GraphicalItems()):
        if g.GetLayer() == pcbnew.F_CrtYd:
            u1.Remove(g)
    x0, y0, x1, y1 = bbox(u1, pcbnew.F_Fab)
    pad = mm(0.25)
    rect = pcbnew.PCB_SHAPE(u1, pcbnew.SHAPE_T_RECT)
    rect.SetStart(pcbnew.VECTOR2I(x0 - pad, y0 - pad))
    rect.SetEnd(pcbnew.VECTOR2I(x1 + pad, y1 + pad))
    rect.SetLayer(pcbnew.F_CrtYd)
    rect.SetWidth(mm(0.05))
    u1.Add(rect)
    for z in u1.Zones():
        bb = z.GetBoundingBox()
        y0, y1 = bb.GetTop(), bb.GetBottom()
        x0 = bb.GetLeft()
        poly = z.Outline()
        poly.RemoveAllContours()
        poly.NewOutline()
        for x, y in ((x0, y0), (mm(OX + x_max), y0), (mm(OX + x_max), y1), (x0, y1)):
            poly.Append(x, y)


def fixup(pcb_path):
    """Apply the naming and pour settings above to an already-routed board (no re-route)."""
    board = pcbnew.LoadBoard(str(pcb_path))
    for name, net in board.GetNetsByName().items():
        name = str(name)
        if name and not name.startswith("/"):
            net.SetNetname("/" + name)
    for z in board.Zones():
        if not z.GetIsRuleArea():
            z.SetPadConnection(pcbnew.ZONE_CONNECTION_THT_THERMAL)
            z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
    board.BuildListOfNets()
    fill(board)
    print(f"dangling track stubs removed: {remove_dangling(board)}")
    fill(board)
    pcbnew.SaveBoard(str(pcb_path), board)


def fill(board):
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())


def build(sym_uuid):
    board = pcbnew.BOARD()
    rules(board)
    outline(board)
    nets = place(board, sym_uuid)
    trim_module_keepout(board)
    pours(board, nets)
    title = board.GetTitleBlock()
    title.SetTitle("Darko MP3 Board")
    title.SetRevision("A")
    title.SetCompany("Darko")
    return board


def write_project(path):
    """The .kicad_pro: design rules and net classes live here (pcbnew's Python can't save it)."""
    import json

    def nc(name, width, via_d, via_drill, prio):
        return {
            "name": name, "clearance": CLEARANCE, "track_width": width, "via_diameter": via_d, "via_drill": via_drill,
            "microvia_diameter": 0.3, "microvia_drill": 0.1, "diff_pair_width": 0.2, "diff_pair_gap": 0.25,
            "diff_pair_via_gap": 0.25, "wire_width": 6, "bus_width": 12, "line_style": 0, "pcb_color": "rgba(0, 0, 0, 0.000)",
            "schematic_color": "rgba(0, 0, 0, 0.000)", "priority": prio,
        }  # fmt: skip

    widths = sorted(set(POWER_NETS.values()))
    classes = [nc("Default", TRACK, VIA_D, VIA_DRILL, 2147483647)]
    classes += [nc(f"W{int(w * 100)}", w, 0.8, 0.4, k) for k, w in enumerate(widths)]
    data = {
        "board": {
            "design_settings": {
                "defaults": {"board_outline_line_width": 0.05, "copper_line_width": 0.2},
                "rules": {
                    "min_clearance": 0.15, "min_track_width": 0.15, "min_via_diameter": 0.5, "min_via_annular_width": 0.1,
                    "min_through_hole_diameter": 0.2, "min_hole_clearance": 0.15, "min_hole_to_hole": 0.25,
                    "min_copper_edge_clearance": 0.3, "min_resolved_spokes": 1, "solder_mask_to_copper_clearance": 0.0,
                    "min_silk_clearance": 0.0, "min_text_height": 0.6, "min_text_thickness": 0.1,
                },
                "track_widths": [0.0] + [TRACK] + widths,
                "via_dimensions": [{"diameter": 0.0, "drill": 0.0}, {"diameter": VIA_D, "drill": VIA_DRILL}],
            },
        },
        "net_settings": {
            "classes": classes,
            "meta": {"version": 4},
            "netclass_patterns": [{"netclass": f"W{int(w * 100)}", "pattern": "/" + n} for n, w in POWER_NETS.items()],
        },
        "meta": {"filename": path.name, "version": 3},
        "schematic": {"legacy_lib_dir": "", "legacy_lib_list": []},
        "sheets": [[str(uuid.uuid5(uuid.NAMESPACE_URL, "darko-mp3/root")), "Root"]],
    }  # fmt: skip
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")


def pre_route_ties(board):
    """MAX98357A: short F.Cu traces from the GND pins (3, 11, 15) into the exposed pad (17), which reaches
    the bottom GND pour through the footprint's thermal vias."""
    for ref in ("U2", "U5"):
        fp = board.FindFootprintByReference(ref)
        pads = {p.GetNumber(): p for p in fp.Pads()}
        ep = pads["17"]
        c = ep.GetPosition()
        for num in ("3", "11", "15"):
            a = pads[num].GetPosition()
            # run straight in, perpendicular to the pad row, to just inside the EP
            if abs(a.x - c.x) > abs(a.y - c.y):
                end = pcbnew.VECTOR2I(c.x + (mm(0.3) if a.x > c.x else -mm(0.3)), a.y)
            else:
                end = pcbnew.VECTOR2I(a.x, c.y + (mm(0.3) if a.y > c.y else -mm(0.3)))
            t = pcbnew.PCB_TRACK(board)
            t.SetStart(a)
            t.SetEnd(end)
            t.SetWidth(mm(0.2))
            t.SetLayer(pcbnew.F_Cu)
            t.SetNet(ep.GetNet())
            board.Add(t)
    # PCM5102A FMT (pin 16) must sit at GND (I2S format): straight out from the pad to a via
    u6 = board.FindFootprintByReference("U6")
    pad = next(p for p in u6.Pads() if p.GetNumber() == "16")
    a = pad.GetPosition()
    c = u6.GetPosition()
    out = 1 if a.y > c.y else -1
    via_at = pcbnew.VECTOR2I(a.x, a.y + out * mm(1.6))
    v = pcbnew.PCB_VIA(board)
    v.SetPosition(via_at)
    v.SetWidth(mm(0.6))
    v.SetDrill(mm(0.3))
    v.SetNet(pad.GetNet())
    board.Add(v)
    t = pcbnew.PCB_TRACK(board)
    t.SetStart(a)
    t.SetEnd(via_at)
    t.SetWidth(mm(0.25))
    t.SetLayer(pcbnew.F_Cu)
    t.SetNet(pad.GetNet())
    board.Add(t)


def stitch(board, pitch=3.0, margin=1.2):
    """GND stitching vias on a grid wherever there is room: ties the top and bottom pours together."""
    gnd = board.FindNet("/GND")
    r = mm(0.8 / 2)
    clear = mm(CLEARANCE + 0.1)
    keepouts = [z for z in board.Zones() if z.GetIsRuleArea()]
    keepouts += [z for fp in board.GetFootprints() for z in fp.Zones() if z.GetIsRuleArea()]
    courtyards = []
    for fp in board.GetFootprints():
        for layer in (pcbnew.F_CrtYd, pcbnew.B_CrtYd):
            box = bbox(fp, layer)
            if box:
                courtyards.append(box)
    items = []
    for fp in board.GetFootprints():
        items += [
            (p, p.GetNetCode() == gnd.GetNetCode() and p.GetAttribute() == pcbnew.PAD_ATTRIB_SMD) for p in fp.Pads()
        ]
    items += [(t, False) for t in board.GetTracks()]
    outline = pcbnew.SHAPE_POLY_SET()
    board.GetBoardPolygonOutlines(outline, False)
    added = 0
    n_x, n_y = int(L.WIDTH / pitch), int(L.HEIGHT / pitch)
    for i in range(n_x + 1):
        for j in range(n_y + 1):
            x, y = margin + i * (L.WIDTH - 2 * margin) / n_x, margin + j * (L.HEIGHT - 2 * margin) / n_y
            pt = kpt(x, y)
            e = r + mm(0.5)
            if not all(
                outline.Contains(pcbnew.VECTOR2I(pt.x + dx, pt.y + dy)) for dx, dy in ((e, 0), (-e, 0), (0, e), (0, -e))
            ):
                continue
            if any(z.Outline().Contains(pt) for z in keepouts):
                continue
            if any(b[0] - r <= pt.x <= b[2] + r and b[1] - r <= pt.y <= b[3] + r for b in courtyards):
                continue
            ok = True
            for item, _ in items:
                if not ok:
                    break
                for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
                    if item.IsOnLayer(layer) and item.GetEffectiveShape(layer).Collide(pt, r + clear):
                        ok = False
                        break
            if not ok:
                continue
            v = pcbnew.PCB_VIA(board)
            v.SetPosition(pt)
            v.SetWidth(mm(0.8))
            v.SetDrill(mm(0.4))
            v.SetNet(gnd)
            board.Add(v)
            items.append((v, False))
            added += 1
    return added


def remove_dangling(board):
    """Delete track stubs the router left with a free end (repeat until none). An end is attached if it
    touches a pad, a via or another track of the same net on the same layer."""
    removed = 0
    pads = [p for fp in board.GetFootprints() for p in fp.Pads()]
    pours = [z for z in board.Zones() if not z.GetIsRuleArea()]
    tracks = list(board.GetTracks())  # kept in Python: re-querying the board after removals is unreliable
    for _ in range(10):
        stubs = []
        for t in tracks:
            if t.GetClass() != "PCB_TRACK":
                continue
            net, layer = t.GetNetCode(), t.GetLayer()
            for end in (t.GetStart(), t.GetEnd()):
                hit = any(p.GetNetCode() == net and p.IsOnLayer(layer) and p.HitTest(end) for p in pads)
                hit = hit or any(
                    o is not t and o.GetNetCode() == net and o.IsOnLayer(layer) and o.HitTest(end, mm(0.01))
                    for o in tracks
                )
                hit = hit or any(
                    z.GetNetCode() == net and z.IsOnLayer(layer) and z.GetFilledPolysList(layer).Contains(end)
                    for z in pours
                )
                if not hit:
                    stubs.append(t)
                    break
        if not stubs:
            break
        for t in stubs:
            tracks.remove(t)
            board.Delete(t)
        removed += len(stubs)
    return removed


def _via_fits(board, pt, items, keepouts, r, clear):
    if any(z.Outline().Contains(pt) for z in keepouts):
        return False
    for item in items:
        for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
            if (
                item.IsOnLayer(layer)
                and item.GetNetCode() != 0
                and item.GetEffectiveShape(layer).Collide(pt, r + clear)
            ):
                if not (item.GetClass() == "PCB_VIA" and False):
                    return False
    return True


def stitch_islands(board, step=0.4):
    """One GND via in every top-layer pour island that has none, so it reaches the bottom plane."""
    gnd = board.FindNet("/GND")
    r, clear = mm(0.3), mm(CLEARANCE)
    keepouts = [z for z in board.Zones() if z.GetIsRuleArea()]
    keepouts += [z for fp in board.GetFootprints() for z in fp.Zones() if z.GetIsRuleArea()]
    items = [p for fp in board.GetFootprints() for p in fp.Pads() if p.GetNetCode() != gnd.GetNetCode()]
    items += [t for t in board.GetTracks() if t.GetNetCode() != gnd.GetNetCode()]
    vias = [
        t.GetPosition() for t in board.GetTracks() if t.GetClass() == "PCB_VIA" and t.GetNetCode() == gnd.GetNetCode()
    ]
    top = next(z for z in board.Zones() if not z.GetIsRuleArea() and z.IsOnLayer(pcbnew.F_Cu))
    bottom = next(z for z in board.Zones() if not z.GetIsRuleArea() and z.IsOnLayer(pcbnew.B_Cu))
    fpoly, bpoly = top.GetFilledPolysList(pcbnew.F_Cu), bottom.GetFilledPolysList(pcbnew.B_Cu)
    added = 0
    for k in range(fpoly.OutlineCount()):
        island = pcbnew.SHAPE_POLY_SET()
        island.AddOutline(fpoly.Outline(k))
        if any(island.Contains(v) for v in vias):
            continue
        box = fpoly.Outline(k).BBox()
        cx, cy = box.Centre().x, box.Centre().y
        cands = []
        x = box.GetLeft()
        while x <= box.GetRight():
            y = box.GetTop()
            while y <= box.GetBottom():
                cands.append(pcbnew.VECTOR2I(int(x), int(y)))
                y += mm(step)
            x += mm(step)
        cands.sort(key=lambda q: (q.x - cx) ** 2 + (q.y - cy) ** 2)
        for q in cands:
            ring = [pcbnew.VECTOR2I(q.x + dx, q.y + dy) for dx, dy in ((r, 0), (-r, 0), (0, r), (0, -r))]
            if not all(island.Contains(c) and bpoly.Contains(c) for c in ring + [q]):
                continue
            if not _via_fits(board, q, items, keepouts, r, clear):
                continue
            v = pcbnew.PCB_VIA(board)
            v.SetPosition(q)
            v.SetWidth(mm(0.6))
            v.SetDrill(mm(0.3))
            v.SetNet(gnd)
            board.Add(v)
            added += 1
            break
    return added


def tie_floating_pads(board):
    """GND SMD pads with no track, sitting on a pour island with no via: add a via close by and a short
    trace to it, so the pad reaches the ground plane."""
    gnd = board.FindNet("/GND")
    g = gnd.GetNetCode()
    clear = mm(CLEARANCE)
    keepouts = [z for z in board.Zones() if z.GetIsRuleArea()]
    keepouts += [z for fp in board.GetFootprints() for z in fp.Zones() if z.GetIsRuleArea()]
    tracks = list(board.GetTracks())
    gtr = [t for t in tracks if t.GetNetCode() == g]
    vias = [t.GetPosition() for t in gtr if t.GetClass() == "PCB_VIA"]
    others = [p for fp in board.GetFootprints() for p in fp.Pads() if p.GetNetCode() != g]
    others += [t for t in tracks if t.GetNetCode() != g]
    top = next(z for z in board.Zones() if not z.GetIsRuleArea() and z.IsOnLayer(pcbnew.F_Cu))
    islands = top.GetFilledPolysList(pcbnew.F_Cu)
    outline = pcbnew.SHAPE_POLY_SET()
    board.GetBoardPolygonOutlines(outline, False)
    tied, tied_at = [], []
    for fp in board.GetFootprints():
        for pad in fp.Pads():
            if pad.GetNetCode() != g or pad.GetAttribute() != pcbnew.PAD_ATTRIB_SMD or not pad.IsOnLayer(pcbnew.F_Cu):
                continue
            c = pad.GetPosition()
            if any(pad.HitTest(t.GetStart()) or pad.HitTest(t.GetEnd()) or t.HitTest(c) for t in gtr):
                continue
            if any(abs(c.x - q.x) < mm(0.5) and abs(c.y - q.y) < mm(0.5) for q in tied_at):
                continue  # stacked pads (USB-C A1/B12) share one tie
            on_island_with_via = False
            for k in range(islands.OutlineCount()):
                isl = pcbnew.SHAPE_POLY_SET()
                isl.AddOutline(islands.Outline(k))
                if isl.Collide(c, 0) and any(isl.Contains(v) for v in vias):
                    on_island_with_via = True
            if on_island_with_via:
                continue
            done = False
            for dist in (1.0, 1.3, 1.6, 2.0, 2.5, 3.0):
                for ang in range(0, 360, 15):
                    q = pcbnew.VECTOR2I(c.x + int(mm(dist) * math.cos(math.radians(ang))),
                                        c.y + int(mm(dist) * math.sin(math.radians(ang))))  # fmt: skip
                    if not outline.Contains(q) or any(z.Outline().Contains(q) for z in keepouts):
                        continue
                    via_shape = pcbnew.SHAPE_CIRCLE(q, mm(0.3))
                    seg = pcbnew.SHAPE_SEGMENT(c, q, mm(0.25))
                    bad = False
                    for o in others:
                        for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
                            if not o.IsOnLayer(layer):
                                continue
                            s = o.GetEffectiveShape(layer)
                            if s.Collide(via_shape, clear) or (layer == pcbnew.F_Cu and s.Collide(seg, clear)):
                                bad = True
                                break
                        if bad:
                            break
                    if bad:
                        continue
                    v = pcbnew.PCB_VIA(board)
                    v.SetPosition(q)
                    v.SetWidth(mm(0.6))
                    v.SetDrill(mm(0.3))
                    v.SetNet(gnd)
                    board.Add(v)
                    tr = pcbnew.PCB_TRACK(board)
                    tr.SetStart(c)
                    tr.SetEnd(q)
                    tr.SetWidth(mm(0.25))
                    tr.SetLayer(pcbnew.F_Cu)
                    tr.SetNet(gnd)
                    board.Add(tr)
                    others += []
                    vias.append(q)
                    tied.append(f"{fp.GetReference()}:{pad.GetNumber()}")
                    tied_at.append(c)
                    done = True
                    break
                if done:
                    break
            if not done:
                tied.append(f"{fp.GetReference()}:{pad.GetNumber()} (NO ROOM)")
    return tied


def prune_vias(board):
    """Remove stitching vias (unconnected to any track) that don't land in poured GND on both layers."""
    gnd = board.FindNet("/GND").GetNetCode()
    zones = {layer: [z for z in board.Zones() if not z.GetIsRuleArea() and z.IsOnLayer(layer) and z.GetNetCode() == gnd]
             for layer in (pcbnew.F_Cu, pcbnew.B_Cu)}  # fmt: skip
    ends = set()
    for t in board.GetTracks():
        if t.GetClass() == "PCB_TRACK":
            ends.add((t.GetStart().x, t.GetStart().y))
            ends.add((t.GetEnd().x, t.GetEnd().y))
    removed = 0
    for v in [t for t in board.GetTracks() if t.GetClass() == "PCB_VIA" and t.GetNetCode() == gnd]:
        pt = v.GetPosition()
        if (pt.x, pt.y) in ends:
            continue
        on = [any(z.GetFilledPolysList(layer).Contains(pt) for z in zs) for layer, zs in zones.items()]
        if not all(on):
            board.Remove(v)
            removed += 1
    return removed


# ---- Routing -------------------------------------------------------------------------------------


def java():
    for exe in sorted(JAVA.glob("*/bin/java.exe"), reverse=True):
        return str(exe)
    return "java"


def route(board, pcb_path, passes=40, reuse_session=False):
    pre_route_ties(board)
    dsn, ses = OUT / f"{NAME}.dsn", OUT / f"{NAME}.ses"
    if reuse_session:
        return finish_route(board, pcb_path, ses)
    if not pcbnew.ExportSpecctraDSN(board, str(dsn)):
        raise SystemExit("DSN export failed")
    cmd = [java(), "-jar", str(FREEROUTING), "-de", str(dsn), "-do", str(ses), "-mp", str(passes),
           "--gui.enabled=false"]  # fmt: skip
    print("routing:", " ".join(cmd))
    subprocess.run(cmd, check=True, timeout=3600)
    return finish_route(board, pcb_path, ses)


def finish_route(board, pcb_path, ses):
    if not pcbnew.ImportSpecctraSES(board, str(ses)):
        raise SystemExit("SES import failed")
    fill(board)
    print(f"dangling track stubs removed: {remove_dangling(board)}")
    added = stitch(board)
    fill(board)
    print(f"stitching vias: {added} placed, {prune_vias(board)} removed (not on both pours)")
    fill(board)
    print(f"island vias: {stitch_islands(board)}")
    fill(board)
    print(f"floating GND pads tied: {tie_floating_pads(board)}")
    fill(board)
    pcbnew.SaveBoard(str(pcb_path), board)


# ---- Main ----------------------------------------------------------------------------------------


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--route", action="store_true", help="place, then autoroute with Freerouting")
    ap.add_argument("--fab", action="store_true", help="DRC/ERC and fab outputs from the saved (routed) board")
    ap.add_argument("--sch-only", action="store_true", help="only rewrite the schematic")
    ap.add_argument("--fixup", action="store_true", help="rename nets / reset pours on the routed board")
    ap.add_argument("--reimport", action="store_true", help="rebuild and re-import the last routing session")
    args = ap.parse_args()
    problems = P.check()
    if problems:
        raise SystemExit("netlist problems:\n  " + "\n  ".join(problems))
    OUT.mkdir(parents=True, exist_ok=True)
    pcb_path = OUT / f"{NAME}.kicad_pcb"
    sym_uuid = {ref: str(uuid.uuid5(uuid.NAMESPACE_URL, f"darko-mp3/{ref}")) for ref in P.PARTS}
    import make_schematic

    paper = make_schematic.write(OUT / f"{NAME}.kicad_sch", sym_uuid)
    print(f"schematic ({paper}) -> {(OUT / f'{NAME}.kicad_sch').relative_to(ROOT)}")
    write_project(OUT / f"{NAME}.kicad_pro")
    if args.sch_only:
        return
    if args.fixup:
        fixup(pcb_path)
    if not (args.fab or args.fixup) or args.route or args.reimport:
        board = build(sym_uuid)
        fill(board)
        pcbnew.SaveBoard(str(pcb_path), board)
        print(f"placed {len(P.PARTS)} parts, {len(P.nets())} nets -> {pcb_path.relative_to(ROOT)}")
        if args.route or args.reimport:
            route(board, pcb_path, reuse_session=args.reimport)
    if args.fab:
        import make_pcb_fab

        make_pcb_fab.run(pcb_path, KICAD)


if __name__ == "__main__":
    main()
