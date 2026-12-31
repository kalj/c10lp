#!/usr/bin/env python3
"""m9kport, third hypothesis (31 Dec, Tycho): the width-dependent unnamed bits are the muxes of the hops INTO THE LOCAL
LINES OF THE LABs NEXT TO THE BLOCK (LOCAL_INTERCONNECT at X12/X14, X24/X26) from any source, with or without a code.
Per build both counts; unnamed bits per layout against them; and per layout a least-squares slope.
(second version:) m9kport, second hypothesis (31 Dec, Tycho): the unnamed bits in frames 264-284 are the muxes of ordinary fabric wires
that start in the block's column: hops R4/C4/LE_BUFFER -> C4/R4 whose destination is at X12/X13 (X24/X25) of the block's
column, without a code.  Counted per build next to the uncoded block hops; unnamed bits split by frame range.
(first version:) m9kport: are the unnamed bits left after the port codes (step 4: 26.3 per block) the cells of the build's hops that have
no code yet?  (Tycho, 31 Dec.)  Per measurement build (17,248):
 - uncoded hops at the block: routed hops M4K_BUFFER_<site> -> * and * -> LOCAL_INTERCONNECT_<site> / control input / clock
   buffer of the block, without a code in the set m9k-read subtracted (read1.codes(): table 20dfaa0 bits, output codes,
   step-1 input codes, rule 2);
 - unnamed bits left after the port codes (as port4.py).
Then: unnamed per uncoded hop overall and per layout; the builds with 0 uncoded hops and what is still unnamed there, by
offset; and how many more uses the uncoded hops would need to reach >= 10.   uncoded.py OUT.json"""
import json, pickle, os, re, sys, collections
W = "/home/kalle/claude-c10lp-workdir"
sys.path.insert(0, W + "/m9kread"); os.environ["C10LP_GOALD"] = "1"; _a = sys.argv; sys.argv = ["x"]; import read1; sys.argv = _a
o = pickle.load(open(W + "/m9kread/all2.pkl", "rb")); S = json.load(open(W + "/m9kport/step2_raw.json"))["codes"]
C = read1.codes()
def rec(fn):
    for d, _w in read1.SRC:
        p = os.path.join(d, fn)
        if os.path.exists(p): return json.load(open(p))
LI3 = []; FAB = []; fabuse = collections.Counter(); rows = []; hopuse = collections.Counter(); hopsite = collections.defaultdict(set)
for r in o:
    d = rec(r["f"]); ly = r["layout"]; s = r["site"]; sub = set(); unc = set(); fab = set(); li_unc = set(); li_cod = set(); XC = int(s[1:].split('_')[0])
    for k, v in d["dests"].items():
        m = re.match(r"PORTAADDR\[(\d+)\]", v[1] or "")
        if m and d["paths"].get(k) and d["paths"][k][-1][0].startswith("LOCAL_INTERCONNECT"):
            c = S.get(f"{ly},{m[1]},{d['paths'][k][-1][0].rsplit('_I', 1)[1]}")
            if c: sub |= {tuple(x) for x in c["code"]}
    for p in d["paths"].values():
        ns = [n[0] for n in p]
        for a, b in zip(ns, ns[1:]):
            h = f"{a}->{b}"
            at = a.startswith(f"M4K_BUFFER_{s}_") or re.match(rf"(LOCAL_INTERCONNECT|M4K_LEFT_CONTROL_INPUT|BLK_CLK_BUF)_{s}_", b)
            if at and h not in C: unc.add(h)
            m_ = re.match(r"(R4|C4|LE_BUFFER)_X\d+_Y\d+_N0_I\d+->(R4|C4)_X(\d+)_Y", h)
            if m_ and int(m_[3]) in (XC - 1, XC) and h not in C: fab.add(h)
            m3 = re.match(r"(M4K_BUFFER|R4|C4|LE_BUFFER)_X\d+_Y\d+_N0_I\d+->LOCAL_INTERCONNECT_X(\d+)_Y", h)
            if m3 and int(m3[2]) in (XC - 1, XC + 1): (li_unc if h not in C else li_cod).add(h)
    for h in unc: hopuse[h] += 1; hopsite[h].add(ly)
    left = {tuple(c) for c in r["left"]} - sub
    for h in fab: fabuse[h] += 1
    FAB.append((len(fab), left)); LI3.append((len(li_cod), len(li_unc)))
    rows.append((ly, s, len(unc), left))
n = len(rows); U = sum(x[2] for x in rows); L = sum(len(x[3]) for x in rows)
by = collections.defaultdict(lambda: [0, 0, 0])
for ly, s, u, left in rows: by[ly][0] += 1; by[ly][1] += u; by[ly][2] += len(left)
per_layout = {ly: {"builds": a[0], "uncoded hops per build": round(a[1] / a[0], 2), "unnamed per build": round(a[2] / a[0], 1),
                   "unnamed per uncoded hop": round(a[2] / a[1], 2) if a[1] else None} for ly, a in sorted(by.items())}
buck = collections.defaultdict(lambda: [0, 0])
for ly, s, u, left in rows: b = min(u, 10); buck[b][0] += 1; buck[b][1] += len(left)
by_unc = {str(b): {"builds": a[0], "unnamed per build": round(a[1] / a[0], 1)} for b, a in sorted(buck.items())}
clean = [x for x in rows if x[2] == 0]; rest = collections.Counter()
for ly, s, u, left in clean:
    for c in left: rest[c] += 1
need = {"uncoded hops": len(hopuse), "with < 10 uses": sum(1 for v in hopuse.values() if v < 10), "with < 3 uses": sum(1 for v in hopuse.values() if v < 3),
        "uses missing to reach 10 (sum)": sum(10 - v for v in hopuse.values() if v < 10)}
summary = {"builds": n, "uncoded hops per build": round(U / n, 2), "unnamed per build": round(L / n, 1), "unnamed per uncoded hop": round(L / U, 2) if U else None,
           "per layout": per_layout, "by number of uncoded hops": by_unc,
           "clean builds (0 uncoded hops)": len(clean), "unnamed per clean build": round(sum(len(x[3]) for x in clean) / len(clean), 2) if clean else None,
           "uncoded hops: uses": need}
def band(left): return sum(1 for c in left if 264 <= c[0] <= 284), len(left)
fb = collections.defaultdict(lambda: [0, 0, 0])
for (nf_, left), row in zip(FAB, rows):
    k = (min(row[2], 1), min(nf_, 6)); b, t = band(left); fb[k][0] += 1; fb[k][1] += b; fb[k][2] += t
summary["second hypothesis: fabric hops into R4/C4 at the block column without a code"] = {
    "per build": round(sum(x[0] for x in FAB) / len(FAB), 2), "distinct hops": len(fabuse),
    "by (uncoded block hops > 0, fabric hops capped at 6)": {f"block {a}, fabric {b}": {"builds": v[0], "unnamed in frames 264-284 per build": round(v[1] / v[0], 1), "unnamed per build": round(v[2] / v[0], 1)} for (a, b), v in sorted(fb.items())}}
import numpy as np
h3 = {}
for ly in sorted({r[0] for r in rows}):
    idx = [i for i, r in enumerate(rows) if r[0] == ly]
    U = np.array([len(rows[i][3]) for i in idx], float); Cc = np.array([LI3[i][0] for i in idx], float); Uu = np.array([LI3[i][1] for i in idx], float)
    Fb = np.array([FAB[i][0] for i in idx], float); Bk = np.array([rows[i][2] for i in idx], float)
    X = np.c_[np.ones(len(idx)), Cc, Uu, Fb, Bk]; coef = np.linalg.lstsq(X, U, rcond=None)[0]
    corr = lambda a: round(float(np.corrcoef(a, U)[0, 1]), 2) if a.std() > 0 else None
    h3[ly] = {"builds": len(idx), "unnamed per build": round(U.mean(), 1), "LI-next hops with a code per build": round(Cc.mean(), 2), "without a code": round(Uu.mean(), 2),
              "corr(unnamed, coded LI-next)": corr(Cc), "corr(unnamed, uncoded LI-next)": corr(Uu), "corr(unnamed, all LI-next)": corr(Cc + Uu),
              "fit: unnamed = a + b*coded + c*uncoded + d*fabric + e*block": [round(float(x), 2) for x in coef]}
summary["third hypothesis: hops into the local lines of the LABs next to the block"] = h3
print(json.dumps(summary, indent=1))
json.dump({"_what": __doc__, "summary": summary, "clean builds: unnamed by offset": [[list(c), k] for c, k in rest.most_common()],
           "uncoded hops": {h: {"uses": v, "layouts": sorted(hopsite[h])} for h, v in hopuse.most_common()}}, open(sys.argv[1], "w"), indent=0)
