"""Fabrication outputs for the routed board: DRC/ERC reports, Gerbers + drill (zipped for upload),
JLCPCB-style BOM and pick-and-place (CPL), schematic PDF and board renders for review.

Called by make_pcb.py --fab (KiCad's Python). Output: hardware/pcb/fab/
"""

import csv
import json
import shutil
import subprocess
import zipfile
from pathlib import Path

import pcb_design as P

KICAD = Path(__file__).resolve().parent  # replaced in run()


def cli(*args):
    r = subprocess.run([str(CLI), *args], capture_output=True, text=True)
    if r.returncode != 0:
        raise SystemExit(f"kicad-cli {' '.join(args)} failed:\n{r.stdout}\n{r.stderr}")
    return r.stdout


COSMETIC = {"silk_over_copper", "silk_overlap", "silk_edge_clearance", "lib_footprint_issues", "lib_footprint_mismatch",
            "lib_symbol_issues", "footprint_link_issues", "text_height", "text_thickness"}  # fmt: skip


def drc(pcb, out):
    rpt = out / "drc.json"
    cli("pcb", "drc", "--format", "json", "--severity-all", "--schematic-parity", "-o", str(rpt), str(pcb))
    d = json.loads(rpt.read_text(encoding="utf-8"))
    real = [v for v in d["violations"] if v["type"] not in COSMETIC]
    parity = [
        v
        for v in d.get("schematic_parity", [])
        if v["type"] not in COSMETIC and "unconnected-(" not in v["description"]  # KiCad's name for NC pins
    ]
    return real, d.get("unconnected_items", []), parity


def erc(sch, out):
    rpt = out / "erc.json"
    cli("sch", "erc", "--format", "json", "--severity-error", "-o", str(rpt), str(sch))
    d = json.loads(rpt.read_text(encoding="utf-8"))
    return [v for s in d["sheets"] for v in s["violations"] if v["type"] not in COSMETIC]


def gerbers(pcb, out):
    g = out / "gerbers"
    if g.exists():
        shutil.rmtree(g)
    g.mkdir(parents=True)
    layers = "F.Cu,B.Cu,F.Paste,B.Paste,F.SilkS,B.SilkS,F.Mask,B.Mask,Edge.Cuts"
    cli("pcb", "export", "gerbers", "--layers", layers, "--subtract-soldermask", "--no-x2", "--use-drill-file-origin",
        "-o", str(g), str(pcb))  # fmt: skip
    cli("pcb", "export", "drill", "--format", "excellon", "--drill-origin", "absolute", "--excellon-separate-th",
        "--generate-map", "--map-format", "gerberx2", "-o", str(g) + "/", str(pcb))  # fmt: skip
    zpath = out / "darko_mp3_gerbers.zip"
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(g.iterdir()):
            z.write(f, f.name)
    return zpath


def assembly(pcb, out):
    """JLCPCB BOM (Comment, Designator, Footprint, LCSC Part #) and CPL (Designator, Mid X, Mid Y, Layer, Rotation)."""
    pos = out / "positions.csv"
    cli("pcb", "export", "pos", "--format", "csv", "--units", "mm", "--side", "both", "--use-drill-file-origin",
        "--exclude-dnp", "-o", str(pos), str(pcb))  # fmt: skip
    rows = list(csv.DictReader(pos.open(encoding="utf-8")))
    skip = {r for r in P.PARTS if r.startswith("H")}
    with (out / "cpl_jlcpcb.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["Designator", "Mid X", "Mid Y", "Layer", "Rotation"])
        for r in rows:
            if r["Ref"] in skip:
                continue
            w.writerow([r["Ref"], f"{float(r['PosX']):.3f}mm", f"{float(r['PosY']):.3f}mm",
                        "Top" if r["Side"] == "top" else "Bottom", f"{float(r['Rot']):g}"])  # fmt: skip
    groups = {}
    for p in P.PARTS.values():
        if p.ref in skip or not p.fit:
            continue
        key = (p.value, p.footprint.split(":")[1], p.mpn, p.lcsc)
        groups.setdefault(key, []).append(p.ref)
    with (out / "bom_jlcpcb.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["Comment", "Designator", "Footprint", "LCSC Part #", "Manufacturer Part #", "Qty"])
        for (value, fp, mpn, lcsc), refs in sorted(groups.items(), key=lambda kv: _refkey(kv[1][0])):
            refs.sort(key=_refkey)
            w.writerow([value, ",".join(refs), fp, lcsc, mpn, len(refs)])
    pos.unlink()
    return len(groups)


def _refkey(ref):
    head = ref.rstrip("0123456789")
    return head, int(ref[len(head) :] or 0)


def renders(pcb, sch, out):
    cli("sch", "export", "pdf", "-o", str(out / "darko_mp3_schematic.pdf"), str(sch))
    for side, layers in (("top", "F.Cu,F.SilkS,F.Mask,Edge.Cuts"), ("bottom", "B.Cu,B.SilkS,B.Mask,Edge.Cuts")):
        args = ["pcb", "export", "svg", "--layers", layers, "--mode-single", "--fit-page-to-board",
                "--exclude-drawing-sheet", "-o", str(out / f"board_{side}.svg"), str(pcb)]  # fmt: skip
        if side == "bottom":
            args.insert(-1, "--mirror")
        cli(*args)
    cli("pcb", "export", "pdf", "--layers", "F.Cu,B.Cu,F.SilkS,Edge.Cuts", "--mode-single", "--include-border-title",
        "-o", str(out / "darko_mp3_layout.pdf"), str(pcb))  # fmt: skip
    try:
        cli("pcb", "export", "step", "--subst-models", "--force", "-o", str(out / "darko_mp3_pcba.step"), str(pcb))
    except SystemExit as e:  # 3D models are optional for the order
        print("STEP export skipped:", str(e).splitlines()[0])


def set_origin(pcb_path):
    """Drill/place origin at the board's bottom-left corner, so Gerbers, drill and CPL use board coordinates."""
    import pcbnew

    import board_layout as L
    import make_pcb as M

    board = pcbnew.LoadBoard(str(pcb_path))
    origin = M.kpt(0, 0)
    ds = board.GetDesignSettings()
    if ds.GetAuxOrigin() != origin:
        ds.SetAuxOrigin(origin)
        pcbnew.SaveBoard(str(pcb_path), board)
    return L


def run(pcb_path, kicad, name="darko_mp3"):
    global CLI
    CLI = Path(kicad) / "bin" / "kicad-cli.exe"
    pcb_path = Path(pcb_path)
    sch = pcb_path.with_suffix(".kicad_sch")
    out = pcb_path.parent / "fab"
    out.mkdir(exist_ok=True)
    set_origin(pcb_path)
    problems, unrouted, parity = drc(pcb_path, out)
    errs = erc(sch, out)
    zpath = gerbers(pcb_path, out)
    lines = assembly(pcb_path, out)
    renders(pcb_path, sch, out)
    print(f"DRC: {len(problems)} violations, {len(unrouted)} unrouted, {len(parity)} schematic-parity issues")
    for v in problems[:40]:
        print("  ", v["type"], "::", " | ".join(i["description"][:60] for i in v["items"]))
    for v in parity[:20]:
        print("   parity", v["type"], "::", v["description"][:100])
    print(f"ERC: {len(errs)} errors")
    for v in errs[:20]:
        print("  ", v["type"], "::", " | ".join(i["description"][:60] for i in v["items"]))
    print(f"Gerbers -> {zpath.name}; BOM {lines} lines; CPL; schematic PDF; renders in {out}")
    return problems, unrouted, parity, errs
