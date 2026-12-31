#!/usr/bin/env python3
"""Tycho 31 Dec (m9kblock read from F[X]-11, the block starts at F[X]-16): on all measurement + m9k-holdout builds, the
full state (not beyond the baseline) of every cell at offsets frames -16..-12, rows -70..10 (m9kblock.cell) at all 56
sites.  Per offset: set count in the USED block (the build's own site) and at the 55 UNUSED sites.  Reported: (-13,-29);
every offset whose state is the same in all used blocks and different in (nearly) all unused ones; and offsets set in
some used blocks but not all (per layout).   lowband.py OUT.json"""
import sys, os, json, glob, pickle, collections
import numpy as np
from concurrent.futures import ProcessPoolExecutor
W = "/home/kalle/claude-c10lp-workdir"
sys.path.insert(0, W + "/m9kread"); os.environ["C10LP_GOALD"] = "1"; _a = sys.argv; sys.argv = ["x"]; import read1; sys.argv = _a
M = read1.M
OFF = [(f, r) for f in range(-16, -11) for r in range(-70, 11)]
SITES = sorted({r["site"] for r in pickle.load(open(W + "/m9kread/all2.pkl", "rb"))})
IDX = np.zeros((len(SITES), len(OFF)), np.int64); SH = np.zeros((len(SITES), len(OFF)), np.uint8); OK = np.zeros((len(SITES), len(OFF)), bool)
for si, s in enumerate(SITES):
    for oi, o in enumerate(OFF):
        try: c = M.cell(s, o)
        except KeyError: c = None
        if c is not None: IDX[si, oi] = 32 + c[0] * 255 + c[1]; SH[si, oi] = c[2]; OK[si, oi] = True
HOLD = [(W + "/c10lp-m9kh/out/m9kroutes2h", W + "/c10lp-m9kh/out/tmp/rcf_m9k2h"), (W + "/c10lp-m9kh/out/m9kroutes2ph", W + "/c10lp-m9kh/out/tmp/rcf_m9kph")]
def one(args):
    f, wk = args
    d = json.load(open(f)); rb = read1.rbf_of(f, wk, d)
    if not rb: return None
    b = np.frombuffer(open(rb, "rb").read(), np.uint8)
    bits = (b[IDX] >> SH) & 1
    return d["design"].split(":")[2], d["design"].split(":")[1], bits.astype(np.int64)
if __name__ == "__main__":
    os.chdir(W + "/c10lp-m9kread")
    jobs = [(f, wk) for d_, wk in read1.SRC + HOLD for f in sorted(glob.glob(d_ + "/*.route.json"))]
    used = np.zeros(len(OFF), np.int64); unused = np.zeros(len(OFF), np.int64); nU = 0; nN = 0
    bylay = collections.defaultdict(lambda: [np.zeros(len(OFF), np.int64), 0])
    with ProcessPoolExecutor(12) as ex:
        for r in ex.map(one, jobs, chunksize=50):
            if r is None: continue
            s, ly, bits = r; si = SITES.index(s)
            used += bits[si]; nU += 1; bylay[ly][0] += bits[si]; bylay[ly][1] += 1
            unused += bits.sum(axis=0) - bits[si]; nN += len(SITES) - 1
    valid = OK.all(axis=0)
    rows = []
    for oi, o in enumerate(OFF):
        if not valid[oi]: continue
        u, n = int(used[oi]), int(unused[oi])
        if (u == 0 and n >= 0.99 * nN) or (u == nU and n <= 0.01 * nN):
            rows.append({"offset": list(o), "used set": f"{u}/{nU}", "unused set": f"{n}/{nN}"})
    part = [{"offset": list(o), "used set": f"{int(used[oi])}/{nU}", "unused set": f"{int(unused[oi])}/{nN}",
             "by layout": {ly: f"{int(v[0][oi])}/{v[1]}" for ly, v in sorted(bylay.items())}}
            for oi, o in enumerate(OFF) if valid[oi] and 0 < used[oi] < nU]
    t = OFF.index((-13, -29))
    out = {"builds": nU, "unused site-builds": nN, "(-13,-29)": {"used set": f"{int(used[t])}/{nU}", "unused set": f"{int(unused[t])}/{nN}"},
           "same in all used blocks, different in (>= 99%) unused": rows, "set in some used blocks only": part,
           "constant everywhere (set)": [list(o) for oi, o in enumerate(OFF) if valid[oi] and used[oi] == nU and unused[oi] == nN]}
    print(json.dumps({k: v for k, v in out.items() if k != "set in some used blocks only"}, indent=0)); print("set in some used blocks only:", len(part))
    json.dump(out, open(_a[1], "w"), indent=0)
