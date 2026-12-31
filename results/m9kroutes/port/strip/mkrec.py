#!/usr/bin/env python3
"""Records for checks/m9k106/strip_diff.py (Kepler, via Tycho 31 Dec): one JSON line per (build, block), raw SET bits
(baseline NOT removed) of the band relative to the block: frames -40..-1 and 256..325 from F[x] (the reader names -16..-1;
0..255 are the contents; END = F + 285, +40), all row positions of the reader's band (m9kblock _positions: -65..4).
Used: the build's own block in all 17,248 measurement builds; unused: 2 random other sites per build (34,496, every site).
group = "layout/clock" (the reader's clock source of the build).   mkrec.py OUT.jsonl.gz    (stays on benny: decoded bits)"""
import sys, os, json, gzip, pickle, random
import numpy as np
from concurrent.futures import ProcessPoolExecutor
W = "/home/kalle/claude-c10lp-workdir"
sys.path.insert(0, W + "/m9kread"); os.environ["C10LP_GOALD"] = "1"; _a = sys.argv; sys.argv = ["x"]; import read1; sys.argv = _a
sys.path.insert(0, W + "/strip"); import m9kblock_rom as MB
import m9kpatch
FR = list(range(-40, 0)) + list(range(256, 326))
SITES = sorted({r["site"] for r in pickle.load(open(W + "/m9kread/all2.pkl", "rb"))})
IDX = {}
for s in SITES:
    x, y = MB._site(s); pos = MB._positions(y); f0 = m9kpatch.F[x]
    offs = [(f, u) for f in FR for u in sorted(pos)]
    IDX[s] = (offs, np.array([32 + (f0 + f) * 255 + pos[u][0] for f, u in offs]), np.array([pos[u][1] for f, u in offs], np.uint8))
def one(args):
    r, others = args
    for d, wk in read1.SRC:
        p = os.path.join(d, r["f"])
        if os.path.exists(p): break
    rec = json.load(open(p)); rb = read1.rbf_of(p, wk, rec)
    if not rb: return []
    b = np.frombuffer(open(rb, "rb").read(), np.uint8); out = []
    g = f"{r['layout']}/{r['clock']}"
    for s, used in [(r["site"], True)] + [(o, False) for o in others]:
        offs, ix, sh = IDX[s]; v = (b[ix] >> sh) & 1
        out.append(json.dumps({"site": list(MB._site(s)), "used": used, "group": g, "cells": [list(offs[i]) for i in np.nonzero(v)[0]]}))
    return out
if __name__ == "__main__":
    os.chdir(W + "/c10lp-m9kread")
    o = pickle.load(open(W + "/m9kread/all2.pkl", "rb")); rnd = random.Random(106)
    jobs = [(r, rnd.sample([s for s in SITES if s != r["site"]], 2)) for r in o]
    n = 0
    with gzip.open(sys.argv[1], "wt") as fo, ProcessPoolExecutor(8) as ex:
        for lines in ex.map(one, jobs, chunksize=100):
            for l in lines: fo.write(l + "\n"); n += 1
    print(n, "records")
