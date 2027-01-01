#!/usr/bin/env python3
"""m116-run/drvcheck.py (kinds dsp, m9k: output selects; dsptap, m9ktap: taps R4/C4 -> the block's own LOCAL_INTERCONNECT line)
 (#116, Tycho 1 Jan): for every dsp_drv.json hop (multiplier output DSP_BUFFER k -> R4/C4) and
every m9k_drv.json hop (ROM data M4K_BUFFER k -> R4/C4): over the corpus builds that use it, the cells set in EVERY use
and clear in every build of the same class (column, y mod 4) where the destination is undriven (no route into it);
window: the block column and its LAB neighbours.  Hops whose table code lacks such a cell are listed, with the rule of
the table's learner that would have dropped it (set in all builds = "common"; set in >= half of the other builds).
Report only.
  drvcheck.py dsp|m9k WORKTREE OUT.json"""
import json, os, re, sys, glob, collections
import numpy as np
kind, WT, OUTF = sys.argv[1], sys.argv[2], sys.argv[3]
os.chdir(WT); sys.path[:0] = [os.path.join(WT, d) for d in ("lib", "flow", "mapping")]
import basegen as B, lutpos, routemap as R, routegraph as G
N = re.compile(r"(\w+?)_X(\d+)_Y(\d+)_N0_I(\d+)$")
anc = {y: l0 for (_x, y), _f, l0 in B.labs()}
base = np.unpackbits(np.frombuffer(open("out/lo_quartus_0000.rbf", "rb").read()[32:], np.uint8), bitorder="little")
if kind == "dsp":
    pat, head, tab = "c10_016__mulx-*.rcfroutes.json", "DSP_BUFFER", json.load(open("out/dsp_drv.json"))
    F0 = lambda sx: R._col_frame(sx + 1) - 28
    tabrel = lambda sx, code: {(f, r) for f, r in code}
    FW = (-45, 45)
elif kind == "dsptap":
    pat, head, tab = "c10_016__mulx-*.rcfroutes.json", None, json.load(open("out/dsp_taps.json"))["taps"]
    F0 = lambda sx: R._col_frame(sx + 1) - 28
    tabrel = lambda sx, code: {(f, r) for f, r in code}
    FW = (-45, 45)
elif kind == "m9ktap":
    pat, head, tab = "c10_016__romx*-*.rcfroutes.json", None, json.load(open("out/m9k_taps.json"))["taps"]
    F0 = lambda sx: R._col_frame(sx + 1) - 300
    tabrel = lambda sx, code: {(f, r) for f, r in code}
    FW = (-45, 45)
else:
    pat, head, tab = "c10_016__romx*-*.rcfroutes.json", "M4K_BUFFER", json.load(open("out/m9k_drv.json"))
    F0 = lambda sx: R._col_frame(sx - 1)                          # the west LAB column's f0 ("W")
    tabrel = lambda sx, code: {(((R._col_frame(sx + 1) - 300 - F0(sx)) if reg == "M" else 0) + f, r) for reg, f, r in code}
    FW = (-15, 60)
RW = (-130, 40)
files = sorted(glob.glob("out/builds/" + pat) + glob.glob("out/" + pat))
data = []
for f in files:
    name = os.path.basename(f)[:-len(".rcfroutes.json")]
    rb = [p for p in (f"out/builds/{name}.rbf", f"out/{name}.rbf") if os.path.exists(p)]
    if not rb: continue
    sx, sy = map(int, re.search(r"-X(\d+)_Y(\d+)-", name).groups())
    bb = np.unpackbits(np.frombuffer(open(rb[0], "rb").read()[32:], np.uint8), bitorder="little")
    rel = set(); f0 = F0(sx); l0 = anc[sy]
    for i in np.nonzero(bb != base)[0]:
        byte, bt = divmod(int(i), 8); fr, by = divmod(byte, 255)
        if fr < 37 or by >= 253 or not bb[i]: continue
        r_ = (fr - f0, by + lutpos.PLANE_START[bt] - l0)
        if FW[0] <= r_[0] <= FW[1] and RW[0] <= r_[1] <= RW[1]: rel.add(r_)
    outs, wires = set(), set()
    for bl in json.load(open(f))["nets"].values():
        for b in bl:
            p = b["path"]; wires.update(p[1:])
            if head is None:                                   # a tap: the last hop into the block's own LI line
                if len(p) > 1 and p[-1].startswith(f"LOCAL_INTERCONNECT_X{sx}_Y{sy}_") and N.match(p[-2]) and N.match(p[-2])[1] in ("R4", "C4"):
                    mu = N.match(p[-2]); outs.add((int(p[-1].rsplit("_I", 1)[1]), mu[1], int(mu[4]), int(mu[2]) - sx, int(mu[3]) - sy))
            elif len(p) > 1 and p[0].startswith(head):
                mv = N.match(p[1])
                if mv: outs.add((int(p[0].rsplit("_I", 1)[1]), mv[1], int(mv[4]), int(mv[2]) - sx, int(mv[3]) - sy))
    data.append((name, sx, sy, rel, outs, wires))
print(len(data), "builds", flush=True)
common = set.intersection(*(d[3] for d in data))
freq = collections.Counter(c for d in data for c in d[3])
uses = collections.defaultdict(list)
for i, (name, sx, sy, rel, outs, wires) in enumerate(data):
    for o in outs: uses[(sx, sy % 4) + o].append(i)
res = {}; nmiss = 0
for key, us in sorted(uses.items()):
    sx, ph, k, t, idx, dx, dy = key
    ks = "|".join(map(str, key))
    com = set.intersection(*(data[i][3] for i in us)) - common if len(us) >= 1 else set()
    und = [i for i, d in enumerate(data) if d[1] == sx and d[2] % 4 == ph and (f"LOCAL_INTERCONNECT_X{d[1]}_Y{d[2]}_N0_I{k}" if head is None else f"{t}_X{d[1] + dx}_Y{d[2] + dy}_N0_I{idx}") not in d[5]]
    dual = {c: sum(c in data[i][3] for i in und) for c in com}
    req = sorted(c for c in com if dual[c] == 0)
    code = tabrel(sx, tab[ks]) if ks in tab else None
    e = {"uses": len(us), "undriven builds K": len(und), "set in every use and clear when undriven": [list(c) for c in req],
         "set in every use, with undriven count k": {f"{c[0]},{c[1]}": dual[c] for c in sorted(com)},
         "table code": sorted(map(list, code)) if code is not None else None}
    if code is not None:
        miss = [c for c in req if c not in code]
        e["table code cells not set in every use"] = [list(c) for c in code if c not in com and c not in common]
        e["missing from the table"] = [{"cell": list(c), "share of the other builds set": round((freq[c] - len(us)) / max(len(data) - len(us), 1), 3),
                                        "learner rule that drops it": ">= half of the other builds" if (freq[c] - len(us)) / max(len(data) - len(us), 1) >= 0.5 else "none (kept 1-2 cells only?)"} for c in miss]
        nmiss += bool(miss) and len(us) >= 3
    res[ks] = e
summ = {"builds": len(data), "hop keys used": len(uses), "in the table": sum(k in tab for k in res),
        "table keys with a missing cell (>= 3 uses)": nmiss, "cells set in all builds (common, not checked)": len(common)}
print(summ)
json.dump({"_what": __doc__, "summary": summ, "hops": res}, open(OUTF, "w"), indent=0)
