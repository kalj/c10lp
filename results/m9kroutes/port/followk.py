#!/usr/bin/env python3
"""Hypothesis 3, step 3 (31 Dec, Tycho): for a layout, per data bit k (its buffer b, step4b) the output net's first hop
M4K_BUFFER_<site>_I<b> -> t varies between builds.  Unnamed bits after the port codes (relative cells, all2.pkl "left"
minus port codes).  Per (k, first target class (kind, dx, dy, I)) group with >= 5 builds: the cells in >= 90% of the group.
A cell "follows k" if it is in >= 90% of every group of k (>= 2 groups); "follows the destination" if it is in some
group of k and in < 10% of another group of k; counts per k.   followk.py LAYOUT OUT.json"""
import json, pickle, os, re, sys, collections
W = "/home/kalle/claude-c10lp-workdir"
sys.path.insert(0, W + "/m9kread"); os.environ["C10LP_GOALD"] = "1"; _a = sys.argv; sys.argv = ["x"]; import read1; sys.argv = _a
LY = _a[1]
o = pickle.load(open(W + "/m9kread/all2.pkl", "rb")); S = json.load(open(W + "/m9kport/step2_raw.json"))["codes"]
B4 = json.load(open(W + "/m9kport/step4b.json"))["codes"]; qb = {int(k.split(",")[1]): int(k.split(",")[2]) for k in B4 if k.startswith(LY + ",")}
bq = {v: k for k, v in qb.items()}
def rec(fn):
    for d, _w in read1.SRC:
        p = os.path.join(d, fn)
        if os.path.exists(p): return json.load(open(p))
NODE = re.compile(r"(\w+?)_X(\d+)_Y(\d+)_N0_I(\d+)$")
G = collections.defaultdict(list); allk = collections.defaultdict(list)
for r in o:
    if r["layout"] != LY: continue
    d = rec(r["f"]); s = r["site"]; x, y = int(s[1:].split("_")[0]), int(s.split("_Y")[1]); sub = set()
    for k, v in d["dests"].items():
        m = re.match(r"PORTAADDR\[(\d+)\]", v[1] or "")
        if m and d["paths"].get(k) and d["paths"][k][-1][0].startswith("LOCAL_INTERCONNECT"):
            c = S.get(f"{LY},{m[1]},{d['paths'][k][-1][0].rsplit('_I', 1)[1]}")
            if c: sub |= {tuple(z) for z in c["code"]}
    left = frozenset(tuple(c) for c in r["left"]) - sub
    for p in d["paths"].values():
        ns = [n[0] for n in p]
        for a, b in zip(ns, ns[1:]):
            m = re.match(rf"M4K_BUFFER_{s}_N0_I(\d+)$", a)
            if m and int(m[1]) in bq:
                mb = NODE.match(b); key = (mb[1], int(mb[2]) - x, int(mb[3]) - y, int(mb[4]))
                G[(bq[int(m[1])], s[:3], key)].append(left); allk[(bq[int(m[1])], s[:3])].append(left)
res = {}; tot = collections.Counter()
for (k, col) in sorted(allk):
    gs = {key: v for (kk, c, key), v in G.items() if kk == k and c == col and len(v) >= 5}
    if len(gs) < 2: continue
    freq = {key: collections.Counter(c for L in v for c in L) for key, v in gs.items()}
    rate = lambda key, c: freq[key][c] / len(gs[key])
    cells = {c for f in freq.values() for c in f}
    fk = sorted(c for c in cells if all(rate(key, c) >= 0.9 for key in gs))
    fd = sorted(c for c in cells if any(rate(key, c) >= 0.9 for key in gs) and any(rate(key, c) < 0.1 for key in gs))
    res[f"q{k} {col}"] = {"groups (first target, builds)": {str(key): len(v) for key, v in gs.items()}, "follows k (in >= 90% of every group)": [list(c) for c in fk],
                          "follows the destination (>= 90% in one group, < 10% in another)": len(fd),
                          "per group: cells in >= 90%": {str(key): sorted(list(c) for c in freq[key] if rate(key, c) >= 0.9) for key in gs}}
    tot["follows k"] += len(fk); tot["follows the destination"] += len(fd); tot["k-columns"] += 1
print(json.dumps(tot)); 
for k, v in res.items(): print(k, "groups", len(v["groups (first target, builds)"]), "follows k:", v["follows k (in >= 90% of every group)"], "| dest-following:", v["follows the destination (>= 90% in one group, < 10% in another)"])
json.dump({"_what": __doc__, "summary": tot, "per k": res}, open(_a[2], "w"), indent=0)
