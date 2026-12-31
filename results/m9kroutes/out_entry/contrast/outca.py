#!/usr/bin/env python3
"""Analysis of the M9K output contrast builds (outc.py).  Per candidate hop h: its candidate cells = the class's
always-set cells (n-1 rule, output entry v3, any rates) at this site, (v2, 31 Dec) plus its surviving cells and its
third-cell list (v1 left those out when they weren't also n-1 cells: 19 cells the hop was out for had no verdict), plus
its two code cells as a control.
Per forced build (honoured, with a bitstream): is h routed in the build's new routes; the state of each cell.
Per cell and side (measure / test, separate builds): with h: set k/n; without h and the destination undriven: set k/n
(builds without h whose destination is driven by another source are counted apart: a shared group cell is set there).
  code cell = set in every build with h and in none without (>= 3 each);
  companion = clear in some build with h, or set in some build without h (seen apart from the hop);
  undecided otherwise.  The test side must give the same verdict ("agrees").
A hop goes in as a 2-cell code when every candidate cell is a companion on both sides and its 2 code cells are code
cells on both sides.   outca.py PLAN.json OUTDIR OUT.json"""
import sys, os, json, gzip, collections
import numpy as np
W = "/home/kalle/claude-c10lp-workdir"; HDR, FB = 32, 255
OE = json.load(gzip.open(W + "/m9kh-run/out_entry_v3.json.gz", "rt"))["hops"]
plan = json.load(open(sys.argv[1])); OUTD = sys.argv[2]; OUTF = os.path.abspath(sys.argv[3])
sys.path.insert(0, W + "/m9kread"); os.environ["C10LP_GOALD"] = "1"; _a = sys.argv; sys.argv = ["x"]; import read1; sys.argv = _a
import m9kpatch
M = read1.M; PL = {7: 0, 6: 251, 5: 502, 4: 753, 3: 1005, 2: 1257, 1: 1509, 0: 1761}
def absc(x, y, r):
    u = r[1] + M._origin(y)
    for pl, st in sorted(PL.items(), key=lambda z: -z[1]):
        if u >= st: return (r[0] + m9kpatch.F[x], u - st, pl)
run = {r["name"]: r for r in json.load(open(os.path.join(OUTD, "run.json"))) if "name" in r}
B = plan["builds"]; cnt = collections.Counter()
st = collections.defaultdict(lambda: collections.defaultdict(lambda: [0, 0, 0, 0, 0, 0]))   # h -> (cell, side) -> [with n, with set, without n, without set]
cells = {}
for h in {b["hop"] for b in B}:
    x, y = int(h.split("_X")[1].split("_")[0]), int(h.split("_Y")[1].split("_")[0])
    p = OE[h]["pooled far test v2"]
    cs = {tuple(absc(x, y, tuple(r["cell"])) or ()): "candidate" for r in p.get("always set (n-1 rule) with rates", [])}
    for r in p.get("surviving cells", []) + p.get("third cell (measurement-only selection, holdout retest)", []):   # (v2, Tycho 31 Dec: the cells
        if r.get("absolute (this site)"): cs[tuple(r["absolute (this site)"])] = "candidate"                    # that kept the hop out)
    for c in OE[h]["class code"]: cs[tuple(c)] = "code cell"
    cells[h] = {c: k for c, k in cs.items() if c}
for i, b in enumerate(B):
    name = f"{b['build']}__{b['kind']}{i}"; r = run.get(name)
    if not r or "error" in r: cnt["error / missing"] += 1; continue
    if not all(r["honoured"]): cnt["not honoured"] += 1; continue
    rj = os.path.join(OUTD, name + ".route.json"); rb = os.path.join(OUTD, name + ".rbf")
    if not (os.path.exists(rj) and os.path.exists(rb)): cnt["no files"] += 1; continue
    d = json.load(open(rj)); h = b["hop"]
    hops = {f"{p[j][0]}->{p[j + 1][0]}" for p in d["paths"].values() for j in range(len(p) - 1)}
    comp_left = sum(1 for c in b["companions"] if c in hops)
    has = h in hops; drv = any(f"->{h.split('->')[1]}" in x for x in hops)
    cnt[(b["kind"], "with hop" if has else "without hop, destination driven by another source" if drv else "without hop, destination undriven")] += 1
    if b["kind"] == "P" and comp_left: cnt[("P", "a companion still routed")] += 1
    a = np.frombuffer(open(rb, "rb").read(), np.uint8)
    for c in cells[h]:
        v = (a[HDR + c[0] * FB + c[1]] >> c[2]) & 1
        s = st[h][(c, b["side"])]
        if has: s[0] += 1; s[1] += int(v)
        elif not drv: s[2] += 1; s[3] += int(v)
        else: s[4] += 1; s[5] += int(v)
def verdict(s):
    wn, ws, on, os_ = s[:4]
    if (wn and ws < wn) or os_: return "companion"
    if wn >= 3 and on >= 3: return "code cell"
    return "undecided"
res = {}; tab = collections.Counter(); hv = collections.Counter()
for h in cells:
    rows = []
    for c, kind in sorted(cells[h].items()):
        m, t = st[h][(c, "measure")], st[h][(c, "test")]
        vm, vt = verdict(m), verdict(t)
        rows.append({"cell": list(c), "kind": kind, "measure (with n, set, undriven n, set, other source n, set)": m, "test": t, "measure verdict": vm, "test verdict": vt, "agrees": vm == vt})
        tab[(kind, vm, vt)] += 1
    cand = [x for x in rows if x["kind"] == "candidate"]; code = [x for x in rows if x["kind"] == "code cell"]
    if all(x["measure verdict"] == x["test verdict"] == "code cell" for x in code) and all(x["measure verdict"] == x["test verdict"] == "companion" for x in cand):
        v = "two-cell code (all candidates companions)"
    elif any(x["measure verdict"] == x["test verdict"] == "code cell" for x in cand): v = "a candidate is a code cell"
    else: v = "undecided"
    hv[v] += 1
    res[h] = {"verdict": v, "cells": rows, "missing output": next(b["missing"] for b in B if b["hop"] == h)}
summary = {"builds": dict((str(k), v) for k, v in cnt.items()), "cells (kind, measure, test)": {", ".join(k): v for k, v in sorted(tab.items())}, "hops": dict(hv)}
print(json.dumps(summary, indent=1))
for h, v in res.items(): print(v["missing output"], h, v["verdict"])
json.dump({"_what": __doc__, "summary": summary, "hops": res}, open(OUTF, "w"), indent=1)
