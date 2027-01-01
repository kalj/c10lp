#!/usr/bin/env python3
"""hop69-run/cohops.py (in c10lp-bl6, C10LP_INDEX = main index, C10LP_GOALD=1): Tycho 1 Jan 09:20: hop R4_X11_Y1_N0_I24->R4_X7_Y1_N0_I24
(certified, status 'rule') and bl6's two tied cells (280, 69), (283, 68): over the corpus index, builds with the hop / with each cell,
and which other hops separate the builds where the cells are set from those where the hop is used without them.  Counts and hop names."""
import sys, os, json, collections
sys.path[:0] = ["lib", "flow", "mapping", "nextpnr"]
import classsolve as CS
ix = CS.load_index(lazy=True)
ROW = CS.ROW
H = ("R4_X11_Y1_N0_I24", "R4_X7_Y1_N0_I24")
cells = [280 * ROW + 69, 283 * ROW + 68]
n = len(ix["cells"])
hop_b, cell_b = set(), [set(), set()]
hops_of = {}
for b in range(n):
    hs = ix["hops"][b]; s = set(ix["cells"][b].tolist())
    has = H in hs if not isinstance(hs, dict) else H in hs
    for i, c in enumerate(cells):
        if c in s:
            cell_b[i].add(b)
    if has:
        hop_b.add(b)
    if has or any(c in s for c in cells):
        hops_of[b] = set(hs)
both = cell_b[0] & cell_b[1]
res = {"index builds": n, "hop used": len(hop_b), "cell (280,69) set": len(cell_b[0]), "cell (283,68) set": len(cell_b[1]),
       "both cells set": len(both), "both cells, hop used": len(both & hop_b), "either cell without the hop": len((cell_b[0] | cell_b[1]) - hop_b),
       "hop used, both cells clear": len(hop_b - cell_b[0] - cell_b[1]), "hop used, exactly one cell": len(hop_b & (cell_b[0] ^ cell_b[1]))}
W1 = both & hop_b; W0 = hop_b - cell_b[0] - cell_b[1]
c1, c0 = collections.Counter(), collections.Counter()
for b in W1: c1.update(hops_of[b])
for b in W0: c0.update(hops_of[b])
sep = sorted(set(c1) | set(c0), key=lambda h: -(c1[h] / max(1, len(W1)) - c0[h] / max(1, len(W0))))
res["hops best separating (with cells / without cells)"] = [[f"{h[0]}->{h[1]}", c1[h], len(W1), c0[h], len(W0)] for h in sep[:15]]
# near the hop: hops that touch R4_X7_Y1 / R4_X11_Y1 wires, or that end in X7..X11 Y1 region
near = [h for h in set(c1) | set(c0) if any(w in ("R4_X11_Y1_N0_I24", "R4_X7_Y1_N0_I24") for w in h)]
res["other hops on the two wires"] = sorted([[f"{h[0]}->{h[1]}", c1[h], len(W1), c0[h], len(W0)] for h in near], key=lambda x: -x[1])[:20]
# any hop set in ALL W1 builds and in none of W0
res["hops in every with-cells build and no without-cells build"] = [f"{h[0]}->{h[1]}" for h in c1 if c1[h] == len(W1) and c0[h] == 0]
# any hop that explains the cells without the hop: hops in the with-cells builds (>= 99%)
res["hops in >= 99% of with-cells builds"] = sorted([[f"{h[0]}->{h[1]}", c1[h], c0[h]] for h in c1 if c1[h] >= 0.99 * len(W1)], key=lambda x: x[2])
json.dump({"hop with cells": sorted(W1)[:0], **res, "builds with cells (index ids, first 20)": sorted(W1)[:20],
           "builds without cells (index ids)": sorted(W0)}, open(sys.argv[1], "w"), indent=1)
print(json.dumps(res, indent=1))
