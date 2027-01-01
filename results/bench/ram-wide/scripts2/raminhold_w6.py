#!/usr/bin/env python3
# (_w6: ram-wide part 2, 1 Jan: a copy with the 2,400 36x256 rampw builds added, routes wA measure / wB held out; nothing else changed)
"""(raminhold5: raminhold4 on the route set of the pushed X13 file (routes/s*: copies of the files older than 2027-01-01 00:43:30; reproduces c3x13_codes_in.json exactly) + the top-up; raminhold3 + the X13_Y11 top-up builds, routes/tA (measure) and tB (holdout), c10lp-rn106, 1 Jan) (raminhold3: + 3-cell write-enable codes, Tycho 1 Jan) RAM inputs (#106, Tycho 31 Dec), a copy of m9kport/inhold.py: codes from m9kcodes_in.py on the even-seed ramp builds (routes/A), 2-cell codes only, tested on the odd seeds (routes/B).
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
# Tycho 1 Jan: write enable LI -> M4K_LEFT_CONTROL_INPUT I11 is tested as THREE cells: the site's selection cell (-7,-31) (common
# to every WE line of the site; here the cell most WE codes of the site share) + the line's row and group cells.
import re as _re
WEC = {h: v for h, v in codes.items() if "M4K_LEFT_CONTROL_INPUT" in h and h.endswith("_I11")}
SEL = {}
for _s in {_re.search(r"CONTROL_INPUT_(X\d+_Y\d+)", h)[1] for h in WEC}:
    _c = collections.Counter(tuple(x) for h, v in WEC.items() if _s in h for x in v["cells"]); SEL[_s] = _c.most_common(1)[0][0]
def selcell(h): return SEL.get(_re.search(r"CONTROL_INPUT_(X\d+_Y\d+)", h)[1]) if h in WEC else None
codes = {h: v for h, v in codes.items() if len(v["cells"]) == 2 or (len(v["cells"]) == 3 and selcell(h) in map(tuple, v["cells"]))}
for h, v in codes.items():
    if len(v["cells"]) == 3: v["source"] = "ram codes (even seeds), write enable: selection cell + line row + group (Tycho 1 Jan)"
print("selection cells:", SEL, "; 3-cell WE codes:", sum(len(v["cells"]) == 3 for v in codes.values()), flush=True)
HOLD = [("/home/kalle/claude-c10lp-workdir/ram106-run/routes/sB", "/home/kalle/claude-c10lp-workdir/c10lp-ram106/out/builds"), ("/home/kalle/claude-c10lp-workdir/ram106-run/routes/sgB", "/home/kalle/claude-c10lp-workdir/ram106-run/force2"), ("/home/kalle/claude-c10lp-workdir/ram106-run/routes/sfB", "/home/kalle/claude-c10lp-workdir/ram106-run/force"), ("/home/kalle/claude-c10lp-workdir/ram106-run/routes/tB", "/home/kalle/claude-c10lp-workdir/c10lp-rn106/out/builds"), ("/home/kalle/claude-c10lp-workdir/rw106-run/routes/wB", "/home/kalle/claude-c10lp-workdir/c10lp-rw106/out/builds")]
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
    if len(c) == 3:   # dual: every cell with no route into I11 at all (the row and group cells are I11's own mux cells: other lines
                      # in the same row or group set them, so 'line undriven' is the wrong K; checked 1 Jan)
        L = h.split("->")[0]; undL = np.array([i for i in range(len(rb)) if L not in dst[i]]); sc = selcell(h); rates = []
        for x, q, p in zip(c, pos, pl):
            uu = und
            if (BASE[q] >> p) & 1 or not len(uu): continue
            rates.append(int(((H[uu, q] >> p) & 1).sum()) / len(uu))
        mx = max(rates) if rates else None
        v = {**v, "dual K (no route into I11)": int(len(und))}
    else:
        k = (((H[np.ix_(und, pos)] >> pl) & 1).sum(axis=0)) if len(und) else None
        live = [int(x) for x, q, p in zip(k, pos, pl) if not (BASE[q] >> p) & 1] if k is not None else []
        mx = max(live) / len(und) if live and len(und) else None
    ok = sw == "pass" and mx == 0
    res[h] = {**v, "holdout uses": len(U), "sweep": sw, "dual K": int(len(und)), "dual max k/K": mx, "passed": ok}
    tab[(h.split("->")[1].split("_X")[0], "passed" if ok else sw if sw != "pass" else "dual > 0" if mx else "no live cell / K 0")] += 1
summary = {f"{a}: {b}": n for (a, b), n in sorted(tab.items())}
print(json.dumps(summary, indent=1))
json.dump({"_what": __doc__, "summary": summary, "codes": res}, open(sys.argv[1], "w"), indent=0)
