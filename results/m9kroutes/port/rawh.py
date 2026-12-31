#!/usr/bin/env python3
"""m9kport step 3 input: the m9k-holdout builds (8,624; c10lp-m9kh, fresh seeds; not used by any input-side measurement -
from now on used up for the address ports too): per build site, layout, {logical port: line} of every address net
(PORTAADDR[k] <- last LOCAL_INTERCONNECT node), and the raw region bits beyond the baseline (as rawreg.py).
   rawh.py OUT.pkl [workers]"""
import sys, os, json, pickle, glob, re
from concurrent.futures import ProcessPoolExecutor
sys.path.insert(0, "/home/kalle/claude-c10lp-workdir/m9kport")
import rawreg
W = "/home/kalle/claude-c10lp-workdir"
SRC = [(W + "/c10lp-m9kh/out/m9kroutes2h", W + "/c10lp-m9kh/out/tmp/rcf_m9k2h"), (W + "/c10lp-m9kh/out/m9kroutes2ph", W + "/c10lp-m9kh/out/tmp/rcf_m9kph")]
def one(a):
    f, wk = a; d = json.load(open(f)); _, l, s, r = d["design"].split(":")[:4]
    rb = rawreg.read1.rbf_of(f, wk, d)
    if not rb: return None
    b = open(rb, "rb").read(); on = set()
    for o, c in rawreg.cells(s):
        if c is None: continue
        i = 32 + c[0] * 255 + c[1]
        if (b[i] >> c[2]) & 1 and not (rawreg.BASE[i] >> c[2]) & 1: on.add(o)
    pl = {}
    for k, v in d["dests"].items():
        m = re.match(r"PORTAADDR\[(\d+)\]", v[1] or "")
        if m and d["paths"].get(k) and d["paths"][k][-1][0].startswith("LOCAL_INTERCONNECT"): pl[int(m[1])] = int(d["paths"][k][-1][0].rsplit("_I", 1)[1])
    return {"f": os.path.basename(f), "site": s, "layout": "18x512" if l == "9x512" and False else l, "ports": pl, "raw": on}
if __name__ == "__main__":
    os.chdir(W + "/c10lp-m9kread")
    fs = [(f, w) for d, w in SRC for f in sorted(glob.glob(d + "/*.route.json"))]
    with ProcessPoolExecutor(int(sys.argv[2]) if len(sys.argv) > 2 else 8) as ex: out = [x for x in ex.map(one, fs, chunksize=50) if x]
    pickle.dump(out, open(sys.argv[1], "wb")); print(len(fs), "records,", len(out), "read")
