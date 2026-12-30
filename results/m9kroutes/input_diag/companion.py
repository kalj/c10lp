#!/usr/bin/env python3
"""#106 input side, step 3 (H1 general): for each oversized (3+) input code with >= 10 uses, the companion hops (in >= 95%
of its uses, besides itself); per code cell the best companion rate: the cell's rate in same-site builds where the
companion is used and the hop is not (>= 5 such builds).  A cell with a companion rate >= 90% travels with that companion.
Residual code = the cells without such a companion (and not layout/port cells from attrib2).  Local; names and counts only."""
import json, gzip, pickle, re, collections
W = "/home/kalle/claude-c10lp-workdir"
X = pickle.load(open(W + "/m9kin/index.pkl", "rb")); B = X["builds"]
a2 = json.load(open(W + "/m9kin/attrib2.json"))
bysite = collections.defaultdict(list); use = collections.defaultdict(list)
for i, b in enumerate(B):
    bysite[b["site"]].append(i)
    for h in b["hops"]: use[h].append(i)
def bit(i, c):
    b = B[i]; o = (c[0] - b["f0"]) * 255 + c[1]
    return 1 if 0 <= o < len(b["win"]) and (int(b["win"][o]) >> c[2]) & 1 else 0
def kindof(h): return "->".join(re.sub(r"_X\d+_Y\d+_N\d+_I\d+", "", x) for x in h.split("->"))
def laycell(c): return c["layout"] is not None and c["n layout"] >= 5 and c["layout"] >= 0.9
out = {}; resid = collections.Counter(); ckind = collections.Counter()
for h, e in a2.items():
    if len(e["cells"]) < 3: continue
    idx = use[h]; same = bysite[e["site"]]
    cnt = collections.Counter(g for i in idx for g in B[i]["hops"] if g != h)
    comp = [g for g, n in cnt.items() if n >= 0.95 * len(idx)]
    cells = []
    for c in e["cells"]:
        best = (None, 0.0, 0)
        for g in comp:
            ix = [i for i in same if g in B[i]["hops"] and h not in B[i]["hops"]]
            if len(ix) < 5: continue
            r = sum(bit(i, c["cell"]) for i in ix) / len(ix)
            if r > best[1]: best = (g, r, len(ix))
        cells.append({"cell": c["cell"], "layout/port": laycell(c), "companion": best[0], "companion rate": best[1], "n": best[2]})
        if best[1] >= 0.9: ckind[(kindof(h), kindof(best[0]))] += 1
    own = [c for c in cells if not c["layout/port"] and c["companion rate"] < 0.9]
    out[h] = {"uses": len(idx), "companions": len(comp), "cells": cells, "residual": [c["cell"] for c in own]}
    resid[(kindof(h), min(len(own), 4))] += 1
print("3+ codes: residual size after layout/port and companion cells (4 = 4+):"); [print("  ", k, n) for k, n in sorted(resid.items())]
print("companion kinds explaining a cell (code kind, companion kind):"); [print("  ", n, k) for k, n in ckind.most_common(12)]
nocomp = sum(1 for e in out.values() if e["companions"] == 0); print("3+ codes with no companion hop at all:", nocomp, "of", len(out))
json.dump(out, open(W + "/m9kin/companion.json", "w"))
