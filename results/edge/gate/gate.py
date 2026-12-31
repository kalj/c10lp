#!/usr/bin/env python3
"""#74 release gate (Tycho 31 Dec; rule docs/DECISIONS.md 2026-12-30 "Release gate for entries"). Local on benny; only
names and counts leave it.

List: research/74-edge3 0aa0f1a (c10lp-ev4), out/entry74_keys.json "heldout" (29,461; every code equals
switchmodel.Model().bits with C10LP_GOALD=1 C10LP_ENTRY74=1) plus the 9 switches entrybase.check("entry74") opens that
out/assoc_hold.json doesn't hold (model codes). codes.json = {switch: code bits}.

One pass over the whole corpus (c10lp/out/fuzz_corpus, every build with .rbf + .route.json):
  sweep: per switch, the builds whose route record uses it: are all code bits set?  (uses, all set, some clear, all
         clear, clear count per code bit)
  dual:  per switch and code bit, k/K over the builds where the switch's DESTINATION is undriven (no routed hop ends
         there): K = such builds, k = those with the bit set beyond the baseline build lo_quartus_0000. Bits set in the
         baseline are excepted. (As own77/dual/dual.py.)
Seeded controls (must all fail):
  sweep: 30 busy switches with their first code bit moved one frame on (f+1).
  dual:  12 busy switches whose code is replaced by 2 non-baseline bits set in >= 50% of a 2,000-build sample.

  gate.py OUTDIR WORKERS [LIMIT]    -> OUTDIR/raw.json
"""
import json, os, sys, collections, random
from multiprocessing import Pool
import numpy as np
W = "/home/kalle/claude-c10lp-workdir"
CORPUS = W + "/c10lp/out/fuzz_corpus"
D = os.path.dirname(os.path.abspath(__file__))
ZERO = np.frombuffer(open(W + "/c10lp-ev4/out/lo_quartus_0000.rbf", "rb").read(), np.uint8)
CODES = {p: [tuple(b) for b in c] for p, c in json.load(open(os.path.join(D, "codes.json"))).items()}
SEED = json.load(open(os.path.join(D, "seeded.json"))) if os.path.exists(os.path.join(D, "seeded.json")) else {}
for k, c in SEED.items():
    CODES[k] = [tuple(b) for b in c]
dest = lambda p: p.split("#")[0].partition("->")[2]
src_hop = lambda p: p.split("#")[0]
PAIRS = sorted({(dest(p), b) for p, c in CODES.items() for b in c})
PI = {x: i for i, x in enumerate(PAIRS)}
BITS = sorted({b for _, b in PAIRS}); BI = {b: i for i, b in enumerate(BITS)}
POS = np.array([32 + f * 255 + y for f, y, _ in BITS]); PLANE = np.array([q for _, _, q in BITS], np.uint8)
PB = np.array([BI[b] for _, b in PAIRS])
BYDEST = collections.defaultdict(list)
for i, (d_, _b) in enumerate(PAIRS):
    BYDEST[d_].append(i)
DI = {d_: j for j, d_ in enumerate(sorted(BYDEST))}
KEYS = sorted(CODES); KI = {k: i for i, k in enumerate(KEYS)}
BYHOP = collections.defaultdict(list)                 # real hop -> keys (itself and its seeded variants)
for k in KEYS:
    BYHOP[src_hop(k)].append(k)
CB = [np.array([BI[b] for b in CODES[k]]) for k in KEYS]
MAXB = max(len(c) for c in CB)
BASE = ((ZERO[POS] >> PLANE) & 1).astype(bool)


def work(names):
    n = 0
    drv = np.zeros(len(DI), np.int32); sdrv = np.zeros(len(PAIRS), np.int32); nset = np.zeros(len(BITS), np.int32)
    drv2 = np.zeros(len(DI), np.int32); sdrv2 = np.zeros(len(PAIRS), np.int32)   # amended (Tycho 31 Dec): no hop ends there and no routed path starts there
    sw = np.zeros((len(KEYS), 4), np.int32); clr = np.zeros((len(KEYS), MAXB), np.int32)
    for nm in names:
        try:
            rj = json.load(open(os.path.join(CORPUS, nm + ".route.json")))
            rbf = np.frombuffer(open(os.path.join(CORPUS, nm + ".rbf"), "rb").read(), np.uint8)
        except (OSError, ValueError):
            continue
        n += 1
        hops = set(); starts = set()
        for pth in rj.get("paths", {}).values():
            ns = [x[0] for x in pth if isinstance(x, list) and x and isinstance(x[0], str)]
            hops |= {f"{a}->{b}" for a, b in zip(ns, ns[1:])}
            starts |= {ns[0]} if ns else set()
        raw = ((rbf[POS] >> PLANE) & 1).astype(np.int8)          # sweep: raw bit
        sb = ((rbf[POS] & ~ZERO[POS]) >> PLANE) & 1               # dual: beyond the baseline
        nset += sb
        for d_ in {h.partition("->")[2] for h in hops}:
            j = DI.get(d_)
            if j is None:
                continue
            drv[j] += 1
            for i in BYDEST[d_]:
                sdrv[i] += sb[PB[i]]
        for d_ in {h.partition("->")[2] for h in hops} | starts:
            j = DI.get(d_)
            if j is None:
                continue
            drv2[j] += 1
            for i in BYDEST[d_]:
                sdrv2[i] += sb[PB[i]]
        for h in hops:
            for k in BYHOP.get(h, ()):
                i = KI[k]; s = raw[CB[i]]
                sw[i, 0] += 1; sw[i, 1 if s.all() else 3 if not s.any() else 2] += 1
                clr[i, :len(s)] += 1 - s
    return n, drv, sdrv, nset, sw, clr, drv2, sdrv2


if __name__ == "__main__":
    out = sys.argv[1]; w = int(sys.argv[2]); os.makedirs(out, exist_ok=True)
    names = sorted(e.name[:-11] for e in os.scandir(CORPUS) if e.name.endswith(".route.json"))
    if len(sys.argv) > 3:
        random.Random(74).shuffle(names); names = names[:int(sys.argv[3])]
    chunks = [names[i::w * 8] for i in range(w * 8)]
    tot = None
    with Pool(w) as pool:
        for r in pool.imap_unordered(work, chunks):
            tot = list(r) if tot is None else [a + b for a, b in zip(tot, r)]
    nb, drv, sdrv, nset, sw, clr, drv2, sdrv2 = tot
    K = nb - drv[[DI[d_] for d_, _ in PAIRS]]; k = nset[PB] - sdrv
    K2 = nb - drv2[[DI[d_] for d_, _ in PAIRS]]; k2 = nset[PB] - sdrv2
    res = {}
    for key in KEYS:
        i = KI[key]; bits = []
        for j, b in enumerate(CODES[key]):
            pi = PI[(dest(key), b)]
            bits.append({"bit": list(b), "baseline": bool(BASE[BI[b]]), "k": int(k[pi]), "K": int(K[pi]), "k strict": int(k2[pi]), "K strict": int(K2[pi]), "clear in uses": int(clr[i, j])})
        live = [x for x in bits if not x["baseline"] and x["K"] > 0]
        res[key] = {"uses": int(sw[i, 0]), "all set": int(sw[i, 1]), "some clear": int(sw[i, 2]), "all clear": int(sw[i, 3]),
                    "max k/K": max((x["k"] / x["K"] for x in live), default=None),
                    "max k/K strict": max((x["k strict"] / x["K strict"] for x in bits if not x["baseline"] and x["K strict"] > 0), default=None), "bits": bits}
    json.dump({"builds": int(nb), "res": res}, open(os.path.join(out, "raw.json"), "w"))
    print(nb, "builds;", len(res), "codes;", len(PAIRS), "(destination, bit) pairs")
