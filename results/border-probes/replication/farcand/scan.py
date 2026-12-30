#!/usr/bin/env python3
"""#74 (Kepler's amendment): the replicated far flags at the bar not covered by the next-hop test (225 - 40 = 185).
In the builds already made (border-probe screening c10lp-bprobe/bprobe2, replication + next-hop + cert3 c10lp-brepl), find
every build whose routed paths use the switch u -> v followed by a node w other than its usual next node, read the
switch's flagged cells (replication, [frame, unrolled row]) there and give a verdict per switch:
  companion = in such builds the flagged cells are never all set (they follow the usual next hop);
  stays     = all flagged cells set in every such build (the cell stays with the switch: flaw candidate stands);
  mixed / no evidence (no such build).
Also the builds with the usual next node, as a check.  Local; counts and names only."""
import json, os, sys, glob, collections
from concurrent.futures import ProcessPoolExecutor
W = "/home/kalle/claude-c10lp-workdir"; os.chdir(W + "/c10lp-brepl"); sys.path[:0] = ["lib", "flow", "mapping"]; os.environ["C10LP_GOALD"] = "1"
import routegraph as G
rep = json.load(open(W + "/c10lp-results/results/border-probes/replication/c4y0_replication.json"))
tested = set(json.load(open(W + "/nexthop/selection.json")))
cand = {k: e for k, e in rep.items() if not k.startswith("_") and "#" not in k and e["verdict"] == "far flag (to replicate)" and e["at bar"] and k not in tested}
usual = {}
for k, e in cand.items():
    nh = e.get("next hops") or {}
    if nh: usual[k] = {h.split("->")[1] for h in nh}
print(len(cand), "candidates;", sum(1 for k in cand if cand[k].get("flagged cells")), "with flagged cells", flush=True)
U = {k.split("->")[0]: [] for k in cand}
for k in cand: U[k.split("->")[0]].append(k)
DIRS = [W + "/c10lp-bprobe/out/bprobe_builds", W + "/c10lp-bprobe2/out/bprobe_builds", W + "/c10lp-brepl/out/brepl_builds",
        W + "/c10lp-brepl/out/nexthop_builds", W + "/c10lp-brepl/out/cert3_builds"]
def one(fn):
    try: rj = json.load(open(fn))
    except Exception: return []
    out = []
    for p in (rj.get("paths") or {}).values():
        ns = [n if isinstance(n, str) else n[0] for n in p]
        for i in range(len(ns) - 2):
            for k in U.get(ns[i], ()):
                if k.split("->")[1] == ns[i + 1]: out.append((k, ns[i + 2]))
    if not out: return []
    rbf = open(fn[:-len(".route.json")] + ".rbf", "rb").read(); res = []
    for k, w in out:
        cells = cand[k].get("flagged cells") or []; on = 0
        for fr, row in cells:
            c = G.cell_of(fr, row); on += bool(c and (rbf[32 + c[0] * 255 + c[1]] >> c[2]) & 1)
        res.append((k, w, on, len(cells), os.path.basename(os.path.dirname(fn))))
    return res
fs = [f for d in DIRS for f in glob.glob(d + "/**/*.route.json", recursive=True)]
obs = collections.defaultdict(list)
with ProcessPoolExecutor(4) as ex:
    for r in ex.map(one, fs, chunksize=200):
        for k, w, on, n, b in r: obs[k].append((w, on, n, b))
res = {}; t = collections.Counter()
for k in cand:
    o = obs.get(k, []); us = usual.get(k, set())
    diff = [x for x in o if x[0] not in us]; same = [x for x in o if x[0] in us]
    n = len(cand[k].get("flagged cells") or [])
    if not n: v = "no flagged cells"
    elif not diff: v = "no evidence (no build with a different next hop)"
    elif all(x[1] == 0 for x in diff): v = "companion (cells off with a different next hop)"
    elif all(x[1] == x[2] for x in diff): v = "stays (cells on with a different next hop)"
    else: v = "mixed"
    res[k] = {"verdict": v, "flagged cells": n, "usual next": sorted(us),
              "different next hop": [{"next": x[0], "cells set": x[1], "build set": x[3]} for x in diff],
              "usual next hop builds": len(same), "usual next hop, all cells set": sum(1 for x in same if x[1] == x[2])}
    t[v] += 1
print(dict(t))
json.dump(res, open(W + "/farcand/farcand.json", "w"), indent=1)
