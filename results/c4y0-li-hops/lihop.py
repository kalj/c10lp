#!/usr/bin/env python3
"""#84 coverage (coordinator 30 Dec 22:3x): codes of the uncoded C4_X*_Y0 -> LOCAL_INTERCONNECT_X*_Y1 hops, measured from the
probe builds already made (border probes c10lp-bprobe/bprobe2, replication + next-hop test c10lp-brepl), as mapping/m9kcodes.py:
per hop, the window cells set in EVERY build that uses it, minus those set in ANY of up to 300 builds where the destination
line is undriven; baseline removed.  Window: the frames from the nearest LAB column left of the destination column to the end of the nearest one right of it, plane-unrolled rows
[0, 374) (the I/O row band through row 4; the next-hop test's cells sit at unrolled 30..86).
Controls: A, a fake hop of builds where the destination is undriven (left out of its undriven set) must come out empty;
B, the most-used other source into the same line with a non-empty code must differ.  Local; only codes and counts leave.
  python3 lihop.py index|measure"""
import sys, os, json, glob, re, random, collections, pickle
from concurrent.futures import ProcessPoolExecutor
C = "/home/kalle/claude-c10lp-workdir/c10lp-brepl"; os.chdir(C); sys.path[:0] = ["lib", "flow", "mapping"]; os.environ["C10LP_GOALD"] = "1"
import numpy as np
import routemap as R
D = "/home/kalle/claude-c10lp-workdir/lihop"; HDR, FB = 32, 255
DIRS = ["/home/kalle/claude-c10lp-workdir/c10lp-bprobe/out/bprobe_builds", "/home/kalle/claude-c10lp-workdir/c10lp-bprobe2/out/bprobe_builds",
        C + "/out/brepl_builds", C + "/out/nexthop_builds"]
HOP = re.compile(r"^C4_X(\d+)_Y0_N0_I\d+->LOCAL_INTERCONNECT_X(\d+)_Y1_N0_I\d+$")
LI1 = re.compile(r"^LOCAL_INTERCONNECT_X(\d+)_Y1_")
U0, U1 = 0, 374

def scan(fn):
    try: d = json.load(open(fn))
    except Exception: return None
    hops, dst = set(), set()
    for p in (d.get("paths") or {}).values():
        ns = [n if isinstance(n, str) else n[0] for n in p]
        for a, b in zip(ns, ns[1:]):
            if LI1.match(b): dst.add(b)
            if HOP.match(f"{a}->{b}"): hops.add(f"{a}->{b}")
    rbf = fn[:-len(".route.json")] + ".rbf"
    return (rbf, sorted(hops), sorted(dst)) if os.path.exists(rbf) else None

def index():
    fs = sorted(f for d in DIRS for f in glob.glob(d + "/**/*.route.json", recursive=True))
    with ProcessPoolExecutor(8) as ex: B = [b for b in ex.map(scan, fs, chunksize=200) if b]
    pickle.dump(B, open(D + "/index.pkl", "wb"))
    u = collections.Counter(h for b in B for h in b[1])
    print(len(fs), "route records,", len(B), "with .rbf;", len(u), "C4 Y0 -> LI Y1 hops used,", sum(1 for n in u.values() if n >= 3), "with >= 3 uses", flush=True)

base = np.frombuffer(open("out/lo_quartus_0000.rbf", "rb").read(), np.uint8)
PL = {7: 0, 6: 251, 5: 502, 4: 753, 3: 1005, 2: 1257, 1: 1509, 0: 1761}
MASK = np.zeros((FB, 8), bool)
for p, s in PL.items():
    for b in range(FB):
        if U0 <= b + s < U1: MASK[b, p] = True

def column(x):
    B = pickle.load(open(D + "/index.pkl", "rb"))
    # the nearest LAB column on each side (30 Dec 22:5x: next to the non-LAB columns 13 / 18 / 25 / 34 the first window,
    # x-1..x+1 by LAB frames only, missed the frames between; 127 codes came out empty there, all on lines I15-I37)
    if R._col_frame(x) is None: return {}, {}, {}
    lf = next((R._col_frame(c) for c in range(x - 1, 0, -1) if R._col_frame(c) is not None), R._col_frame(x))
    rf = next((R._col_frame(c) for c in range(x + 1, 42) if R._col_frame(c) is not None), R._col_frame(x))
    f0, f1 = lf, rf + 35
    users = collections.defaultdict(list)
    for i, (rb, hs, ds) in enumerate(B):
        for h in hs:
            if int(HOP.match(h).group(2)) == x: users[h].append(i)
    if not users: return {}, {}, {}
    rnd = random.Random(84 + x); pool = rnd.sample(range(len(B)), min(600, len(B)))
    need = sorted(set(pool) | {i for l in users.values() for i in l}); cache = {}
    for i in need:
        with open(B[i][0], "rb") as f: f.seek(HDR + f0 * FB); a = np.frombuffer(f.read((f1 - f0) * FB), np.uint8)
        cache[i] = a & ~base[HDR + f0 * FB: HDR + f1 * FB]
    dset = [set(b[2]) for b in B]
    def meas(idx, v, excl=frozenset()):
        und = [i for i in pool if v not in dset[i] and i not in excl][:300]
        inter = np.bitwise_and.reduce(np.stack([cache[i] for i in idx]), axis=0)
        if und: inter = inter & ~np.bitwise_or.reduce(np.stack([cache[i] for i in und]), axis=0)
        c = np.unpackbits(inter.reshape(f1 - f0, FB, 1), axis=2, bitorder="little").astype(bool) & MASK[None]
        return sorted((int(f0 + f), int(b), int(p)) for f, b, p in zip(*np.nonzero(c))), len(und)
    res = {}
    for h, idx in users.items():
        cells, nu = meas(idx, h.split("->")[1]); res[h] = {"uses": len(idx), "undriven": nu, "cells": cells}
    ctl, oth = {}, {}
    cands = sorted(h for h in res if res[h]["uses"] >= 10)
    for h in random.Random(84 + x).sample(cands, min(2, len(cands))):
        v = h.split("->")[1]; und = [i for i in pool if v not in dset[i]]
        if len(und) < 20: continue
        idx = random.Random(h).sample(und, min(res[h]["uses"], len(und) // 2))
        cells, nu = meas(idx, v, frozenset(idx)); ctl["CONTROL:" + h] = {"uses": len(idx), "undriven": nu, "cells": cells}
    byd = collections.defaultdict(list)
    for h in res: byd[h.split("->")[1]].append(h)
    for h in random.Random(84 + x).sample([h for h in cands if res[h]["cells"]], min(2, len([h for h in cands if res[h]["cells"]]))):
        o = [k for k in byd[h.split("->")[1]] if k != h and res[k]["uses"] >= 3 and res[k]["cells"]]
        if o:
            k = max(o, key=lambda q: res[q]["uses"]); oth["OTHER:" + h] = {"other": k, "uses": res[k]["uses"], "differs": res[k]["cells"] != res[h]["cells"]}
    return res, ctl, oth

def measure():
    res, ctl, oth = {}, {}, {}
    with ProcessPoolExecutor(6) as ex:
        for x, (r, c, o) in zip(range(1, 41), ex.map(column, range(1, 41))):
            res.update(r); ctl.update(c); oth.update(o); print("X", x, len(r), "hops", flush=True)
    okA = all(not c["cells"] for c in ctl.values()); okB = all(c["differs"] for c in oth.values())
    print(len(res), "hops; control A", "PASS" if okA else "FAIL", f"({len(ctl)}: sizes {[len(c['cells']) for c in ctl.values()]})",
          "| control B", "PASS" if okB else "FAIL", f"{sum(c['differs'] for c in oth.values())}/{len(oth)}")
    sz = collections.Counter((("uses>=10" if v["uses"] >= 10 else "uses 3-9" if v["uses"] >= 3 else "uses 1-2"), min(len(v["cells"]), 5)) for v in res.values())
    print("code sizes (5 = 5+):", sorted(sz.items()))
    json.dump({"hops": res, "control": ctl, "other_source": oth, "control_pass": okA and okB}, open(D + "/lihop_codes.json", "w"))
{"index": index, "measure": measure}[sys.argv[1]]()
