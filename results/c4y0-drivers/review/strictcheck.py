#!/usr/bin/env python3
"""Falsification check (31 Dec, Tycho): is any uncertified PIP whose model code the corpus contradicts (row 0 review
item3.json, edge rows 15/20 unc_r15_20.json) used in a certified design that is bit-identical to Quartus (any
strictval_*.json on benny with certified, identical and no false certificate; "switches")?  (31 Dec, Tycho) a switch counts
as used only if its destination wire also has an onward switch in that design (a decoded pair of cells can carry two names).  One hit falsifies the
contradiction for that PIP.  Also counts the owners (certified PIPs) the same way, for comparison.   strictcheck.py OUT.json"""
import json, glob, sys, collections
W = "/home/kalle/claude-c10lp-workdir"
def pips(f):
    d = json.load(open(f)); out = collections.defaultdict(lambda: {"contradicted": False, "supported": False})
    for p, cl in d["(a) per uncertified PIP"].items():
        for v in cl.values():
            if v["verdict"].startswith("P's model"): out[p]["contradicted"] = True
            if v["verdict"].startswith("P's claim"): out[p]["supported"] = True
    return out
P = {"row 0": pips(W + "/c4drv/review/item3.json"), "rows 15/20": pips(W + "/edgec4/unc_r15_20.json")}
want = {p for s in P.values() for p in s}
fs = sorted(set(glob.glob(W + "/*/out/strictval_*.json") + glob.glob(W + "/*-run/strictval_*.json") + glob.glob(W + "/*/strictval_*.json")))
hits = collections.defaultdict(set); seen = set(); nd = 0
for f in fs:
    try: d = json.load(open(f))
    except Exception: continue
    if not isinstance(d, dict): continue
    for k, v in d.items():
        if not (isinstance(v, dict) and v.get("certified") is True and v.get("identical") is True and v.get("false_certificate") is not True and isinstance(v.get("switches"), dict)): continue
        sig = (k, v.get("commit"), v.get("region"))
        if sig in seen: continue
        seen.add(sig); nd += 1
        srcs = {k_.split("->")[0] for k_ in v["switches"]}
        for p in {q for q in want & set(v["switches"]) if q.split("->")[1] in srcs}: hits[p].add(f"{f.replace(W + '/', '')}:{k}")
res = {}
for s, d in P.items():
    c = collections.Counter()
    for p, v in d.items():
        kind = "contradicted" if v["contradicted"] and not v["supported"] else "supported" if v["supported"] and not v["contradicted"] else "both" if v["supported"] else "no evidence"
        c[(kind, "used in an identical certified design" if p in hits else "not used")] += 1
    res[s] = {f"{a} / {b}": n for (a, b), n in sorted(c.items())}
out = {"_what": __doc__, "strictval files": len(fs), "distinct certified identical designs": nd, "summary": res,
       "hits": {p: sorted(v)[:20] for p, v in hits.items()}}
print(json.dumps({k: out[k] for k in ("strictval files", "distinct certified identical designs", "summary")}, indent=1)); print("hits:", len(hits))
json.dump(out, open(sys.argv[1], "w"), indent=1)
