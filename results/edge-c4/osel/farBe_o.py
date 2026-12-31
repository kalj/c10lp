#!/usr/bin/env python3
"""farBe_o.py = farBe.py, plus: the source LE's own osel / osel2 cells (oselstrip.py) are never far cells.
edge-c4 (from c4drv/farB.py): c4y0-drivers review item 4 (31 Dec, Kepler #74 comment 8237927009): full-range far-cell search on corpus HALF B for every
tested hop with >= 3 half-B uses.  Per hop: AND over all its half-B uses (up to CAP = 1000, seeded sample above that) of the
raw bits beyond the baseline (lo_quartus_0000), over the whole frame range; then, for each cell set in all uses and not in
the hop's final class code (c4chk3.py), the number of 300 half-B builds (from a 900-build pool per column) in which the
destination is undriven and the cell is set.  Far cell = 0 of the undriven builds; near miss = 1 to 3 (<= 1%).  Cells
owned by a certified PIP into another destination (table 20dfaa0) are listed apart, as in c4drv.py.   farB.py OUT.json [workers]"""
import json, os, sys, pickle, random, collections, gzip
from concurrent.futures import ProcessPoolExecutor
import numpy as np
TAG = os.environ.get("EDGE_TAG", "r15_20")
W = "/home/kalle/claude-c10lp-workdir"; CORPUS = W + "/c10lp/out/fuzz_corpus"; HDR, FB = 32, 255; CAP = 1000
BASE = np.frombuffer(open(W + "/c10lp-brepl/out/lo_quartus_0000.rbf", "rb").read(), np.uint8)
T = json.load(open(W + f"/edgec4/chk3_{TAG}/corpus_check.json"))["tests"]
CODE = {h: {tuple(c) for c in v["cells"]} for h, v in T.items() if ":" not in h}
OWN = collections.defaultdict(set)
for l in gzip.open(W + "/m9k-run/codes/table_20dfaa0.jsonl.gz", "rt"):
    r = json.loads(l)
    if r["bits"] and not r["status"].startswith("not"):
        for b in r["bits"]: OWN[tuple(b)].add(r["pip"].split("->")[1])
OSEL = {}                                       # (farBe_o, 31 Dec) the source LE's own osel / osel2 cells: not far cells
import glob as _g
for _f in _g.glob(W + f"/edgec4/codes/codes_{TAG}_X*.json"):
    for _h, _v in json.load(open(_f)).items():
        if _v.get("osel cells of the source LE"): OSEL[_h] = {tuple(q[0]) for q in _v["osel cells of the source LE"]}
def rd(nm): return np.frombuffer(open(os.path.join(CORPUS, nm + ".rbf"), "rb").read(), np.uint8)

def column(x):
    B = pickle.load(open(W + f"/edgec4/index_{TAG}.pkl", "rb"))
    Bh = [i for i, b in enumerate(B) if b[1] == "B"]
    users = collections.defaultdict(list)
    for i in Bh:
        for h in B[i][2]:
            if h in CODE and int(h.split("->")[1].split("_X")[1].split("_")[0]) == x: users[h].append(i)
    users = {h: v for h, v in users.items() if len(v) >= 3}
    if not users: return x, {}
    rnd = random.Random(4000 + x)
    for h in users:
        if len(users[h]) > CAP: users[h] = sorted(rnd.sample(users[h], CAP))
    pool = rnd.sample(Bh, 900); dset = {i: set(B[i][3]) for i in pool}
    und = {h: [i for i in pool if h.split("->")[1] not in dset[i]][:300] for h in users}
    acc = {}
    byb = collections.defaultdict(list)
    for h, v in users.items():
        for i in v: byb[i].append(h)
    for i in sorted(byb):
        a = rd(B[i][0]) & ~BASE
        for h in byb[i]: acc[h] = a.copy() if h not in acc else acc[h] & a
    cand = {}
    for h, a in acc.items():
        nf = (len(a) - HDR) // FB
        fb = np.unpackbits(a[HDR:HDR + nf * FB].reshape(nf, FB, 1), axis=2, bitorder="little").astype(bool)
        cand[h] = [(int(f), int(b), int(p)) for f, b, p in zip(*np.nonzero(fb)) if b < 253 and (int(f), int(b), int(p)) not in CODE[h]
                   and (int(f), int(b), int(p)) not in OSEL.get(h, ())]
    del acc
    cnt = {h: collections.Counter() for h in users}
    byu = collections.defaultdict(list)
    for h, v in und.items():
        for i in v: byu[i].append(h)
    for i in sorted(byu):
        r = rd(B[i][0])
        for h in byu[i]:
            for c in cand[h]:
                if (r[HDR + c[0] * FB + c[1]] >> c[2]) & 1: cnt[h][c] += 1
    res = {}
    for h in users:
        d = h.split("->")[1]; n = len(und[h]); lim = n // 100
        far = [c for c in cand[h] if cnt[h][c] == 0]; near = [[list(c), cnt[h][c]] for c in cand[h] if 0 < cnt[h][c] <= lim]
        own = lambda c: any(o != d for o in OWN.get(tuple(c), ()))
        res[h] = {"half-B uses": len(users[h]), "undriven": n,
                  "far cells": [list(c) for c in far if not own(c)], "far cells owned elsewhere": [list(c) for c in far if own(c)],
                  "near misses (<= 1%)": [q for q in near if not own(q[0])], "near misses owned elsewhere": [q for q in near if own(q[0])]}
    return x, res

if __name__ == "__main__":
    out = {}
    cols = sorted({int(h.split("->")[1].split("_X")[1].split("_")[0]) for h in CODE})
    with ProcessPoolExecutor(int(sys.argv[2]) if len(sys.argv) > 2 else 6) as ex:
        for x, r in ex.map(column, cols):
            out.update(r)
            print("X", x, len(r), "hops | far", sum(1 for v in r.values() if v["far cells"]), "| near only", sum(1 for v in r.values() if not v["far cells"] and v["near misses (<= 1%)"]), flush=True)
    s = {"hops": len(out), "with far cells": sum(1 for v in out.values() if v["far cells"]),
         "no far cell, near misses only": sum(1 for v in out.values() if not v["far cells"] and v["near misses (<= 1%)"]),
         "clean": sum(1 for v in out.values() if not v["far cells"] and not v["near misses (<= 1%)"])}
    print(json.dumps(s))
    json.dump({"_what": __doc__, "summary": s, "hops": out}, open(sys.argv[1], "w"), indent=0)
