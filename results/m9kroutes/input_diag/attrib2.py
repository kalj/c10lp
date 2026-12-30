#!/usr/bin/env python3
"""#106 input side, step 2: per code cell of the >= 10-use input codes (2-cell reference, 3+, 1-cell):
  prev   = rate in same-site builds where the SOURCE u is driven and the hop is not used (the cell travels with u's
           arrival / the previous hop: H1-prev);
  layout = rate in same-site builds of the uses' layouts where v is driven by another source (H3: a block configuration
           cell that comes with the layout / the port being used);
  other  = rate where v is driven by another source (any layout).
A 3+ code minus its cells with prev >= 90% is its residual; its size is counted.  Local; counts and names only."""
import json, gzip, pickle, re, os, sys, collections
W = "/home/kalle/claude-c10lp-workdir"
X = pickle.load(open(W + "/m9kin/index.pkl", "rb")); B = X["builds"]
codes = json.load(gzip.open(W + "/m9kin/in_own.json.gz", "rt")); codes = codes.get("hops", codes)
bysite = collections.defaultdict(list); use = collections.defaultdict(list)
for i, b in enumerate(B):
    bysite[b["site"]].append(i)
    for h in b["hops"]: use[h].append(i)
def bit(i, c):
    b = B[i]; o = (c[0] - b["f0"]) * 255 + c[1]
    return 1 if 0 <= o < len(b["win"]) and (int(b["win"][o]) >> c[2]) & 1 else 0
def rate(ix, c): return (sum(bit(i, c) for i in ix) / len(ix), len(ix)) if ix else (None, 0)
def kindof(h): return "->".join(re.sub(r"_X\d+_Y\d+_N\d+_I\d+", "", x) for x in h.split("->"))
res = {}
for h, v in codes.items():
    if v["uses"] < 10: continue
    u, d = h.split("->"); idx = use[h]
    s = collections.Counter(B[i]["site"] for i in idx).most_common(1)[0][0]; same = bysite[s]; lays = {B[i]["layout"] for i in idx}
    prevb = [i for i in same if u in B[i]["dsts"] and h not in B[i]["hops"]]
    othb = [i for i in same if d in B[i]["dsts"] and h not in B[i]["hops"]]
    layb = [i for i in othb if B[i]["layout"] in lays]
    cells = []
    for c in v["cells"]:
        rp, npv = rate(prevb, c); ro, no = rate(othb, c); rl, nl = rate(layb, c)
        cells.append({"cell": c, "prev": rp, "n prev": npv, "other": ro, "n other": no, "layout": rl, "n layout": nl})
    res[h] = {"site": s, "uses": len(idx), "layouts": sorted(lays), "cells": cells}
json.dump(res, open(W + "/m9kin/attrib2.json", "w"))
def cl(c):
    if c["prev"] is not None and c["n prev"] >= 5 and c["prev"] >= 0.9: return "prev"
    if c["layout"] is not None and c["n layout"] >= 5 and c["layout"] >= 0.9: return "layout/port"
    return "own"
for g, f in (("2-cell", lambda n: n == 2), ("3+", lambda n: n >= 3), ("1-cell", lambda n: n == 1)):
    comp = collections.Counter(); resid = collections.Counter(); prevcov = collections.Counter()
    for h, e in res.items():
        if not f(len(e["cells"])): continue
        cc = collections.Counter(cl(c) for c in e["cells"]); comp[(kindof(h), tuple(sorted(cc.items())))] += 1
        resid[(kindof(h), min(cc["own"], 4))] += 1
        prevcov[(kindof(h), "prev measurable" if all(c["n prev"] >= 5 for c in e["cells"]) else "prev not measurable")] += 1
    print(f"== {g}: composition"); [print("  ", n, k) for k, n in comp.most_common(12)]
    print(f"   {g}: cells left as 'own' (4 = 4+):", sorted(resid.items())); print("   ", sorted(prevcov.items()))
