#!/usr/bin/env python3
"""RAM inputs (#106, Tycho 31 Dec), a copy of m9kport/inhold.py: codes from m9kcodes_in.py on the even-seed ramp builds (routes/A), 2-cell codes only, tested on the odd seeds (routes/B).
(original:) m9kport step 5 input (31 Dec): the M9K INPUT-side codes (hops into the block's local lines and control inputs) on the
8,624 m9k-holdout builds, which no input-side measurement used (they are used up for this as well now).
Codes: m9k-contrast step 1 "codes after (a) and (b)" (measurement builds), replaced by the contrast result where the pilot /
LL run made a 3+ cell code regular (v3 rule; "evidence" weaker marked).  Only codes of 1-2 cells are tested.
Sweep: every code cell set in every holdout use (>= 3 uses).  Dual: per cell k/K over holdout builds of ALL sites with the
destination undriven (raw bits beyond the baseline).  passed = sweep pass and dual 0.   inhold.py OUT.json"""
import sys, os, json, gzip, glob, collections
import numpy as np
W = "/home/kalle/claude-c10lp-workdir"; HDR, FB = 32, 255
sys.path.insert(0, W + "/m9kread"); os.environ["C10LP_GOALD"] = "1"; _a = sys.argv; sys.argv = ["x"]; import read1; sys.argv = _a
codes = {h: {"cells": v["cells"], "source": "ram codes (even seeds)"} for h, v in json.load(open(sys.argv[2]))["hops"].items()}
codes = {h: v for h, v in codes.items() if len(v["cells"]) == 2}
HOLD = [("/home/kalle/claude-c10lp-workdir/ram106-run/routes/B", "/home/kalle/claude-c10lp-workdir/c10lp-ram106/out/builds"), ("/home/kalle/claude-c10lp-workdir/ram106-run/routes/gB", "/home/kalle/claude-c10lp-workdir/ram106-run/force2"), ("/home/kalle/claude-c10lp-workdir/ram106-run/routes/fB", "/home/kalle/claude-c10lp-workdir/ram106-run/force")]
BASE = np.frombuffer(open(W + "/c10lp-brepl/out/lo_quartus_0000.rbf", "rb").read(), np.uint8)
os.chdir(W + "/c10lp-m9kread")
rb, dst = [], []; uses = collections.defaultdict(list)
for d_, wk in HOLD:
    for f in sorted(glob.glob(d_ + "/*.route.json")):
        d = json.load(open(f)); i = len(rb); ds = set()
        for p in d["paths"].values():
            ns = [n[0] for n in p]
            for a, b in zip(ns, ns[1:]):
                ds.add(b)
                if f"{a}->{b}" in codes: uses[f"{a}->{b}"].append(i)
        rb.append(read1.rbf_of(f, wk, d)); dst.append(ds)
H = np.stack([np.frombuffer(open(p, "rb").read(), np.uint8) for p in rb])
res = {}; tab = collections.Counter()
for h, v in codes.items():
    c = [tuple(x) for x in v["cells"]]; d = h.split("->")[1]; U = uses.get(h, [])
    pos = np.array([HDR + x[0] * FB + x[1] for x in c]); pl = np.array([x[2] for x in c], np.uint8)
    full = int(((H[np.ix_(U, pos)] >> pl) & 1).all(axis=1).sum()) if U else 0
    sw = "too few" if len(U) < 3 else "pass" if full == len(U) else "flag"
    und = np.array([i for i in range(len(rb)) if d not in dst[i]])
    k = (((H[np.ix_(und, pos)] >> pl) & 1).sum(axis=0)) if len(und) else None
    live = [int(x) for x, q, p in zip(k, pos, pl) if not (BASE[q] >> p) & 1] if k is not None else []
    mx = max(live) / len(und) if live and len(und) else None
    ok = sw == "pass" and mx == 0
    res[h] = {**v, "holdout uses": len(U), "sweep": sw, "dual K": int(len(und)), "dual max k/K": mx, "passed": ok}
    tab[(h.split("->")[1].split("_X")[0], "passed" if ok else sw if sw != "pass" else "dual > 0" if mx else "no live cell / K 0")] += 1
summary = {f"{a}: {b}": n for (a, b), n in sorted(tab.items())}
print(json.dumps(summary, indent=1))
json.dump({"_what": __doc__, "summary": summary, "codes": res}, open(sys.argv[1], "w"), indent=0)
