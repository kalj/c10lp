#!/usr/bin/env python3
"""m9k-contrast (#106) step 1, offline, on the 17,248 measurement builds only (index.pkl; the m9k-holdout builds are NOT used):
(a) re-measure every input hop (>= 3 uses) into a row-1 destination with the I/O-row band in the window: frames as before
    (LAB column left of the block .. end of the LAB column right of it), plane-unrolled rows [0, end of row y+3); rule as
    m9kcodes_in.py: AND over the uses, minus OR over up to 300 builds where the destination is undriven (same site first,
    then other sites of the same block column: the index holds each build's own column only), baseline removed; then
    m9kown.py's subtraction (cells a certified PIP into another destination owns, table export 20dfaa0).
(b) for control-input hops (-> M4K_LEFT_CONTROL_INPUT) with 3+ cells: remove a cell only if it is a layout/port cell:
    set in >= 90% of (>= 5) same-site builds of the uses' layouts where ANOTHER source drives the destination.
    Every removed cell is listed with its evidence.
(c) rule 2 (class code): codes with 3+ cells whose class (kind, column, y mod 4) has a 2-cell code at another site and
    that contain it; the rest ("remaining") grouped by destination, with the number of distinct other sources that drive
    it at the same site in these builds (and in how many builds).
Local; hop names, cells, counts.   python3 contrast1.py OUTDIR"""
import json, gzip, pickle, re, os, sys, collections
import numpy as np
W = "/home/kalle/claude-c10lp-workdir"; os.chdir(W + "/c10lp-m9kh"); sys.path[:0] = ["lib", "flow", "mapping"]; os.environ["C10LP_GOALD"] = "1"
import lutpos, basegen
OUT = sys.argv[1]; os.makedirs(OUT, exist_ok=True)
PL = lutpos.PLANE_START; O = {xy: (f, b) for xy, f, b in basegen.labs()}
X = pickle.load(open(W + "/m9kin/index.pkl", "rb")); B = X["builds"]
codes = json.load(gzip.open(W + "/m9kin/in_own.json.gz", "rt")); codes = codes.get("hops", codes)
P = re.compile(r"(.*)_X(\d+)_Y(\d+)_N\d+_I(\d+)$")
bysite = collections.defaultdict(list); use = collections.defaultdict(list)
for i, b in enumerate(B):
    bysite[b["site"]].append(i)
    for h in b["hops"]: use[h].append(i)
bycol = collections.defaultdict(list)
for i, b in enumerate(B): bycol[b["site"].split("_")[0]].append(i)
own = collections.defaultdict(list)
for line in gzip.open(W + "/m9k-run/codes/table_20dfaa0.jsonl.gz", "rt"):
    r = json.loads(line)
    if r["bits"] and not r["status"].startswith("not"):
        for b in r["bits"]: own[tuple(b)].append(r["pip"])
def kindof(h): return "->".join(re.sub(r"_X\d+_Y\d+_N\d+_I\d+", "", x) for x in h.split("->"))
def site_of(h): return collections.Counter(B[i]["site"] for i in use[h]).most_common(1)[0][0]
def bit(i, c):
    b = B[i]; o = (c[0] - b["f0"]) * 255 + c[1]
    return 1 if 0 <= o < len(b["win"]) and (int(b["win"][o]) >> c[2]) & 1 else 0

# (a) row-1 re-measurement
def urange_band(y):
    rows = [r for r in range(y - 3, y + 4) if r in lutpos.ROW]
    us = [lutpos.ROW[r][0] + PL[lutpos.ROW[r][1]] for r in rows]
    return 0, max(us) + 70
MASK = {}
def mask(y, n):
    if (y, n) not in MASK:
        u0, u1 = urange_band(y); m = np.zeros((255, 8), bool)
        for p, s in PL.items():
            for b in range(255):
                if u0 <= b + s < u1: m[b, p] = True
        MASK[(y, n)] = np.broadcast_to(m, (n // 255, 255, 8))
    return MASK[(y, n)]
new = {}; change = collections.Counter()
for h, v in codes.items():
    if v["uses"] < 3: continue
    d = h.split("->")[1]; y = int(P.match(d).group(3))
    if y != 1: continue
    idx = use[h]; s = site_of(h); col = s.split("_")[0]
    und = [i for i in bysite[s] if d not in B[i]["dsts"]][:300]
    und += [i for i in bycol[col] if B[i]["site"] != s and d not in B[i]["dsts"]][:max(0, 300 - len(und))]
    a = np.bitwise_and.reduce(np.stack([B[i]["win"] for i in idx]), axis=0)
    if und: a = a & ~np.bitwise_or.reduce(np.stack([B[i]["win"] for i in und]), axis=0)
    f0 = B[idx[0]]["f0"]; n = len(a)
    bits = np.unpackbits(a.reshape(-1, 255, 1), axis=2, bitorder="little").astype(bool) & mask(y, n)
    cells = sorted([int(f0 + f), int(b), int(p)] for f, b, p in zip(*np.nonzero(bits)))
    rem = [c for c in cells if any(q.split("->")[1] != d for q in own.get(tuple(c), ()))]
    cells = [c for c in cells if c not in rem]
    new[h] = {"uses": v["uses"], "undriven": len(und), "cells": cells, "old cells": v["cells"], **({"removed (certified other destination)": rem} if rem else {})}
    if v["uses"] >= 10:
        o = {tuple(c) for c in v["cells"]}; nn = {tuple(c) for c in cells}
        change[("was empty" if not o else "same" if o == nn else "superset of old" if o < nn else "changed", min(len(nn), 4))] += 1
print("(a) row-1 hops re-measured (>= 3 uses):", len(new), "| >= 10 uses: (old vs new, new size 4=4+):", sorted(change.items()), flush=True)
cur = {h: dict(v) for h, v in codes.items()}
for h, v in new.items(): cur[h] = {"uses": v["uses"], "cells": v["cells"]}

# (b) layout/port cells of control-input hops with 3+ cells
removed = {}
for h, v in cur.items():
    if v["uses"] < 10 or len(v["cells"]) < 3 or not h.split("->")[1].startswith("M4K_LEFT_CONTROL_INPUT"): continue
    u, d = h.split("->"); idx = use[h]; s = site_of(h); lays = {B[i]["layout"] for i in idx}
    lay = [i for i in bysite[s] if d in B[i]["dsts"] and h not in B[i]["hops"] and B[i]["layout"] in lays]
    keep, rem = [], []
    for c in v["cells"]:
        r = sum(bit(i, c) for i in lay) / len(lay) if lay else None
        if r is not None and len(lay) >= 5 and r >= 0.9:
            rem.append({"cell": c, "rate": round(r, 3), "builds": len(lay), "layouts": sorted(lays)})
        else: keep.append(c)
    if rem: removed[h] = rem; cur[h] = {**v, "cells": keep}
print("(b) control-input hops with layout/port cells removed:", len(removed), "cells:", sum(len(x) for x in removed.values()),
      "| sizes after:", sorted(collections.Counter(min(len(cur[h]["cells"]), 4) for h in removed).items()), flush=True)

# (c) rule 2 and the remaining
def key_rel(h, cells):
    u, w = h.split("->"); a, b = P.match(u), P.match(w)
    sx, sy, dx, dy = int(a.group(2)), int(a.group(3)), int(b.group(2)), int(b.group(3))
    org = O.get((dx, dy)) or O.get((dx - 1, dy))
    if not org: return None, None
    f0, b0 = org
    return (a.group(1), a.group(4), b.group(1), b.group(4), dx - sx, dy - sy, f"X{dx}", dy % 4), frozenset((x[0] - f0, x[1] + PL[x[2]] - b0) for x in cells)
cls = collections.defaultdict(collections.Counter)
for h, v in cur.items():
    if v["uses"] >= 10 and len(v["cells"]) == 2:
        k, r = key_rel(h, v["cells"])
        if k: cls[k][r] += 1
rule2, remaining = {}, {}
for h, v in cur.items():
    if v["uses"] < 10 or len(v["cells"]) < 3: continue
    k, r = key_rel(h, v["cells"])
    if k and cls.get(k):
        m = cls[k].most_common(1)[0][0]
        if m <= r: rule2[h] = {"class code (relative)": sorted(m), "sites with it": cls[k][m], "cells": v["cells"]}; continue
        remaining[h] = {"why": "does not contain its class's 2-cell code", "cells": v["cells"]}
    else: remaining[h] = {"why": "no 2-cell code of its class elsewhere", "cells": v["cells"]}
dst = collections.defaultdict(list)
for h in remaining: dst[h.split("->")[1]].append(h)
groups = {}
for d, hs in sorted(dst.items()):
    s = site_of(hs[0]); drv = [i for i in bysite[s] if d in B[i]["dsts"]]
    srcs = collections.Counter(x.split("->")[0] for i in drv for x in B[i]["hops"] if x.endswith("->" + d))
    groups[d] = {"site": s, "kind": kindof(hs[0]).split("->")[1], "remaining hops": sorted(hs), "sources driving it at the site": dict(srcs.most_common()),
                 "distinct sources": len(srcs), "builds driving it": len(drv)}
dk = collections.Counter(g["kind"] for g in groups.values())
ds = collections.Counter(("control input" if g["kind"].startswith("M4K") else "local line", "1 source" if g["distinct sources"] == 1 else "2" if g["distinct sources"] == 2 else "3-4" if g["distinct sources"] <= 4 else "5+") for g in groups.values())
print("(c) rule 2 (contains its class code):", len(rule2), "| remaining 3+:", len(remaining), "by kind", dict(collections.Counter(kindof(h) for h in remaining)),
      "| destinations:", len(groups), dict(dk), "| by distinct sources already seen:", sorted(ds.items()), flush=True)
json.dump({"row1 re-measured": new, "layout/port cells removed": removed, "rule 2": rule2, "remaining": remaining, "remaining by destination": groups,
           "codes after (a) and (b)": {h: v for h, v in cur.items() if v["uses"] >= 3}}, open(OUT + "/step1.json", "w"))
