#!/usr/bin/env python3
"""m9k-read (#106 criterion 3), step 1 + 2 data: lib/m9kblock.read() on the 17,248 M9K measurement builds (the
m9k-holdout builds are not used).  Per build: words vs xdev.rom_words, layout, problems; the unnamed bits minus the cells
of the build's routed hops (table export 20dfaa0, every PIP with bits, plus the M9K output codes and the input codes
after step 1 of m9k-contrast), as offsets (frame - F[X], unrolled - ROW[Y]'s).  Local.
  python3 read1.py OUT [N] [WORKERS]"""
import json, glob, os, sys, gzip, pickle, collections
from concurrent.futures import ProcessPoolExecutor
W = "/home/kalle/claude-c10lp-workdir"; os.chdir(W + "/c10lp-m9kread"); sys.path[:0] = ["lib", "flow", "mapping"]
import m9kblock as M, m9kpatch, lutpos, xdev
A = sys.argv[1:] if __name__ == "__main__" else []
OUT = A[0] if A else None; N = int(A[1]) if len(A) > 1 else 0; WK = int(A[2]) if len(A) > 2 else 6
import re
SRC = [(W + "/c10lp-m9k/out/m9kroutes2", W + "/c10lp-m9k/out/tmp/rcf_m9k2"), (W + "/c10lp-m9kp/out/m9kroutes2p", W + "/c10lp-m9kp/out/tmp/rcf_m9kp")]
CODES = None
def codes():
    global CODES
    if CODES is None:
        c = {}
        for line in gzip.open(W + "/m9k-run/codes/table_20dfaa0.jsonl.gz", "rt"):
            r = json.loads(line)
            if r["bits"]: c[r["pip"]] = [tuple(b) for b in r["bits"]]
        for h, v in json.load(gzip.open(W + "/m9kh-run/m9k_codes_out_own.json.gz", "rt")).items(): c[h] = [tuple(x) for x in v["cells"]]
        s = json.load(open(W + "/m9kin/contrast/step1.json"))
        for h, v in s["codes after (a) and (b)"].items(): c[h] = [tuple(x) for x in v["cells"]]
        for h, v in s["rule 2"].items(): c[h] = [tuple(x) for x in v["cells"]]   # (class code placement not needed: cells are a superset)
        CODES = c
    return CODES
def rbf_of(f, work, d):
    _, l, s, r = d["design"].split(":")[:4]
    names = ([d["build"] + ".rbf"] if "build" in d else []) + ([f"c10_016__rom2-{l}-{s}-{r}__{d['pins']}.rbf"] if "pins" in d else [])
    return next((os.path.join(work, n) for n in names if os.path.exists(os.path.join(work, n))), None)
def one(a):
    f, work = a; d = json.load(open(f)); _, l, s, r = d["design"].split(":")[:4]
    rb = rbf_of(f, work, d)
    if not rb: return None
    rbf = open(rb, "rb").read(); w, dp = map(int, l.split("x"))
    res = M.read(rbf, s)
    want = xdev.rom_words(r, w, dp); lay = (18, 512) if (w, dp) == (9, 512) else (w, dp)
    hops = sorted({f"{x[0]}->{y[0]}" for p in d["paths"].values() for x, y in zip(p, p[1:])})
    C = codes(); rc = {c for h in hops for c in C.get(h, ())}
    x, y = M._site(s); f0 = m9kpatch.F[x]; o = M._origin(y)
    left = [(c[0] - f0, c[1] + lutpos.PLANE_START[c[2]] - o) for c in res["unknown"] if tuple(c) not in rc]
    cfg = [p for p in res["problems"] if "without a name" not in p]
    rcl = sorted({("I" + h.rsplit("_I", 1)[1]) if "CONTROL_INPUT" in h else "BUF" for h in hops
                  if re.search(rf"->(M4K_LEFT_CONTROL_INPUT_X{x}_Y{y}_N0_I[01]|BLK_CLK_BUF_X{x}_Y{y}_N0_I[0-9]+)$", h)})
    c517 = M.cell(s, (-5, -17)); u517 = tuple(c517) in {tuple(c) for c in res["unknown"]}
    return {"f": os.path.basename(f), "site": s, "layout": l, "seed": r, "words ok": res["words"] == want, "layout ok": res["layout"] == lay,
            "config problems": cfg, "clock": res.get("clock"), "route clock": rcl, "(-5,-17) unknown": u517, "(-5,-17) owned by a route code": u517 and tuple(c517) in rc, "unknown": len(res["unknown"]), "left": left, "hops": [h for h in hops if any(k in h for k in (f"_X{x}_", f"_X{x-1}_", f"_X{x+1}_"))]}
if __name__ == "__main__":
    fs = [(f, w) for d, w in SRC for f in sorted(glob.glob(d + "/*.route.json"))]
    if N: import random; random.Random(1).shuffle(fs); fs = fs[:N]
    out = []
    with ProcessPoolExecutor(WK) as ex:
        for i, r in enumerate(ex.map(one, fs, chunksize=20)):
            if r: out.append(r)
            if i % 1000 == 999: print(i + 1, len(out), flush=True)
    pickle.dump(out, open(OUT, "wb"))
    t = collections.Counter((r["words ok"], r["layout ok"], not r["config problems"]) for r in out)
    print(len(fs), "records,", len(out), "read | (words ok, layout ok, no config problem):", dict(t))
