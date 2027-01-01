#!/usr/bin/env python3
# (_w36b: the _w36 copy + the rampw3 top-up builds, routes wC measure / wD held out; paths -> rw106-run/chain/o36b)
# (_w36c: the _w36b copy + the rampw4 X13 top-up builds (Tycho 1 Jan ~13:30), routes wE measure / wF held out; paths -> rw106-run/chain/o36c)
# (_w36d: + the rampw5 builds at X13 Y13/Y17, routes wG / wH; paths -> rw106-run/chain/o36d)
# (_w36e: = _w36d paths, wG / wH now also hold rampw6 (seeds 20300-20499); -> rw106-run/chain/o36e)
# (_w36f: wG / wH now also hold rampw7 (X13 Y9/Y13/Y17, seeds 20500-20699); -> rw106-run/chain/o36f)
# (_w36: ram-wide part 2, 1 Jan: the w6 copy with all read data M4K_BUFFER I0..I35, since the 36x256 builds use them all; paths -> rw106-run/chain/o36)
# (_w6: ram-wide part 2, 1 Jan: a copy with the 2,400 36x256 rampw builds added, routes wA measure / wB held out; nothing else changed)
"""ram106-run/ramoutentry.py (1 Jan, Tycho: RAM read data out of the block, M4K_BUFFER I18..I26): a copy of m9kh-run/outentry.py on the RAM builds
(even seeds measure: routes/A, gA, fA; odd seeds test: routes/B, gB, fB), codes from ramout_codes.py + m9kown.py, site tests computed inline.
(original:) M9K output entry (31 Dec, Tycho): per M9K output hop (M4K_BUFFER -> R4 / C4 / local line; the 7,220 of
m9k_codes_out_own.json.gz, measured on the 17,248 measurement builds) an entry record in the edge format.
 - "class code": the tested code (m9kholdout.py: the 2-cell codes with >= 10 uses, class code = the site's own, after
   ownership); other hops get no code and are out.
 - "half-A uses": uses in the measurement builds; "half-B uses": uses in the 8,624 m9k-holdout builds.
 - sweep on the holdout (every code cell set in every holdout use, >= 3 uses);
 - dual twice: at the hop's own site (m9kholdout.py, K ~ 80-150) and over the holdout builds of ALL sites with the
   destination undriven (K in the thousands) - the verdict uses the all-site dual;
 - far search on the holdout: AND over all holdout uses (raw bits beyond the baseline, whole frame range); each cell not in
   the code counted over up to 2,000 all-site holdout builds with the destination undriven AND over the same-site holdout
   builds with the destination undriven; far = 0 in both, near miss <= 1% in both.  (v1 used the all-site builds alone:
   those are mostly other sites, so every cell of the hop's own block - layout, ports, config - came out "far" for 3,172
   hops; a cell that the same site sets without the hop is the site's, not the hop's);
 - existence: builds in which Quartus routed the hop, measurement and holdout apart, one build name each as a witness.
"in" needs >= 10 uses on each side, sweep pass, all-site dual 0, no far cell.   outentry.py OUT.json.gz"""
import sys, os, json, gzip, glob, collections, random, re
import numpy as np
W = "/home/kalle/claude-c10lp-workdir"; HDR, FB = 32, 255
sys.path.insert(0, W + "/m9kread"); os.environ["C10LP_GOALD"] = "1"; _a = sys.argv; sys.argv = ["x"]; import read1; sys.argv = _a
R_ = W + "/ram106-run"; B_ = W + "/c10lp-ram106/out/builds"
MEAS = [(R_ + "/routes/A", B_), (R_ + "/routes/gA", R_ + "/force2"), (R_ + "/routes/fA", R_ + "/force"), ("/home/kalle/claude-c10lp-workdir/rw106-run/routes/wA", "/home/kalle/claude-c10lp-workdir/c10lp-rw106/out/builds"), ("/home/kalle/claude-c10lp-workdir/rw106-run/routes/wC", "/home/kalle/claude-c10lp-workdir/c10lp-rw106/out/builds"), ("/home/kalle/claude-c10lp-workdir/rw106-run/routes/wE", "/home/kalle/claude-c10lp-workdir/c10lp-rw106/out/builds"), ("/home/kalle/claude-c10lp-workdir/rw106-run/routes/wG", "/home/kalle/claude-c10lp-workdir/c10lp-rw106/out/builds")]
HOLD = [(R_ + "/routes/B", B_), (R_ + "/routes/gB", R_ + "/force2"), (R_ + "/routes/fB", R_ + "/force"), ("/home/kalle/claude-c10lp-workdir/rw106-run/routes/wB", "/home/kalle/claude-c10lp-workdir/c10lp-rw106/out/builds"), ("/home/kalle/claude-c10lp-workdir/rw106-run/routes/wD", "/home/kalle/claude-c10lp-workdir/c10lp-rw106/out/builds"), ("/home/kalle/claude-c10lp-workdir/rw106-run/routes/wF", "/home/kalle/claude-c10lp-workdir/c10lp-rw106/out/builds"), ("/home/kalle/claude-c10lp-workdir/rw106-run/routes/wH", "/home/kalle/claude-c10lp-workdir/c10lp-rw106/out/builds")]
CODES = json.load(open("/home/kalle/claude-c10lp-workdir/rw106-run/chain/o36f/w36f_out_codes_own.json"))
V = None   # ramout: the site tests (sweep, own-site dual) are computed below, on the same test builds
BASE = np.frombuffer(open(W + "/c10lp-brepl/out/lo_quartus_0000.rbf", "rb").read(), np.uint8)
def scan(src, load):
    uses = collections.defaultdict(list); dst, rb = [], []
    for d_, wk in src:
        for f in sorted(glob.glob(d_ + "/*.route.json")):
            d = json.load(open(f)); i = len(dst); ds = set()
            for p in d["paths"].values():
                ns = [n[0] for n in p]
                for a, b in zip(ns, ns[1:]):
                    ds.add(b)
                    if a.startswith("M4K_BUFFER") and f"{a}->{b}" in CODES: uses[f"{a}->{b}"].append(i)
            dst.append(ds); rb.append((read1.rbf_of(f, wk, d) if load else None, os.path.basename(f)[:-len(".route.json")]))
    return uses, dst, rb
os.chdir(W + "/c10lp-m9kread")
mu, _md, mrb = scan(MEAS, False)
hu, hd, hrb = scan(HOLD, True)
print("measurement uses for", len(mu), "hops; holdout builds", len(hrb), flush=True)
SITE = [re.search(r"(X\d+_Y\d+)", n).group(1) for _p, n in hrb]
H = np.stack([np.frombuffer(open(p, "rb").read(), np.uint8) for p, _n in hrb])       # 8,624 x 510,856 (~4.4 GB)
nf = (H.shape[1] - HDR) // FB
# ramout: tests per hop as m9kholdout.py: 2-cell codes with >= 10 measurement uses, class code = the site's own code;
# sweep on the test builds (>= 3 uses, every cell set in every use); dual at the hop's own site (test builds there with the
# destination undriven; baseline-set cells excepted)
V = {}
for h, v in CODES.items():
    if len(v["cells"]) != 2 or len(mu.get(h, ())) < 10: continue
    code = [tuple(c[:3]) for c in v["cells"]]; U = hu.get(h, []); d = h.split("->")[1]
    ss = h.split("->")[0].split("_N")[0].replace("M4K_BUFFER_", "")
    us = [i for i in range(len(hrb)) if SITE[i] == ss and d not in hd[i]]
    pos = np.array([HDR + c[0] * FB + c[1] for c in code]); pl = np.array([c[2] for c in code], np.uint8)
    sw = "too few" if len(U) < 3 else "pass" if bool(((H[np.ix_(U, pos)] >> pl) & 1).all()) else "flag"
    ks = [int(x) for x in ((H[np.ix_(us, pos)] >> pl) & 1).sum(axis=0)] if us else [0, 0]
    live = [k for k, p, q in zip(ks, pos, pl) if not (BASE[p] >> q) & 1]
    V[h] = {"cells": [list(c) for c in code], "group": "class code (= the site's own)", "sweep": sw, "K": len(us),
            "dual max k/K": (max(live) / len(us)) if live and us else None}
rnd = random.Random(4036); out = {}; cnt = collections.Counter()
for h in sorted(CODES):
    v = CODES[h]; t = V.get(h); d = h.split("->")[1]
    e = {"half-A uses": len(mu.get(h, ())), "half-B uses": len(hu.get(h, ())), "own code (measurement)": v["cells"],
         "existence": {"measurement builds routing it": len(mu.get(h, ())), "witness (measurement)": mrb[mu[h][0]][1] if mu.get(h) else None,
                       "holdout builds routing it": len(hu.get(h, ())), "witness (holdout)": hrb[hu[h][0]][1] if hu.get(h) else None}}
    if t:
        code = [tuple(c) for c in t["cells"]]; U = hu.get(h, [])
        und = [i for i in range(len(hrb)) if d not in hd[i]]
        e.update({"class code": t["cells"], "group": t["group"], "sweep": t["sweep"], "uses with all cells set": None,
                  "dual (own site)": {"max k/K": t["dual max k/K"], "K": t["K"]}})
        pos = np.array([HDR + c[0] * FB + c[1] for c in code]); pl = np.array([c[2] for c in code], np.uint8)
        if U:
            bits = (H[np.ix_(U, pos)] >> pl) & 1; e["uses with all cells set"] = int(bits.all(axis=1).sum())
        ub = (H[np.ix_(und, pos)] >> pl) & 1
        ks = [int(x) for x in ub.sum(axis=0)]; base = [(BASE[p] >> q) & 1 for p, q in zip(pos, pl)]
        live = [k for k, b in zip(ks, base) if not b]
        e["dual max k/K"] = (max(live) / len(und)) if live and und else None; e["K"] = len(und); e["dual k per cell"] = ks
        if len(U) >= 3:
            A = np.bitwise_and.reduce(H[U], axis=0) & ~BASE
            fb = np.unpackbits(A[HDR:HDR + nf * FB].reshape(nf, FB, 1), axis=2, bitorder="little").astype(bool)
            cand = [(int(f), int(b), int(p)) for f, b, p in zip(*np.nonzero(fb)) if b < 253 and (int(f), int(b), int(p)) not in code]
            uu = und if len(und) <= 2000 else sorted(rnd.sample(und, 2000))
            far, near = [], []
            ss = h.split("->")[0].split("_N")[0].replace("M4K_BUFFER_", "")
            us = [i for i in und if SITE[i] == ss]
            if cand:
                cp = np.array([HDR + c[0] * FB + c[1] for c in cand]); cq = np.array([c[2] for c in cand], np.uint8)
                k = ((H[np.ix_(uu, cp)] >> cq) & 1).sum(axis=0)
                k2 = ((H[np.ix_(us, cp)] >> cq) & 1).sum(axis=0) if us else np.zeros(len(cand), int)
                lim, lim2 = len(uu) // 100, len(us) // 100
                far = [list(c) for c, x, y in zip(cand, k, k2) if x == 0 and y == 0]
                near = [[list(c), int(x), int(y)] for c, x, y in zip(cand, k, k2) if x <= lim and y <= lim2 and (x or y)]
            e["far cells (half B)"] = far; e["near misses (half B, <= 1% of undriven)"] = near; e["far search undriven"] = {"all sites": len(uu), "same site": len(us)}
        else:
            e["far cells (half B)"] = None; e["near misses (half B, <= 1% of undriven)"] = None
    if not t: r = "no tested code (fewer than 10 measurement uses or not a 2-cell code)"
    elif e["half-B uses"] < 3: r = "fewer than 3 holdout uses"
    elif t["sweep"] != "pass": r = "sweep flag"
    elif e["dual max k/K"] is None or e["dual max k/K"] > 0: r = "dual (all sites): a code cell set where the destination is undriven"
    elif e["far cells (half B)"]: r = "far cells (half B)"
    elif e["half-A uses"] < 10 or e["half-B uses"] < 10: r = "thin"
    else: r = None
    e["verdict"] = "in" if r is None else "thin" if r == "thin" else "out"
    if r and r != "thin": e["reason"] = r
    out[h] = e; cnt[(h.split("->")[1].split("_X")[0], r or "in")] += 1
S = {f"{a}: {b}": n for (a, b), n in sorted(cnt.items())}
S2 = {"in": sum(e["verdict"] == "in" for e in out.values()), "thin": sum(e["verdict"] == "thin" for e in out.values()),
      "in with near misses": sum(1 for e in out.values() if e["verdict"] == "in" and e.get("near misses (half B, <= 1% of undriven)")),
      "min all-site K of tested hops": min((e["K"] for e in out.values() if "K" in e), default=None),
      "tested hops with far cells": sum(1 for e in out.values() if e.get("far cells (half B)"))}
print(json.dumps(S, indent=1)); print(S2)
json.dump({"_what": __doc__, "counts": S, "summary": S2, "hops": out}, gzip.open(sys.argv[1], "wt"), indent=0)
