#!/usr/bin/env python3
"""Index of the 17,248 M9K builds for the input-side analysis (#106): per build its site, layout, seed, all hops,
destinations, and the window bytes of its own block column (frames of the LAB column left of the block through the end
of the LAB column right of it, all 255 bytes), baseline removed.  Local only."""
import json, glob, os, sys, pickle
import numpy as np
from concurrent.futures import ProcessPoolExecutor
W = "/home/kalle/claude-c10lp-workdir"; os.chdir(W + "/c10lp-m9kh"); sys.path[:0] = ["lib", "flow", "mapping"]; os.environ["C10LP_GOALD"] = "1"
import routemap as R
SRC = [(W + "/c10lp-m9k/out/m9kroutes2", W + "/c10lp-m9k/out/tmp/rcf_m9k2"), (W + "/c10lp-m9kp/out/m9kroutes2p", W + "/c10lp-m9kp/out/tmp/rcf_m9kp")]
COL = {13: (R._col_frame(12), R._col_frame(14) + 35), 25: (R._col_frame(24), R._col_frame(26) + 35)}
BASE = np.frombuffer(open("out/lo_quartus_0000.rbf", "rb").read(), np.uint8)
def one(a):
    f, work = a; d = json.load(open(f)); _, l, s, r = d["design"].split(":")[:4]
    names = ([d["build"] + ".rbf"] if "build" in d else []) + ([f"c10_016__rom2-{l}-{s}-{r}__{d['pins']}.rbf"] if "pins" in d else [])
    rb = next((os.path.join(work, n) for n in names if os.path.exists(os.path.join(work, n))), None)
    if not rb: return None
    hops, dsts = set(), set()
    for p in d["paths"].values():
        ns = [n[0] for n in p]
        for x, y in zip(ns, ns[1:]): hops.add(f"{x}->{y}"); dsts.add(y)
    x = int(s.split("_")[0][1:]); f0, f1 = COL[x]
    with open(rb, "rb") as fh: fh.seek(32 + f0 * 255); b = np.frombuffer(fh.read((f1 - f0) * 255), np.uint8)
    return {"site": s, "layout": l, "seed": r, "kind": "rom2p" if "2p" in f else "rom2", "hops": hops, "dsts": dsts,
            "win": (b & ~BASE[32 + f0 * 255: 32 + f1 * 255]).copy(), "f0": f0}
fs = [(f, w) for d, w in SRC for f in sorted(glob.glob(d + "/*.route.json"))]
with ProcessPoolExecutor(4) as ex: B = [b for b in ex.map(one, fs, chunksize=100) if b]
print(len(fs), "records,", len(B), "with .rbf", flush=True)
pickle.dump({"builds": B, "col": COL}, open(W + "/m9kin/index.pkl", "wb"), protocol=4)
