#!/usr/bin/env python3
"""C4_X*_Y0 -> LOCAL_INTERCONNECT_X*_Y1 entry candidates with the half-B far search (31 Dec): e5baf75's entry file plus
"far cells (half B)", "near misses (half B, <= 1% of undriven)", "far cells relative to the destination", "half-B far uses"
(farLI.py).  Rules as for the drivers: far cells on half B put a hop out; near misses are listed only; "in" needs >= 10
held-out uses (here: corpus uses - the codes were measured on probe builds, so the whole corpus is held out); 3-9 is "thin";
a hop without a far search (fewer than 3 half-B uses) gets no "in".   entry_far.py OUT.json.gz"""
import json, gzip, sys, collections
W = "/home/kalle/claude-c10lp-workdir"
E = json.load(gzip.open(W + "/c10lp-results/results/c4y0-li-hops/entry_candidates.json.gz", "rt"))
F = json.load(open(W + "/lihop/farLI.json"))["hops"]
c = collections.Counter()
for h, e in E["hops"].items():
    f = F.get(h)
    e["far cells (half B)"] = f["far cells"] if f else None
    e["near misses (half B, <= 1% of undriven)"] = f["near misses (<= 1%)"] if f else None
    if f: e["far cells relative to the destination"] = f["far cells relative to the destination"]; e["half-B far uses"] = f["half-B uses"]; e["far cells owned elsewhere"] = f["far cells owned elsewhere"]
    if e["verdict"] == "in":
        if not f: e["verdict"] = "out"; e["reason"] = "no far search (fewer than 3 half-B uses)"
        elif f["far cells"]: e["verdict"] = "out"; e["reason"] = "far cells (half B)"
        elif e.get("corpus uses", 0) < 10: e["verdict"] = "thin"
    c[(e["verdict"], e.get("reason", ""))] += 1
E["_what_far"] = __doc__; E["counts_far"] = {f"{a}: {b}" if b else a: n for (a, b), n in sorted(c.items())}
json.dump(E, gzip.open(sys.argv[1], "wt"), indent=0)
for k, n in sorted(c.items(), key=lambda z: -z[1])[:12]: print(n, k)
print("in with near misses:", sum(1 for e in E["hops"].values() if e["verdict"] == "in" and e.get("near misses (half B, <= 1% of undriven)")))
