#!/usr/bin/env python3
"""Full-range far-cell search on corpus HALF B for the C4_X*_Y0 -> LOCAL_INTERCONNECT_X*_Y1 hops (results/c4y0-li-hops
e5baf75), same rules as c4drv/farB.py (Kepler #74 comment 8237927009, condition 1; Tycho 31 Dec).  No far search had been
run for these hops before (corpus_check*.py did sweep + dual only).
Per hop with a class code and >= 3 half-B uses: AND over all its half-B uses (up to 1,000, seeded sample above that) of the
raw bits beyond the baseline, whole frame range; for each cell set in all uses and not in the class code, the number of
300 half-B builds (seeded 900-build pool) with the destination line undriven in which it is set.  Far = 0/300; near miss =
1-3 (<= 1%).  Cells owned by a certified PIP into another destination are listed apart.  Each far cell is also given
relative to the destination (frame - first frame of the destination LAB column, plane-unrolled byte - row 1's origin), so
companions on the destination side (the line's onward LUT-input hops) can be told apart before anything is called code.
   farLI.py OUT.json [workers]"""
import json, os, sys, gzip, random, hashlib, collections, re
from multiprocessing import Pool
import numpy as np
W = "/home/kalle/claude-c10lp-workdir"; CORPUS = W + "/c10lp/out/fuzz_corpus"; HDR, FB = 32, 255; CAP = 1000
sys.path[:0] = [W + "/c10lp-brepl/" + d for d in ("lib", "flow", "mapping")]; os.environ["C10LP_GOALD"] = "1"
import routemap as R, lutpos
BASE = np.frombuffer(open(W + "/c10lp-brepl/out/lo_quartus_0000.rbf", "rb").read(), np.uint8)
E = json.load(gzip.open(W + "/c10lp-results/results/c4y0-li-hops/entry_candidates.json.gz", "rt"))["hops"]
CODE = {h: {tuple(c) for c in v["class code"]} for h, v in E.items() if v.get("class code")}
DST = {h.split("->")[1] for h in CODE}
OWN = collections.defaultdict(set)
for l in gzip.open(W + "/m9k-run/codes/table_20dfaa0.jsonl.gz", "rt"):
    r = json.loads(l)
    if r["bits"] and not r["status"].startswith("not"):
        for b in r["bits"]: OWN[tuple(b)].add(r["pip"].split("->")[1])
def half(nm): return hashlib.md5(nm.encode()).digest()[0] % 2
def scan(nm):
    try: d = json.load(open(os.path.join(CORPUS, nm + ".route.json")))
    except Exception: return None
    hops, dst = set(), set()
    for p in (d.get("paths") or {}).values():
        ns = [n[0] for n in p if isinstance(n, list) and n and isinstance(n[0], str)]
        for a, b in zip(ns, ns[1:]):
            if f"{a}->{b}" in CODE: hops.add(f"{a}->{b}")
            if b in DST: dst.add(b)
    return nm, hops, dst
def rd(nm): return np.frombuffer(open(os.path.join(CORPUS, nm + ".rbf"), "rb").read(), np.uint8)
def work(args):
    hs, users, und = args
    acc = {}; byb = collections.defaultdict(list)
    for h in hs:
        for nm in users[h]: byb[nm].append(h)
    for nm in byb:
        a = rd(nm) & ~BASE
        for h in byb[nm]: acc[h] = a.copy() if h not in acc else acc[h] & a
    cand = {}
    for h, a in acc.items():
        nf = (len(a) - HDR) // FB
        fb = np.unpackbits(a[HDR:HDR + nf * FB].reshape(nf, FB, 1), axis=2, bitorder="little").astype(bool)
        cand[h] = [(int(f), int(b), int(p)) for f, b, p in zip(*np.nonzero(fb)) if b < 253 and (int(f), int(b), int(p)) not in CODE[h]]
    del acc
    cnt = {h: collections.Counter() for h in hs}; byu = collections.defaultdict(list)
    for h in hs:
        for nm in und[h]: byu[nm].append(h)
    for nm in byu:
        r = rd(nm)
        for h in byu[nm]:
            for c in cand[h]:
                if (r[HDR + c[0] * FB + c[1]] >> c[2]) & 1: cnt[h][c] += 1
    out = {}
    for h in hs:
        d = h.split("->")[1]; n = len(und[h]); lim = n // 100
        own = lambda c: any(o != d for o in OWN.get(tuple(c), ()))
        far = [c for c in cand[h] if cnt[h][c] == 0]; near = [[list(c), cnt[h][c]] for c in cand[h] if 0 < cnt[h][c] <= lim]
        out[h] = {"half-B uses": len(users[h]), "undriven": n, "far cells": [list(c) for c in far if not own(c)],
                  "far cells owned elsewhere": [list(c) for c in far if own(c)],
                  "near misses (<= 1%)": [q for q in near if not own(q[0])], "near misses owned elsewhere": [q for q in near if own(q[0])]}
    return out
def relpos(h, c):
    xd = int(h.split("->")[1].split("_X")[1].split("_")[0]); f0 = R._col_frame(xd)
    low, pl = lutpos.ROW[1]; o = low + lutpos.PLANE_START[pl]
    return (c[0] - f0 if f0 is not None else None, c[1] + lutpos.PLANE_START[c[2]] - o)
if __name__ == "__main__":
    NW = int(sys.argv[2]) if len(sys.argv) > 2 else 8
    names = sorted(f[:-len(".route.json")] for f in os.listdir(CORPUS) if f.endswith(".route.json"))
    names = [n for n in names if half(n) == 1]
    users = collections.defaultdict(list); drv = {}
    with Pool(NW) as pool:
        for r in pool.imap_unordered(scan, names, chunksize=200):
            if r: nm, hops, dst = r; drv[nm] = dst; [users[h].append(nm) for h in hops]
    rnd = random.Random(4100)
    users = {h: sorted(v) if len(v) <= CAP else sorted(rnd.sample(sorted(v), CAP)) for h, v in users.items() if len(v) >= 3}
    pool_b = rnd.sample(sorted(drv), 900)
    und = {h: [nm for nm in pool_b if h.split("->")[1] not in drv[nm]][:300] for h in users}
    hs = sorted(users); chunks = [hs[i::NW * 4] for i in range(NW * 4)]
    res = {}
    with Pool(NW) as pool:
        for r in pool.imap_unordered(work, [(c, {h: users[h] for h in c}, {h: und[h] for h in c}) for c in chunks]): res.update(r)
    rel = collections.Counter()
    for h, v in res.items():
        for c in v["far cells"]:
            df, du = relpos(h, c)
            rel[("destination LAB column" if df is not None and 0 <= df < 35 else "left of it" if df is not None and df < 0 else "right of it" if df is not None else "?",
                 "row 1 band" if -40 <= du <= 70 else "elsewhere")] += 1
        v["far cells relative to the destination"] = [list(relpos(h, c)) for c in v["far cells"]]
    s = {"hops": len(res), "with far cells": sum(1 for v in res.values() if v["far cells"]),
         "no far cell, near misses only": sum(1 for v in res.values() if not v["far cells"] and v["near misses (<= 1%)"]),
         "clean": sum(1 for v in res.values() if not v["far cells"] and not v["near misses (<= 1%)"]),
         "far cells by position (destination column, row band)": {f"{a} / {b}": n for (a, b), n in sorted(rel.items())}}
    print(json.dumps(s, indent=1))
    json.dump({"_what": __doc__, "summary": s, "hops": res}, open(sys.argv[1], "w"), indent=0)
