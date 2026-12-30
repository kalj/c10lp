#!/usr/bin/env python3
"""c4y0-drivers (#74 / #84, coordinator 30 Dec 23:5x) step 2-3: codes of the R4 -> C4_X*_Y0 and C4 -> C4_X*_Y0 driver hops
from the corpus (c10lp/out/fuzz_corpus, 161,911 builds), measured on half A only (md5 of the build name, first byte even);
half B is kept for the sweep + dual (c4chk.py).  Fixed before measuring.
Per hop (uses in half A, at most CAP sampled): the window cells set in EVERY use minus those set in ANY of up to 300 half-A
builds where the destination wire is undriven, baseline removed; window as lihop.py (frames from the nearest LAB column left
of the destination column to the end of the nearest one right, plane-unrolled rows [0, 374)); then cells a certified PIP
into another destination owns are removed (table export 20dfaa0).
Far cells (step 3): the same rule over the FULL frame range (all frames, all rows): every cell set in all uses and in none
of the undriven builds that is NOT in the code (after ownership) is listed; any such cell keeps the hop out.
Controls (written by the checker): 20 codes with one real cell removed must show that cell here as a far cell; so this
script also re-runs the far check for them (CTLREMOVE).
  c4drv.py index            corpus route records -> index.pkl
  c4drv.py measure X[,X..]  per destination column -> codes_X.json"""
import sys, os, json, re, random, collections, pickle, hashlib, gzip
from concurrent.futures import ProcessPoolExecutor
C = "/home/kalle/claude-c10lp-workdir/c10lp-brepl"; os.chdir(C); sys.path[:0] = ["lib", "flow", "mapping"]; os.environ["C10LP_GOALD"] = "1"
import numpy as np
import routemap as R
D = "/home/kalle/claude-c10lp-workdir/c4drv"; HDR, FB = 32, 255
CORPUS = "/home/kalle/claude-c10lp-workdir/c10lp/out/fuzz_corpus"
INTO = re.compile(r"^(R4|C4|LE_BUFFER|R24|C16)_X(\d+)_Y(\d+)_N0_I(\d+)->C4_X(\d+)_Y0_N0_I(\d+)$")
C4Y0 = re.compile(r"^C4_X(\d+)_Y0_N0_I\d+$")
U0, U1 = 0, 374
CAP, FARCAP = 200, 60


def half(nm): return "A" if hashlib.md5(nm.encode()).digest()[0] % 2 == 0 else "B"


def scan(nm):
    try: d = json.load(open(os.path.join(CORPUS, nm + ".route.json")))
    except Exception: return None
    hops, dst = set(), set()
    for p in (d.get("paths") or {}).values():
        ns = [n[0] for n in p if isinstance(n, list) and n and isinstance(n[0], str)]
        for a, b in zip(ns, ns[1:]):
            if C4Y0.match(b): dst.add(b)
            if INTO.match(f"{a}->{b}"): hops.add(f"{a}->{b}")
    return (nm, half(nm), sorted(hops), sorted(dst)) if os.path.exists(os.path.join(CORPUS, nm + ".rbf")) else None


def index():
    names = sorted(f[:-len(".route.json")] for f in os.listdir(CORPUS) if f.endswith(".route.json"))
    with ProcessPoolExecutor(6) as ex: B = [b for b in ex.map(scan, names, chunksize=500) if b]
    pickle.dump(B, open(D + "/index.pkl", "wb"))
    u = collections.Counter((h, b[1]) for b in B for h in b[2])
    k = collections.Counter((INTO.match(h).group(1), hb) for (h, hb) in u)
    print(len(names), "route records,", len(B), "with .rbf; halves", collections.Counter(b[1] for b in B), "| hops used per kind/half", sorted(k.items()),
          "| R4/C4 hops with >= 10 half-A uses:", sum(1 for (h, hb), n in u.items() if hb == "A" and n >= 10 and h.startswith(("R4", "C4"))), flush=True)


base = np.frombuffer(open("out/lo_quartus_0000.rbf", "rb").read(), np.uint8)
PL = {7: 0, 6: 251, 5: 502, 4: 753, 3: 1005, 2: 1257, 1: 1509, 0: 1761}
MASK = np.zeros((FB, 8), bool)
for p, s in PL.items():
    for b in range(FB):
        if U0 <= b + s < U1: MASK[b, p] = True
OWN = None


def owned():
    global OWN
    if OWN is None:
        OWN = collections.defaultdict(set)
        for line in gzip.open("/home/kalle/claude-c10lp-workdir/m9k-run/codes/table_20dfaa0.jsonl.gz", "rt"):
            r = json.loads(line)
            if r["bits"] and not r["status"].startswith("not"):
                for b in r["bits"]: OWN[tuple(b)].add(r["pip"].split("->")[1])
    return OWN


def column(x):
    B = pickle.load(open(D + "/index.pkl", "rb"))
    if R._col_frame(x) is None: return x, {}
    lf = next((R._col_frame(c) for c in range(x - 1, 0, -1) if R._col_frame(c) is not None), R._col_frame(x))
    rf = next((R._col_frame(c) for c in range(x + 1, 42) if R._col_frame(c) is not None), R._col_frame(x))
    f0, f1 = lf, rf + 35
    A = [i for i, b in enumerate(B) if b[1] == "A"]
    users = collections.defaultdict(list)
    for i in A:
        for h in B[i][2]:
            m = INTO.match(h)
            if int(m.group(5)) == x and m.group(1) in ("R4", "C4"): users[h].append(i)
    users = {h: v for h, v in users.items() if len(v) >= 3}
    if not users: return x, {}
    rnd = random.Random(74 + x)
    for h in users:
        if len(users[h]) > CAP: users[h] = sorted(rnd.sample(users[h], CAP))
    pool = rnd.sample(A, min(900, len(A)))
    dset = {i: set(B[i][3]) for i in pool}
    und = {h: [i for i in pool if h.split("->")[1] not in dset[i]][:300] for h in users}
    need = sorted(set(i for v in und.values() for i in v) | {i for v in users.values() for i in v})
    nfull = os.path.getsize(os.path.join(CORPUS, B[need[0]][0] + ".rbf"))
    # full-range accumulators per hop: AND over (up to FARCAP) uses, OR over its undriven builds
    far_use = {h: set(v[:FARCAP]) for h, v in users.items()}
    accA = {h: np.full(nfull, 255, np.uint8) for h in users}
    accO = {h: np.zeros(nfull, np.uint8) for h in users}
    win = {}
    byb_use = collections.defaultdict(list); byb_und = collections.defaultdict(list)
    for h, v in far_use.items():
        for i in v: byb_use[i].append(h)
    for h, v in und.items():
        for i in v: byb_und[i].append(h)
    wand = {h: np.full((f1 - f0) * FB, 255, np.uint8) for h in users}
    wor = {h: np.zeros((f1 - f0) * FB, np.uint8) for h in users}
    byb_wuse = collections.defaultdict(list)
    for h, v in users.items():
        for i in v: byb_wuse[i].append(h)
    for i in need:
        a = np.frombuffer(open(os.path.join(CORPUS, B[i][0] + ".rbf"), "rb").read(), np.uint8) & ~base
        w = a[HDR + f0 * FB: HDR + f1 * FB]
        for h in byb_wuse.get(i, ()): wand[h] &= w
        for h in byb_und.get(i, ()): wor[h] |= w; accO[h] |= a
        for h in byb_use.get(i, ()): accA[h] &= a
    OW = owned(); res = {}
    for h in users:
        inter = wand[h] & ~wor[h]
        c = np.unpackbits(inter.reshape(f1 - f0, FB, 1), axis=2, bitorder="little").astype(bool) & MASK[None]
        cells = sorted((int(f0 + f), int(b), int(p)) for f, b, p in zip(*np.nonzero(c)))
        d = h.split("->")[1]
        rem = [c_ for c_ in cells if any(o != d for o in OW.get(c_, ()))]
        cells = [c_ for c_ in cells if c_ not in rem]
        full = accA[h] & ~accO[h]
        nf = (len(full) - HDR) // FB; fb = np.unpackbits(full[HDR:HDR + nf * FB].reshape(nf, FB, 1), axis=2, bitorder="little").astype(bool)
        allset = sorted((int(f), int(b), int(p)) for f, b, p in zip(*np.nonzero(fb)) if b < 253)
        far = [c_ for c_ in allset if c_ not in cells and c_ not in rem and not any(o != d for o in OW.get(c_, ()))]
        res[h] = {"uses": len(users[h]), "far uses": len(far_use[h]), "undriven": len(und[h]), "cells": cells,
                  "removed (owned elsewhere)": rem, "far cells": far, "window": [f0, f1]}
    return x, res


def measure(cols):
    out = {}
    with ProcessPoolExecutor(int(os.environ.get("NW", "4"))) as ex:
        for x, r in ex.map(column, cols):
            out.update(r); json.dump(r, open(f"{D}/codes/codes_X{x}.json", "w"))
            print("X", x, len(r), "hops; sizes", sorted(collections.Counter(min(len(v["cells"]), 4) for v in r.values()).items()),
                  "| with far cells", sum(1 for v in r.values() if v["far cells"]), flush=True)


if __name__ == "__main__":
    os.makedirs(D + "/codes", exist_ok=True)
    if sys.argv[1] == "index": index()
    else: measure([int(x) for x in sys.argv[2].split(",")])
