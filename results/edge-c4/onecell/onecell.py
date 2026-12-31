#!/usr/bin/env python3
"""edge-c4 one-cell codes (31 Dec, Kepler #74 comment 8239173943, 1b; via Tycho): is the high share of one-cell R4 -> C4 /
C4 -> C4 codes selection, or a second cell lost because the measurement removes any cell set in SOME build with the
destination undriven?
Per one-cell class code (row 0: c4drv/chk3; rows 15/20 and row 1: edgec4/chk3_TAG), on corpus half A (the measurement
half): AND over up to 200 uses of the raw bits beyond the baseline in the hop's window (frames of the left LAB column to
the end of the right one, all bytes), WITHOUT the undriven subtraction; for every such cell other than the code cell, its
rate in 300 half-A builds with the destination undriven.  A "lost-cell candidate" = set in 100% of uses and in 1-60% of
the undriven builds.  It "repeats across the class" if, for the hop's class key, the same relative cell (frame - origin,
plane-unrolled byte) is a lost-cell candidate at >= 2 sites (or at every site of a class of 2+).
Control: 20 certified two-cell codes (table export 20dfaa0, status not "not...", R4/C4 -> C4, >= 10 half-A uses in the
same index) with one cell hidden: the scan must list the hidden cell as set in 100% of uses.
   onecell.py TAG OUT.json      TAG = r0 | r15_20 | r1"""
import sys, os, json, gzip, pickle, random, collections, re
from concurrent.futures import ProcessPoolExecutor
W = "/home/kalle/claude-c10lp-workdir"
sys.path[:0] = [W + "/c10lp-brepl/" + d for d in ("lib", "flow", "mapping")]; os.environ["C10LP_GOALD"] = "1"
import numpy as np
import routemap as R
CORPUS = W + "/c10lp/out/fuzz_corpus"; HDR, FB = 32, 255; CAP = 200
PL = {7: 0, 6: 251, 5: 502, 4: 753, 3: 1005, 2: 1257, 1: 1509, 0: 1761}
BASE = np.frombuffer(open(W + "/c10lp-brepl/out/lo_quartus_0000.rbf", "rb").read(), np.uint8)
TAG = sys.argv[1]
IDX = W + "/c4drv/index.pkl" if TAG == "r0" else W + f"/edgec4/index_{TAG}.pkl"
CHK = W + "/c4drv/chk3/corpus_check.json" if TAG == "r0" else W + f"/edgec4/chk3_{TAG}/corpus_check.json"
HOP = re.compile(r"(\w+?)_X(\d+)_Y(\d+)_N0_I(\d+)->(\w+?)_X(\d+)_Y(\d+)_N0_I(\d+)$")
LABS = [x for x in range(0, 45) if R._col_frame(x) is not None]
def width(x):
    if R._col_frame(x) is None: return None
    n = next((c for c in LABS if c > x), None); return (R._col_frame(n) - R._col_frame(x)) if n else None
def key(h):
    k, xs, ys, i, kd, xd, yd, j = HOP.match(h).groups(); xs, ys, i, xd, yd, j = int(xs), int(ys), int(i), int(xd), int(yd), int(j)
    return (k, i, kd, j, xd - xs, yd - ys, yd, xd % 8, R._col_frame(xd) is not None, width(xd))
def org(h):
    xd = int(HOP.match(h).group(6)); f = R._col_frame(xd)
    return f if f is not None else next(R._col_frame(c) for c in range(xd - 1, 0, -1) if R._col_frame(c) is not None) + 35
def rel(h, c): return (c[0] - org(h), c[1] + PL[c[2]])
def kind(h): return h.split("_X")[0] + "->" + h.split("->")[1].split("_X")[0]
T = json.load(open(CHK))["tests"]
ONE = {h: [tuple(c) for c in v["cells"]] for h, v in T.items() if ":" not in h and len(v["cells"]) == 1 and kind(h) in ("R4->C4", "C4->C4")}
TWO = {h: [tuple(c) for c in v["cells"]] for h, v in T.items() if ":" not in h and len(v["cells"]) == 2 and kind(h) in ("R4->C4", "C4->C4")}
CERT = {}
for l in gzip.open(W + "/m9k-run/codes/table_20dfaa0.jsonl.gz", "rt"):
    r = json.loads(l)
    if r["bits"] and len(r["bits"]) == 2 and not r["status"].startswith("not") and kind(r["pip"]) in ("R4->C4", "C4->C4") if HOP.match(r["pip"]) else False:
        CERT[r["pip"]] = [tuple(b) for b in r["bits"]]
def window(h):
    xd = int(HOP.match(h).group(6))
    lf = next((R._col_frame(c) for c in range(xd - 1, 0, -1) if R._col_frame(c) is not None), org(h))
    rf = next((R._col_frame(c) for c in range(xd + 1, 45) if R._col_frame(c) is not None), org(h))
    return lf, rf + 35
def rd(nm): return np.frombuffer(open(os.path.join(CORPUS, nm + ".rbf"), "rb").read(), np.uint8)
def work(args):
    hs, B_names, users, und, codes = args
    acc = {}; byb = collections.defaultdict(list)
    for h in hs:
        for i in users[h]: byb[i].append(h)
    W_ = {h: window(h) for h in hs}
    for i in byb:
        a = rd(B_names[i]) & ~BASE
        for h in byb[i]:
            f0, f1 = W_[h]; w = a[HDR + f0 * FB: HDR + f1 * FB]
            acc[h] = w.copy() if h not in acc else acc[h] & w
    cand = {}
    for h, a in acc.items():
        f0, f1 = W_[h]
        fb = np.unpackbits(a.reshape(f1 - f0, FB, 1), axis=2, bitorder="little").astype(bool)
        cand[h] = [(int(f0 + f), int(b), int(p)) for f, b, p in zip(*np.nonzero(fb)) if b < 253 and (int(f0 + f), int(b), int(p)) not in codes[h]]
    cnt = {h: collections.Counter() for h in hs}; byu = collections.defaultdict(list)
    for h in hs:
        for i in und[h]: byu[i].append(h)
    for i in byu:
        r = rd(B_names[i])
        for h in byu[i]:
            for c in cand[h]:
                if (r[HDR + c[0] * FB + c[1]] >> c[2]) & 1: cnt[h][c] += 1
    return {h: {"uses": len(users[h]), "undriven": len(und[h]), "set in every use": [[list(c), cnt[h][c]] for c in cand[h]]} for h in hs}
if __name__ == "__main__":
    B = pickle.load(open(IDX, "rb")); names = [b[0] for b in B]
    A = [i for i, b in enumerate(B) if b[1] == "A"]
    users = collections.defaultdict(list)
    for i in A:
        for h in B[i][2]: users[h].append(i)
    rnd = random.Random(8239)
    ctl = [h for h in sorted(CERT) if len(users.get(h, ())) >= 10]
    ctl = rnd.sample(ctl, min(20, len(ctl)))
    codes = {h: set(ONE[h]) for h in ONE}; hidden = {}
    for h in ctl:
        c = list(CERT[h]); j = rnd.randrange(2); hidden[h] = c[j]; codes["CTL:" + h] = {c[1 - j]}
    for h in ctl: users["CTL:" + h] = users[h]
    hs = sorted(codes)
    for h in hs:
        if len(users[h]) > CAP: users[h] = sorted(rnd.sample(users[h], CAP))
    pool = rnd.sample(A, 900); dset = {i: set(B[i][3]) for i in pool}
    und = {h: [i for i in pool if h.split(":")[-1].split("->")[1] not in dset[i]][:300] for h in hs}
    # the hop name inside work() must parse: strip the CTL: prefix there via a mapping
    real = {h: h.split(":")[-1] for h in hs}
    global_window = None
    chunks = [hs[i::24] for i in range(24)]
    res = {}
    def remap(ch): return ([real[h] if not h.startswith("CTL:") else h for h in ch])
    with ProcessPoolExecutor(int(os.environ.get("NW", "6"))) as ex:
        futs = [ex.submit(work, ([h.split(":")[-1] for h in ch], names, {h.split(":")[-1]: users[h] for h in ch},
                                 {h.split(":")[-1]: und[h] for h in ch}, {h.split(":")[-1]: codes[h] for h in ch})) for ch in [[h for h in c if not h.startswith("CTL:")] for c in chunks]]
        futc = ex.submit(work, (ctl, names, {h: users["CTL:" + h] for h in ctl}, {h: und["CTL:" + h] for h in ctl}, {h: codes["CTL:" + h] for h in ctl}))
        for f in futs: res.update(f.result())
        rc = futc.result()
    # lost-cell candidates and class repetition
    lost = {}
    for h, v in res.items():
        n = v["undriven"]
        lost[h] = [(tuple(c), k) for c, k in v["set in every use"] if n and 0.01 <= k / n <= 0.60]
        v["lost-cell candidates (100% of uses, 1-60% undriven)"] = [[list(c), k] for c, k in lost[h]]
    bycls = collections.defaultdict(lambda: collections.defaultdict(set)); members = collections.defaultdict(set)
    for h in res:
        k = key(h); members[k].add(h)
        for c, _k in lost[h]: bycls[k][rel(h, c)].add(h)
    summ = collections.Counter()
    for h, v in res.items():
        k = key(h); rep = [r for r, s in bycls[k].items() if h in s and (len(s) >= 2 or len(members[k]) == 1)]
        full = [r for r, s in bycls[k].items() if h in s and len(members[k]) >= 2 and s == members[k]]
        v["repeating across the class"] = [list(r) for r in rep]; v["at every site of the class"] = [list(r) for r in full]
        v["class sites"] = len(members[k])
        summ[(kind(h), "lost cell repeats across the class" if rep else "candidate at one site only" if lost[h] else "no candidate")] += 1
    ctlres = {h: {"hidden": list(hidden[h]), "found at 100% of uses": any(tuple(c) == hidden[h] for c, _k in rc[h]["set in every use"]),
                  "its undriven count": next((k for c, k in rc[h]["set in every use"] if tuple(c) == hidden[h]), None), "undriven": rc[h]["undriven"]} for h in ctl}
    S = {"tag": TAG, "one-cell R4/C4 -> C4 codes": len(res), "two-cell codes (same kinds)": len(TWO),
         "by kind and outcome": {f"{a}: {b}": n for (a, b), n in sorted(summ.items())},
         "control (hidden cell of a certified two-cell code found at 100% of uses)": f"{sum(v['found at 100% of uses'] for v in ctlres.values())}/{len(ctlres)}"}
    print(json.dumps(S, indent=1))
    json.dump({"_what": __doc__, "summary": S, "control": ctlres, "hops": res}, open(sys.argv[2], "w"), indent=0)
