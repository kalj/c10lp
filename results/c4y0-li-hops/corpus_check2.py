#!/usr/bin/env python3
"""#84: sweep + dual of the measured C4_X*_Y0 -> LOCAL_INTERCONNECT_X*_Y1 codes (lihop.py, results 6c60df6) on the main
corpus (161,911 builds, c10lp/out/fuzz_corpus) as an entry candidate. No table is touched.

Codes under test: the 2,497 hops with >= 10 uses in the probe builds, as CLASS codes: per (source I, destination I, dx,
destination column mod 8) the majority relative code (cells as (frame - first frame of the destination LAB column,
plane-unrolled byte); consist.py), placed at each hop's column. Where a hop's own relative code equals its class's, the
placed class code is the hop's own code. Hops whose own code is empty or differs from the class are tested with the class
code and counted apart.
Sweep, per hop: uses = corpus builds whose route record has the hop; pass = >= 3 uses and every code cell set in every
use; flag = a cell clear in some use; too few = < 3 uses. Reported for all corpus uses and for the HELD-OUT uses: corpus
builds not among the 38,881 probe builds the codes were measured from (by build name).
Dual, per hop and cell: k/K over corpus builds where the destination is undriven (no hop of any routed path ends there);
raw bits beyond the baseline lo_quartus_0000; cells set in the baseline excepted and counted. Buckets as README_dual.
Controls: (a) >= 20 seeded wrong codes for the sweep (one cell of a passing hop moved one frame, seed 84) must be
flagged; (b) >= 10 seeded codes for the dual (one cell moved onto a non-baseline cell set in most builds of a 2,000-build
sample, i.e. an always-set cell) must come out > 1%.
Local: the corpus stays on benny; the output holds hop names, cells and counts.
   corpus_check.py OUTDIR [workers]"""
# corpus_check2.py: corpus_check.py with the two-site class rule (31 Dec)
import gzip, json, os, sys, re, random, pickle, collections
from multiprocessing import Pool
import numpy as np
W = "/home/kalle/claude-c10lp-workdir"; C = W + "/c10lp-brepl"; os.chdir(C); sys.path[:0] = ["lib", "flow", "mapping"]; os.environ["C10LP_GOALD"] = "1"
import routemap as R
CORPUS = W + "/c10lp/out/fuzz_corpus"; OUTD = sys.argv[1]; NW = int(sys.argv[2]) if len(sys.argv) > 2 else 6
ZERO = np.frombuffer(open("out/lo_quartus_0000.rbf", "rb").read(), np.uint8)
PL = {7: 0, 6: 251, 5: 502, 4: 753, 3: 1005, 2: 1257, 1: 1509, 0: 1761}
HOP = re.compile(r"C4_X(\d+)_Y0_N0_I(\d+)->LOCAL_INTERCONNECT_X(\d+)_Y1_N0_I(\d+)")
codes = json.load(open(W + "/lihop/lihop_codes_own.json"))["hops"]
big = {h: v for h, v in codes.items() if v["uses"] >= 10}

def rel(h, cells):
    xs, i, xd, j = map(int, HOP.match(h).groups()); f0 = R._col_frame(xd)
    return (i, j, xd - xs, xd % 8), frozenset((f - f0, b + PL[p]) for f, b, p in cells)
cls = collections.defaultdict(collections.Counter); own = {}
for h, v in big.items():
    if v["cells"]:
        k, r = rel(h, v["cells"]); cls[k][r] += 1; own[h] = (k, r)
def place(h, r):
    xd = int(HOP.match(h).group(3)); f0 = R._col_frame(xd); mine = {tuple(c) for c in big[h]["cells"]}; out = []
    for df, u in sorted(r):
        cand = [(f0 + df, u - s, p) for p, s in PL.items() if 0 <= u - s < 255]
        pick = [c for c in cand if c in mine] or [c for c in cand if c[1] < 251] or cand
        out.append(pick[0])
    return out
CODE, GROUP, NS = {}, {}, {}
for h, v in big.items():
    xs, i, xd, j = map(int, HOP.match(h).groups()); k = (i, j, xd - xs, xd % 8)
    if not cls.get(k): GROUP[h] = "no class code (empty own code, class seen nowhere else)"; continue
    # (31 Dec, Kepler #74 8236410784) a class with fewer than 3 sites has no majority: 2 sites with different codes ->
    # the smaller one if it is a subset of the other, otherwise no class code ("two sites")
    NS[h] = sum(cls[k].values())
    if NS[h] == 2 and len(cls[k]) == 2:
        a, b = sorted(cls[k], key=len)
        if not a < b: GROUP[h] = "no class code (two sites, neither code a subset of the other)"; continue
        m = a
    else: m = cls[k].most_common(1)[0][0]
    CODE[h] = place(h, m)
    GROUP[h] = "class code = own code" if h in own and own[h][1] == m else "own code empty: class code" if h not in own else "own code differs: class code"
# seeded codes
rnd = random.Random(84); names = sorted(CODE)
SEED = {}
for h in rnd.sample(names, 40):
    c = list(CODE[h]); j = rnd.randrange(len(c)); m = (c[j][0] + 1, c[j][1], c[j][2])
    if m in c: m = (c[j][0] - 1, c[j][1], c[j][2])          # (30 Dec 23:15) a move onto another code cell is no wrong code
    if m in c: continue
    c[j] = m; SEED["SWEEPSEED:" + h] = c
corpus = sorted(f[:-len(".route.json")] for f in os.listdir(CORPUS) if f.endswith(".route.json"))
smp = random.Random(84).sample(corpus, 2000)
if not os.path.exists(OUTD + "/always.pkl"):
    acc = None
    for nm in smp:
        r = np.frombuffer(open(os.path.join(CORPUS, nm + ".rbf"), "rb").read(), np.uint8) & ~ZERO
        a = np.unpackbits(r.reshape(-1, 1), axis=1, bitorder="little").astype(np.uint16)
        acc = a if acc is None else acc + a
    pickle.dump(acc, open(OUTD + "/always.pkl", "wb"))
acc = pickle.load(open(OUTD + "/always.pkl", "rb"))
for h in rnd.sample(names, 30):
    if sum(1 for k in SEED if k.startswith("DUALSEED:")) >= 12: break
    c = list(CODE[h]); f0 = min(x[0] for x in c)
    best = None
    # (30 Dec 23:15) the first run found no cell set in > 80% of the sample within +-3 frames: search +-40 frames for the
    # most-often-set non-baseline cell (>= 50% of the sample)
    for f in range(f0 - 40, f0 + 41):
        for b in range(255):
            for p in range(8):
                n = int(acc[32 + f * 255 + b, p])
                if n >= 1000 and not (ZERO[32 + f * 255 + b] >> p) & 1 and (best is None or n > best[1]) and (f, b, p) not in c: best = ((f, b, p), n)
    if not best:                                         # none near: the die's most-often-set non-baseline cells
        cand = [(int(acc[i, p]), (int((i - 32) // 255), int((i - 32) % 255), p)) for i, p in zip(*np.nonzero(acc >= 1000))
                if i >= 32 and not (ZERO[i] >> p) & 1]
        cand.sort(reverse=True); pick = [x for x in cand[:50] if x[1] not in c]
        if pick: best = (pick[rnd.randrange(len(pick))][1], 0)
    if best: j = rnd.randrange(len(c)); c[j] = best[0]; SEED["DUALSEED:" + h] = c
ALL = {**CODE, **SEED}
dest = lambda p: p.split(":")[-1].partition("->")[2]
hopof = lambda p: p.split(":")[-1]
PAIRS = sorted({(dest(p), tuple(b)) for p, c in ALL.items() for b in c}); PI = {x: i for i, x in enumerate(PAIRS)}
BITS = sorted({b for _, b in PAIRS}); BI = {b: i for i, b in enumerate(BITS)}
POS = np.array([32 + f * 255 + y for f, y, _ in BITS]); PLANE = np.array([q for _, _, q in BITS], np.uint8)
PB = np.array([BI[b] for _, b in PAIRS])
BYDEST = collections.defaultdict(list)
for i, (d, _b) in enumerate(PAIRS): BYDEST[d].append(i)
DI = {d: j for j, d in enumerate(sorted(BYDEST))}
HOPS = sorted({hopof(p) for p in ALL}); HI = {h: i for i, h in enumerate(HOPS)}
TESTS = sorted(ALL); TI = {t: i for i, t in enumerate(TESTS)}
TB = [[BI[tuple(b)] for b in ALL[t]] for t in TESTS]
BYHOP = collections.defaultdict(list)
for t in TESTS: BYHOP[hopof(t)].append(TI[t])
probe = set()
for d in [W + "/c10lp-bprobe/out/bprobe_builds", W + "/c10lp-bprobe2/out/bprobe_builds", C + "/out/brepl_builds", C + "/out/nexthop_builds"]:
    for root, _ds, fs in os.walk(d):
        probe |= {f[:-len(".route.json")] for f in fs if f.endswith(".route.json")}
ZB = ((ZERO[POS] >> PLANE) & 1).astype(bool)

def work(chunk):
    drv = np.zeros(len(DI), np.int64); sdrv = np.zeros(len(PAIRS), np.int64); nset = np.zeros(len(BITS), np.int64)
    uses = np.zeros((len(HOPS), 2), np.int64); fullset = np.zeros((len(TESTS), 2), np.int64); n = 0
    for nm in chunk:
        try:
            rj = json.load(open(os.path.join(CORPUS, nm + ".route.json")))
            rbf = np.frombuffer(open(os.path.join(CORPUS, nm + ".rbf"), "rb").read(), np.uint8)
        except (OSError, ValueError): continue
        n += 1; held = 0 if nm in probe else 1
        hops = set()
        for pth in rj.get("paths", {}).values():
            ns = [x[0] for x in pth if isinstance(x, list) and x and isinstance(x[0], str)]
            hops |= {f"{a}->{b}" for a, b in zip(ns, ns[1:])}
        sb = ((rbf[POS] & ~ZERO[POS]) >> PLANE) & 1; raw = (rbf[POS] >> PLANE) & 1
        nset += sb
        for d in {h.partition("->")[2] for h in hops}:
            j = DI.get(d)
            if j is None: continue
            drv[j] += 1
            for i in BYDEST[d]: sdrv[i] += sb[PB[i]]
        for h in hops:
            i = HI.get(h)
            if i is None: continue
            uses[i, 0] += 1; uses[i, 1] += held
            for t in BYHOP[h]:
                if all(raw[b] for b in TB[t]): fullset[t, 0] += 1; fullset[t, 1] += held
    return n, drv, sdrv, nset, uses, fullset

if __name__ == "__main__":
    chunks = [corpus[i::NW * 8] for i in range(NW * 8)]
    tot = None
    with Pool(NW) as pool:
        for r in pool.imap_unordered(work, chunks):
            tot = list(r) if tot is None else [a + b for a, b in zip(tot, r)]
    n, drv, sdrv, nset, uses, fullset = tot
    def dual(t):
        d = dest(t); K = n - drv[DI[d]]; per = []
        for b in ALL[t]:
            b = tuple(b); i = PI[(d, b)]
            if ZB[BI[b]]: per.append({"cell": list(b), "baseline": True}); continue
            per.append({"cell": list(b), "k": int(nset[BI[b]] - sdrv[i]), "K": int(K)})
        live = [p for p in per if not p.get("baseline")]
        mx = max((p["k"] / p["K"] for p in live), default=None) if K else None
        bk = "no live cell" if not live else "K = 0" if not K else "0" if mx == 0 else "(0, 0.1%]" if mx <= 0.001 else "(0.1%, 1%]" if mx <= 0.01 else "(1%, 10%]" if mx <= 0.1 else "> 10%"
        return per, int(K), mx, bk
    res = {}
    for t in TESTS:
        h = hopof(t); u, uh = (int(x) for x in uses[HI[h]]); fs, fh = (int(x) for x in fullset[TI[t]])
        sw = "too few" if u < 3 else "pass" if fs == u else "flag"; swh = "too few" if uh < 3 else "pass" if fh == uh else "flag"
        per, K, mx, bk = dual(t)
        res[t] = {"cells": [list(c) for c in ALL[t]], "group": GROUP.get(t, t.split(":")[0]), "class sites": NS.get(t), "uses": u, "uses all cells set": fs, "sweep": sw,
                  "held-out uses": uh, "held-out all cells set": fh, "held-out sweep": swh, "dual": per, "K": K, "dual max k/K": mx, "dual bucket": bk}
    real = {t: r for t, r in res.items() if ":" not in t}
    S = lambda key, sel=lambda r: True: dict(collections.Counter(r[key] for r in real.values() if sel(r)))
    sa = [r for t, r in res.items() if t.startswith("SWEEPSEED:")]; da = [r for t, r in res.items() if t.startswith("DUALSEED:")]
    swa = [r for r in sa if r["uses"] >= 3]
    summary = {"corpus builds read": int(n), "probe builds (measurement)": len(probe), "hops >= 10 probe uses": len(big),
               "tested (class code placed)": len(real), "groups": dict(collections.Counter(GROUP.values())),
               "sweep (all corpus uses)": S("sweep"), "sweep (held-out uses only)": S("held-out sweep"),
               "sweep by group": {g: S("sweep", lambda r, g=g: r["group"] == g) for g in set(GROUP.values())},
               "dual": S("dual bucket"), "dual cells set in the baseline (excepted)": sum(1 for r in real.values() for p in r["dual"] if p.get("baseline")),
               "tests with K >= 10": sum(1 for r in real.values() if r["K"] >= 10),
               "control A (sweep seeds, >= 3 uses)": f"{sum(r['sweep'] == 'flag' for r in swa)}/{len(swa)} flagged",
               "control B (dual seeds)": f"{sum(1 for r in da if r['dual max k/K'] is not None and r['dual max k/K'] > 0.01)}/{len(da)} > 1%"}
    print(json.dumps(summary, indent=1))
    json.dump({"summary": summary, "tests": res}, open(OUTD + "/corpus_check.json", "w"))
