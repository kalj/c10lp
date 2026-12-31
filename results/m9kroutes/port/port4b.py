#!/usr/bin/env python3
"""m9kport step 4b (31 Dec): the next suspect for what step 4 leaves (all in the block routing frames 256-285, growing
with the data width): the first hop of each data-out net, data port q_a[k] -> its first route node (M4K_BUFFER_..._I),
which is not a route PIP either.  Per (layout, k, first node index relative to the block): AND over its uses of the bits
left after step 4; then those codes are subtracted and the rest recounted per layout.   port4b.py OUT.json"""
import json, pickle, os, re, sys, collections
W = "/home/kalle/claude-c10lp-workdir"
o = pickle.load(open(W + "/m9kread/all2.pkl", "rb")); S = json.load(open("step2_raw.json"))["codes"]
SRC = [W + "/c10lp-m9k/out/m9kroutes2", W + "/c10lp-m9kp/out/m9kroutes2p"]
def rec(fn):
    for d in SRC:
        p = os.path.join(d, fn)
        if os.path.exists(p): return json.load(open(p))
rest, outs = [], []
for r in o:
    d = rec(r["f"]); ly = r["layout"]; sub = set(); q = {}
    for k, v in d["dests"].items():
        m = re.match(r"PORTAADDR\[(\d+)\]", v[1] or "")
        if m and d["paths"].get(k) and d["paths"][k][-1][0].startswith("LOCAL_INTERCONNECT"):
            c = S.get(f"{ly},{m[1]},{d['paths'][k][-1][0].rsplit('_I', 1)[1]}")
            if c: sub |= {tuple(x) for x in c["code"]}
        mq = re.search(r"\|q_a\[(\d+)\]#", k)
        if mq and d["paths"].get(k):
            first = d["paths"][k][0][0]
            if first.startswith("M4K_BUFFER"): q[int(mq[1])] = int(first.rsplit("_I", 1)[1])
    rest.append({tuple(c) for c in r["left"]} - sub); outs.append(q)
by = collections.defaultdict(list)
for i, q in enumerate(outs):
    for k, b in q.items(): by[(o[i]["layout"], k, b)].append(i)
code = {key: set.intersection(*(rest[i] for i in v)) for key, v in by.items() if len(v) >= 3}
n = collections.Counter(); before = collections.Counter(); after = collections.Counter()
for i, r in enumerate(o):
    sub = set()
    for k, b in outs[i].items(): sub |= code.get((r["layout"], k, b), set())
    n[r["layout"]] += 1; before[r["layout"]] += len(rest[i]); after[r["layout"]] += len(rest[i] - sub)
sz = collections.Counter(min(len(c), 4) for c in code.values())
tab = {ly: {"after step 4": round(before[ly] / n[ly], 1), "after the data-out codes": round(after[ly] / n[ly], 1)} for ly in sorted(n)}
print(json.dumps(tab, indent=1)); print("data-out (layout, q, buffer) keys:", len(code), "| code sizes:", dict(sorted(sz.items())))
print("all:", round(sum(before.values()) / len(o), 1), "->", round(sum(after.values()) / len(o), 1))
json.dump({"_what": __doc__, "per layout": tab, "codes": {f"{k[0]},{k[1]},{k[2]}": {"uses": len(by[k]), "cells": sorted(map(list, c))} for k, c in sorted(code.items())}}, open(sys.argv[1], "w"), indent=0)
