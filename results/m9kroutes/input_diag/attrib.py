#!/usr/bin/env python3
"""#106 input side: why 594 input codes (>= 10 uses) stay oversized and 217 come out empty after the ownership subtraction.
On the 17,248 existing builds (index.pkl).  Per code cell of a hop u -> v at its site s:
  other  = rate in same-site builds where v is driven by a DIFFERENT source (the "shared with every source" test);
  next   = for v a local line: rate in same-site builds where v continues into the hop's usual next node w (any source)
           and where it continues elsewhere;
  where  = the cell's frame in the block column or a LAB column.
Cell classes: "source" (other <= 10%), "shared" (other >= 90%), "mixed".  2-cell codes are the reference.
Empty codes: cells set in >= 95% of uses (baseline removed) in the whole indexed window, and their rate in same-site
builds where v is undriven; and whether they lie inside the measurement window (rows y+-3).
Local; only counts, hop names and cell positions leave."""
import json, gzip, pickle, re, os, sys, collections
import numpy as np
W = "/home/kalle/claude-c10lp-workdir"; os.chdir(W + "/c10lp-m9kh"); sys.path[:0] = ["lib", "flow", "mapping"]; os.environ["C10LP_GOALD"] = "1"
import routemap as R, lutpos
X = pickle.load(open(W + "/m9kin/index.pkl", "rb")); B = X["builds"]; COL = X["col"]
codes = json.load(gzip.open(W + "/m9kin/in_own.json.gz", "rt")); codes = codes.get("hops", codes)
P = re.compile(r".*_X(\d+)_Y(\d+)_N\d+_I\d+$")
bysite = collections.defaultdict(list)
for i, b in enumerate(B): bysite[b["site"]].append(i)
use = collections.defaultdict(list); nxt = collections.defaultdict(list)
for i, b in enumerate(B):
    for h in b["hops"]:
        use[h].append(i)
def bit(i, c):
    b = B[i]; o = (c[0] - b["f0"]) * 255 + c[1]
    return 0 <= o < len(b["win"]) and (int(b["win"][o]) >> c[2]) & 1
def next_of(i, v):
    return {h.split("->")[1] for h in B[i]["hops"] if h.startswith(v + "->")}
def blockcol(f, x):
    return "block column" if R._col_frame(x - 1) + 35 <= f < R._col_frame(x + 1) else "LAB column"
def classify(h):
    u, v = h.split("->"); idx = use[h]; s = collections.Counter(B[i]["site"] for i in idx).most_common(1)[0][0]
    x = int(s.split("_")[0][1:]); same = bysite[s]
    oth = [i for i in same if v in B[i]["dsts"] and h not in B[i]["hops"]]
    ws = collections.Counter(w for i in idx for w in next_of(i, v)); w = ws.most_common(1)[0][0] if ws else None
    alln = w is not None and ws[w] == len(idx)
    withw = [i for i in same if w and w in next_of(i, v)]; notw = [i for i in same if v in B[i]["dsts"] and w and w not in next_of(i, v)]
    out = []
    for c in codes[h]["cells"]:
        ro = sum(bit(i, c) for i in oth) / len(oth) if oth else None
        rw = sum(bit(i, c) for i in withw) / len(withw) if withw else None
        rn = sum(bit(i, c) for i in notw) / len(notw) if notw else None
        cl = "no other source" if ro is None else "source" if ro <= 0.1 else "shared" if ro >= 0.9 else "mixed"
        out.append({"cell": c, "other": ro, "n other": len(oth), "next w": rw, "next not w": rn, "class": cl, "where": blockcol(c[0], x)})
    return {"site": s, "next": w, "always next": alln, "n uses": len(idx), "layouts": dict(collections.Counter(B[i]["layout"] for i in idx)), "cells": out}
big = {h: v for h, v in codes.items() if v["uses"] >= 10}
groups = {"2": [h for h, v in big.items() if len(v["cells"]) == 2], "3+": [h for h, v in big.items() if len(v["cells"]) >= 3],
          "1": [h for h, v in big.items() if len(v["cells"]) == 1]}
res = {g: {h: classify(h) for h in hs} for g, hs in groups.items()}
def kindof(h): return "->".join(re.sub(r"_X\d+_Y\d+_N\d+_I\d+", "", x) for x in h.split("->"))
for g, r in res.items():
    comp = collections.Counter()
    for h, e in r.items():
        cc = collections.Counter(c["class"] for c in e["cells"])
        comp[(kindof(h), tuple(sorted(cc.items())))] += 1
    print(f"== {g}-cell codes: composition (kind, class counts) -> hops")
    for k, n in comp.most_common(14): print("  ", n, k)
# the extra cells of 3+ codes: next-hop dependence for shared cells
st = collections.Counter()
for h, e in res["3+"].items():
    for c in e["cells"]:
        if c["class"] == "shared":
            t = "next-hop cell (with w >= 90%, other next <= 10%)" if (c["next w"] or 0) >= 0.9 and c["next not w"] is not None and c["next not w"] <= 0.1 else \
                "shared, not next-hop dependent" if c["next not w"] is not None and c["next not w"] >= 0.9 else "shared, next undetermined"
            st[(kindof(h), t, c["where"])] += 1
        else: st[(kindof(h), c["class"], c["where"])] += 1
print("== 3+ codes, cells by class / next-hop / location"); [print("  ", n, k) for k, n in st.most_common(30)]
st2 = collections.Counter()
for h, e in res["2"].items():
    for c in e["cells"]: st2[(kindof(h), c["class"], c["where"])] += 1
print("== 2-cell codes, cells by class / location"); [print("  ", n, k) for k, n in st2.most_common(16)]
json.dump(res, open(W + "/m9kin/attrib.json", "w"))
