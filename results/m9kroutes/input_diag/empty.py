#!/usr/bin/env python3
"""#106 input side, step 4: the 217 empty input codes (>= 10 uses).  Per hop u -> v at its site:
  - other-source builds: same-site builds where v is driven by another source (H6a: v has one source only);
  - AND over the uses in the WHOLE indexed window (block column + LAB columns either side, all rows), baseline removed:
    cells set in every use; split into inside / outside the measurement window (rows y+-3) (H5: code outside the window)
    and by their rate in same-site builds where v is undriven (H6: subtracted because set there too).
  - zero code (H7): no cell at all set in every use beyond the baseline except cells also set where v is undriven.
Local; counts and names only."""
import json, gzip, pickle, re, os, sys, collections
import numpy as np
W = "/home/kalle/claude-c10lp-workdir"; os.chdir(W + "/c10lp-m9kh"); sys.path[:0] = ["lib", "flow", "mapping"]; os.environ["C10LP_GOALD"] = "1"
import lutpos
X = pickle.load(open(W + "/m9kin/index.pkl", "rb")); B = X["builds"]
codes = json.load(gzip.open(W + "/m9kin/in_own.json.gz", "rt")); codes = codes.get("hops", codes)
P = re.compile(r".*_X(\d+)_Y(\d+)_N\d+_I\d+$")
bysite = collections.defaultdict(list); use = collections.defaultdict(list)
for i, b in enumerate(B):
    bysite[b["site"]].append(i)
    for h in b["hops"]: use[h].append(i)
def kindof(h): return "->".join(re.sub(r"_X\d+_Y\d+_N\d+_I\d+", "", x) for x in h.split("->"))
def unrolled_range(y):
    rows = [r for r in range(y - 3, y + 4) if r in lutpos.ROW]
    us = [lutpos.ROW[r][0] + lutpos.PLANE_START[lutpos.ROW[r][1]] for r in rows]
    return min(us), max(us) + 70
res = {}; t = collections.Counter()
for h, v in codes.items():
    if v["uses"] < 10 or v["cells"]: continue
    u, d = h.split("->"); idx = use[h]; s = collections.Counter(B[i]["site"] for i in idx).most_common(1)[0][0]; same = bysite[s]
    f0 = B[idx[0]]["f0"]; y = int(P.match(d).group(2)); u0, u1 = unrolled_range(y)
    oth = [i for i in same if d in B[i]["dsts"] and h not in B[i]["hops"]]; und = [i for i in same if d not in B[i]["dsts"]]
    a = np.bitwise_and.reduce(np.stack([B[i]["win"] for i in idx]), axis=0)
    o = np.bitwise_or.reduce(np.stack([B[i]["win"] for i in und]), axis=0) if und else np.zeros_like(a)
    cells = [(int(f0 + j // 255), int(j % 255), p) for j in np.nonzero(a)[0] for p in range(8) if (int(a[j]) >> p) & 1]
    def inwin(c): return u0 <= c[1] + lutpos.PLANE_START[c[2]] < u1
    def undr(c): j = (c[0] - f0) * 255 + c[1]; return sum((int(B[i]["win"][j]) >> c[2]) & 1 for i in und) / len(und) if und else None
    cl = []
    for c in cells:
        r = undr(c); cl.append({"cell": c, "in window": inwin(c), "undriven rate": r})
    clean = [c for c in cl if c["undriven rate"] == 0]
    verdict = ("code outside the window (H5)" if clean and not any(c["in window"] for c in clean) else
               "cells set in every use are all also set where v is undriven (H6)" if cl and not clean else
               "nothing set in every use (zero code, H7)" if not cl else "clean cell inside the window (?)")
    res[h] = {"uses": len(idx), "site": s, "other-source builds": len(oth), "undriven builds": len(und), "every-use cells": cl, "verdict": verdict}
    t[(kindof(h), verdict, "one source at the site" if not oth else "other sources exist")] += 1
for k, n in sorted(t.items()): print(n, k)
# for H6: how often are those cells set where v is undriven (are they 'always on' or partial)?
rr = [c["undriven rate"] for e in res.values() for c in e["every-use cells"]]
print("every-use cells:", len(rr), "undriven-rate buckets:", collections.Counter("0" if r == 0 else "<5%" if r < .05 else "<50%" if r < .5 else "<95%" if r < .95 else ">=95%" for r in rr))
json.dump(res, open(W + "/m9kin/empty.json", "w"))
