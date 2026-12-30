#!/usr/bin/env python3
"""For the 'stays' / 'mixed' far-flag candidates: in each different-next-hop build, is the switch's usual next node (its local
line) driven by another net in that build?  If so, the set cells are explained by that line, not by the switch."""
import json, os, sys, glob, collections
from concurrent.futures import ProcessPoolExecutor
W = "/home/kalle/claude-c10lp-workdir"; os.chdir(W + "/c10lp-brepl"); sys.path[:0] = ["lib", "flow", "mapping"]; os.environ["C10LP_GOALD"] = "1"
import routegraph as G
r = json.load(open(W + "/farcand/farcand.json")); rep = json.load(open(W + "/c10lp-results/results/border-probes/replication/c4y0_replication.json"))
K = {k: e for k, e in r.items() if e["verdict"].startswith(("stays", "mixed"))}
U = collections.defaultdict(list)
for k in K: U[k.split("->")[0]].append(k)
DIRS = [W + "/c10lp-bprobe/out/bprobe_builds", W + "/c10lp-bprobe2/out/bprobe_builds", W + "/c10lp-brepl/out/brepl_builds",
        W + "/c10lp-brepl/out/nexthop_builds", W + "/c10lp-brepl/out/cert3_builds"]
def one(fn):
    try: rj = json.load(open(fn))
    except Exception: return []
    hits = []; dsts = set()
    for p in (rj.get("paths") or {}).values():
        ns = [n if isinstance(n, str) else n[0] for n in p]; dsts |= set(ns[1:])
        for i in range(len(ns) - 2):
            for k in U.get(ns[i], ()):
                if k.split("->")[1] == ns[i + 1] and ns[i + 2] not in K[k]["usual next"]: hits.append((k, ns[i + 2]))
    if not hits: return []
    rbf = open(fn[:-len(".route.json")] + ".rbf", "rb").read(); out = []
    for k, w in hits:
        on = sum(bool((c := G.cell_of(fr, row)) and (rbf[32 + c[0] * 255 + c[1]] >> c[2]) & 1) for fr, row in rep[k]["flagged cells"])
        out.append((k, w, on, len(rep[k]["flagged cells"]), any(x in dsts for x in K[k]["usual next"])))
    return out
fs = [f for d in DIRS for f in glob.glob(d + "/**/*.route.json", recursive=True)]
t = collections.Counter(); per = collections.defaultdict(list)
with ProcessPoolExecutor(4) as ex:
    for res in ex.map(one, fs, chunksize=200):
        for k, w, on, n, drv in res:
            t[("usual line driven by another net" if drv else "usual line not driven", "cells set" if on else "cells off")] += 1; per[k].append((w, on, n, drv))
print(dict(t))
for k, l in per.items(): print(k, [(x[1], "line driven" if x[3] else "-") for x in l])
json.dump({k: [{"next": w, "cells set": on, "of": n, "usual line driven by another net": d} for w, on, n, d in l] for k, l in per.items()}, open(W + "/farcand/recheck.json", "w"), indent=1)
