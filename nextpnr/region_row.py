# nextpnr --pre-place script: keep every cell in the region C10LP_REGION="x0,y0,x1,y1" (default one LAB row in the
# LAB-clock region X0..12 our clock model covers).  C10LP_CELL_REGIONS names a JSON file {cell: [[x, y], ...]} of
# per-cell sets of LABs that override it (c10lp_netlist.py --io: LUTs fed by input pins may sit only in LABs the pin
# path library reaches from all their pins; nextpnr chooses among them).  A LUT's register follows it.
import json
import os
x0, y0, x1, y1 = map(int, os.environ.get("C10LP_REGION", "1,3,12,3").split(","))
# strict mode (goal C): LE13 and LE15 left out of every region: they have no local feedback onto their LAB's lines
# (none in ~33,000 Quartus corpus builds; each other LE has its own line), so a net inside their LAB can't be routed
# from them over proven hops.  Regions are then bel sets from an empty tile (X0Y29) up.
STRICT = os.environ.get("C10LP_STRICT") == "1"
LES = [n for n in range(16) if not (STRICT and n in (13, 15))]


_BELS = None
# #115, trial, off by default: C10LP_POOR="N:file", file = {"x,y": [LAB input lines that the chip's middle reaches over certified PIPs, ...]}:
# LABs with fewer than N stay empty, unless a cell has no other LAB
_n, _f = (os.environ.get("C10LP_POOR") or ":").split(":", 1)
POOR = {tuple(map(int, k.split(","))) for k, v in json.load(open(_f)).items() if v[0] < int(_n)} if STRICT and _f else set()


def rich(labs):
    return [e for e in labs if (e[0], e[1]) not in POOR] or labs


def add_lab(region, x, y, les=LES):
    # a bel name that doesn't exist aborts nextpnr in C++ (relptr assertion), not with a Python exception: a strict box
    # over a memory / multiplier column (X13, X25, ...) crashed every design of the whole-die run (2026-12-14); so
    # check the names against the device's bels first
    global _BELS
    if _BELS is None:
        _BELS = set(ctx.getBels())
    for n in les:
        if STRICT and (x, y, n) == (10, 10, 0):
            continue    # #99: the baseline's own D5 driver LE; a design using it is refused by the decoder (false refusal)
        for k in ("LUT", "FF"):
            b = f"X{x}Y{y}/LE{n}_{k}"
            if b not in _BELS:
                return                               # not a LAB (memory / multiplier column, the hole)
            ctx.addBelToRegion(region, b)            # bels by name in the Python API


if STRICT:
    ctx.createRectangularRegion("c10lp_region", 0, 29, 0, 29)
    for x in range(x0, x1 + 1):
        for y in range(y0, y1 + 1):
            (x, y) in POOR or add_lab("c10lp_region", x, y)
else:
    ctx.createRectangularRegion("c10lp_region", x0, y0, x1, y1)
per = json.load(open(os.environ["C10LP_CELL_REGIONS"])) if os.environ.get("C10LP_CELL_REGIONS") else {}
# cells that must stay out of some LABs (c10lp_netlist.py "_avoid": registers whose controls differ from the output
# register's): without a set of their own, the global rectangle minus those LABs
avoid = per.pop("_avoid", {"labs": [], "cells": []})
# F1 (#98): carry-chain cells (c10lp_netlist.py "_chain") get all 16 LEs: a chain runs through consecutive LEs, LE13 / LE15
# included, and crosses into the next LAB from LE15
chain = set(per.pop("_chain", []))
ALL_LES = list(range(16))
starts = per.pop("_starts", {})          # #100: {a chain's start: the LEs it may start at}, so that no sum sits at LE13 / LE15
bad = {tuple(l) for l in avoid["labs"]}
two = per.pop("_two", {"cells": [], "weak": {}})         # #96: LEs that need both output buffers, and the LEs without two good ones
weak = {(*map(int, k.split(",")), n) for k, ns in two["weak"].items() for n in ns}
for c in avoid["cells"]:
    if c not in per:
        per[c] = [[x, y] for x in range(x0, x1 + 1) for y in range(y0, y1 + 1) if (x, y) not in bad]
for c in two["cells"]:
    if c in per:
        fit = [[e[0], e[1], n] for e in per[c] for n in ([e[2]] if len(e) == 3 else LES) if (e[0], e[1], n) not in weak]
        per[c] = fit or per[c]
names = {}
for i, (c, labs) in enumerate(sorted(per.items())):
    names[c] = f"c10lp_cell{i}"
    # (no createRegion in the Python API: a one-LAB rectangle, then the other LABs' bels; a region is a bel set).  An
    # entry [x, y, n] is one LE only (the output LE's candidates: LEs whose buffer reaches D5); such a region starts
    # from an empty tile (X0Y29)
    if any(len(e) == 3 for e in labs) or STRICT:
        ctx.createRectangularRegion(names[c], 0, 29, 0, 29)
        rest = labs
    else:
        ctx.createRectangularRegion(names[c], labs[0][0], labs[0][1], labs[0][0], labs[0][1])
        rest = labs[1:]
    for e in rich(rest):
        add_lab(names[c], e[0], e[1], [e[2]] if len(e) == 3 else starts.get(c, ALL_LES if c in chain else LES))
if chain and STRICT:
    ctx.createRectangularRegion("c10lp_chain_region", 0, 29, 0, 29)
    for x in range(x0, x1 + 1):
        for y in range(y0, y1 + 1):
            (x, y) in POOR or add_lab("c10lp_chain_region", x, y, ALL_LES)
if starts and STRICT:
    for les in {tuple(v) for v in starts.values()}:
        r = f"c10lp_start_{les[-1]}"
        ctx.createRectangularRegion(r, 0, 29, 0, 29)
        for x in range(x0, x1 + 1):
            for y in range(y0, y1 + 1):
                (x, y) in POOR or add_lab(r, x, y, les)
if two["cells"]:
    ctx.createRectangularRegion("c10lp_two_region", 0, 29, 0, 29)
    for x in range(x0, x1 + 1):
        for y in range(y0, y1 + 1):
            (x, y) in POOR or add_lab("c10lp_two_region", x, y, [n for n in LES if (x, y, n) not in weak])
for name, cell in ctx.cells:
    if cell.type in ("LUT4", "DFF"):
        own = name[2:] if name.startswith("r_") else name
        dflt = "c10lp_chain_region" if (own in chain and STRICT) else "c10lp_region"
        if own in starts and STRICT:
            dflt = f"c10lp_start_{starts[own][-1]}"
        if own in two["cells"]:
            dflt = "c10lp_two_region"
        ctx.constrainCellToRegion(name, names.get(own, dflt))
