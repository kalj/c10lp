#!/usr/bin/env python3
"""Rate test step 3 (Tycho 31 Dec): the released switches with NO other driver of their wire (>= MIN uses), per tier:
onward switches out of v seen across the switch's uses: 0 / 1 / 2+ different, and whether two uses have disjoint onward
sets (then every code cell is separated from each onward companion).  nod.py OUT.json"""
import pickle, json, os, sys, collections
from concurrent.futures import ProcessPoolExecutor
W = "/home/kalle/claude-c10lp-workdir"; C = W + "/c10lp/out/fuzz_corpus/"; MIN = 10
S = pickle.load(open("full.pkl", "rb")); D = pickle.load(open("codes.pkl", "rb")); H = S["hops"]
by = collections.defaultdict(dict)
for (w, v), e in H.items():
    if w != "*two": by[v][w] = e[0]
T = {}
for v, d in D.items():
    for u, (cs, t) in d.items():
        if not any(n >= MIN for w, n in by[v].items() if w != u) and by[v].get(u): T[f"{u}->{v}"] = t.split(" (corpus, eq")[0]
del S, H
def part(names):
    out = collections.defaultdict(list)
    for nm in names:
        try: d = json.load(open(C + nm + ".route.json"))
        except Exception: continue
        S_ = set()
        for p in (d.get("paths") or {}).values():
            ns = [x[0] for x in p if isinstance(x, list) and x and isinstance(x[0], str)]
            S_.update(f"{a}->{b}" for a, b in zip(ns, ns[1:]))
        srcs = collections.defaultdict(set)
        for y in S_: a, b = y.split("->"); srcs[a].add(b)
        for h in S_ & T.keys(): out[h].append(sorted(srcs.get(h.split("->")[1], ())))
    return dict(out)
names = sorted(f[:-11] for f in os.listdir(C) if f.endswith(".route.json"))
uses = collections.defaultdict(list)
with ProcessPoolExecutor(14) as ex:
    for o in ex.map(part, [names[i:i + 500] for i in range(0, len(names), 500)]):
        for h, l in o.items(): uses[h] += l
res = {}; cnt = collections.Counter()
for h, t in T.items():
    U = [set(x) for x in uses[h]]; allon = set().union(*U) if U else set()
    k = "0" if not allon else "1" if len(allon) == 1 else "2+"
    disj = any(not (a & b) for i, a in enumerate(U) for b in U[i + 1:]) if len(U) < 3000 else None
    always = sorted(set.intersection(*U)) if U else []
    res[h] = {"tier": t, "uses": len(U), "different onward switches": len(allon), "two uses with disjoint onward sets": disj, "onward switch in every use": always}
    cnt[(t, k, "disjoint pair" if disj else "no disjoint pair")] += 1
for k, n in sorted(cnt.items()): print(n, k)
json.dump({"_what": __doc__, "counts": {" | ".join(k): n for k, n in sorted(cnt.items())}, "switches": res}, open(sys.argv[1], "w"), indent=1)
