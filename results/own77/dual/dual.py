#!/usr/bin/env python3
"""#77 dual sweep check (Kepler, #77 comment 8208701353; coordinator 2026-12-30 08:3x). Local; only the summary and the
flag list (PIP names, table code bits, k/K counts) leave benny.

The sweep showed "every code bit set in every use". A code made of bits that are set anyway passes at any position.
Dual: per PIP and code bit, k/K over the corpus builds where the PIP's DESTINATION is undriven (no hop of any routed
path ends there): K = such builds, k = those of them with the bit set. Raw bits beyond the baseline build
lo_quartus_0000 (as judgefast.py); code bits set in the baseline are reported as "baseline" and excepted.
k/K depends only on (destination, bit), so the counts are per distinct (destination, bit) pair: per build only the
driven destinations are visited (driven count, set-while-driven count); K = n - driven, k = nset - set-while-driven.

   dual.py OUTDIR [workers] [limit]
Inputs: master table c10lp-bl2/out/strict_switches_goald.json (6195d92); swept set c10lp-bl2/out/corpus_swept.json
(93,010; 1,252 not in the master table take the sweep's table code, bits0950_rim0 / bits0950_default).
Controls: proven PIPs (identical designs, r3-303-run/proven_before303.json; expected pass), the C4_X5_Y21 PIP
(expected fail), seeded codes: busy swept PIPs with their code moved onto always-set non-baseline bits (must fail).
"""
import gzip, json, os, sys, collections
from multiprocessing import Pool
import numpy as np
W = "/home/kalle/claude-c10lp-workdir"
CORPUS = W + "/c10lp/out/fuzz_corpus"
ZERO = np.frombuffer(open(W + "/c10lp-own77/out/lo_quartus_0000.rbf", "rb").read(), np.uint8)
OUTD = sys.argv[1]
TABLE = json.load(open(W + "/c10lp-bl2/out/strict_switches_goald.json"))
SWEPT = json.load(open(W + "/c10lp-bl2/out/corpus_swept.json"))["swept"]
PROVEN = set(json.load(open(W + "/r3-303-run/proven_before303.json")))
C4 = "C4_X5_Y21_N0_I9->C16_X5_Y23_N0_I0"
CODE = {p: [tuple(b) for b in c] for p, c in TABLE.items() if c}
SRC = {p: "master" for p in CODE}
for tf in ("bits0950_rim0.jsonl.gz", "bits0950_default.jsonl.gz"):
    for l in gzip.open(os.path.join(W, "own77", tf), "rt"):
        e = json.loads(l)
        if e["pip"] in SWEPT and e["pip"] not in CODE and e["bits"]:
            CODE[e["pip"]] = [tuple(b) for b in e["bits"]]; SRC[e["pip"]] = tf.split(".")[0]
SEEDED = json.load(open(os.path.join(OUTD, "seeded.json"))) if os.path.exists(os.path.join(OUTD, "seeded.json")) else {}
for k, c in SEEDED.items():
    CODE[k] = [tuple(b) for b in c]; SRC[k] = "seeded"
dest = lambda p: p.split("#")[0].partition("->")[2]
PAIRS = sorted({(dest(p), b) for p, c in CODE.items() for b in c})
PI = {x: i for i, x in enumerate(PAIRS)}
BITS = sorted({b for _, b in PAIRS}); BI = {b: i for i, b in enumerate(BITS)}
POS = np.array([32 + f * 255 + y for f, y, _ in BITS]); PLANE = np.array([q for _, _, q in BITS], np.uint8)
PB = np.array([BI[b] for _, b in PAIRS])
BYDEST = collections.defaultdict(list)
for i, (d, _b) in enumerate(PAIRS):
    BYDEST[d].append(i)
DI = {d: j for j, d in enumerate(sorted(BYDEST))}
PIPS = sorted(p for p in CODE if "#" not in p); PIPI = {p: i for i, p in enumerate(PIPS)}
BASE = ((ZERO[POS] >> PLANE) & 1).astype(bool)                  # code bits set in the baseline build


def work(names):
    drv = np.zeros(len(DI), np.int32); sdrv = np.zeros(len(PAIRS), np.int32); nset = np.zeros(len(BITS), np.int32)
    uses = np.zeros(len(PIPS), np.int32); n = 0
    for nm in names:
        try:
            rj = json.load(open(os.path.join(CORPUS, nm + ".route.json")))
            rbf = np.frombuffer(open(os.path.join(CORPUS, nm + ".rbf"), "rb").read(), np.uint8)
        except (OSError, ValueError):
            continue
        n += 1
        hops = set()
        for pth in rj.get("paths", {}).values():
            ns = [x[0] for x in pth if isinstance(x, list) and x and isinstance(x[0], str)]
            hops |= {f"{a}->{b}" for a, b in zip(ns, ns[1:])}
        sb = ((rbf[POS] & ~ZERO[POS]) >> PLANE) & 1
        nset += sb
        for d in {h.partition("->")[2] for h in hops}:
            j = DI.get(d)
            if j is None:
                continue
            drv[j] += 1
            for i in BYDEST[d]:
                sdrv[i] += sb[PB[i]]
        for h in hops:
            i = PIPI.get(h)
            if i is not None:
                uses[i] += 1
    return n, drv, sdrv, nset, uses


if __name__ == "__main__":
    names = sorted(e.name[:-11] for e in os.scandir(CORPUS) if e.name.endswith(".route.json"))
    if len(sys.argv) > 3:
        names = names[:int(sys.argv[3])]
    w = int(sys.argv[2]) if len(sys.argv) > 2 else 8
    chunks = [names[i::w * 8] for i in range(w * 8)]
    tot = None
    with Pool(w) as pool:
        for r in pool.imap_unordered(work, chunks):
            tot = list(r) if tot is None else [a + b for a, b in zip(tot, r)]
    nb, drv, sdrv, nset, uses = tot
    K = nb - drv[[DI[d] for d, _ in PAIRS]]; k = nset[PB] - sdrv
    res = {}
    for p, c in CODE.items():
        bits = []
        for b in c:
            i = PI[(dest(p), b)]
            bits.append({"bit": list(b), "baseline": bool(BASE[BI[b]]), "k": int(k[i]), "K": int(K[i])})
        live = [x for x in bits if not x["baseline"] and x["K"] > 0]
        mx = max((x["k"] / x["K"] for x in live), default=None)
        res[p] = {"src": SRC[p], "uses": int(uses[PIPI[p]]) if p in PIPI else None, "max k/K": mx, "bits": bits}
    json.dump({"builds": int(nb), "res": res}, open(os.path.join(OUTD, "dual_raw.json"), "w"))
    print(nb, "builds;", len(res), "codes;", len(PAIRS), "(destination, bit) pairs")
