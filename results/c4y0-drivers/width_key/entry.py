#!/usr/bin/env python3
"""c4y0-drivers entry_candidates.json.gz (31 Dec), same format as results/c4y0-li-hops/: per R4 / C4 -> C4_X*_Y0 hop with
>= 3 half-A uses its final class code (absolute cells; c4chk.py), class sites, half-B (held-out) corpus uses, sweep and
dual verdicts, far cells (c4drv.py, full frame range, half A), and "in" or the first reason it is out:
fewer than 10 half-A uses (no code tested); far cells (a cell set in all uses and in no undriven build, outside the code);
no class code (two sites, neither code a subset); fewer than 3 half-B uses; sweep flag; dual k > 0 on any live cell.
Measurement on half A, checks on half B only (md5 of the build name).   entry.py CHECK.json OUT.json.gz"""
import json, gzip, glob, collections, sys
D = "/home/kalle/claude-c10lp-workdir/c4drv"
codes = {}
for f in glob.glob(D + "/codes/codes_X*.json"): codes.update(json.load(open(f)))
T = json.load(open(sys.argv[1]))["tests"]
out, why = {}, collections.Counter()
for h in sorted(codes):
    v = codes[h]; t = T.get(h); e = {"half-A uses": v["uses"], "own code": v["cells"], "far cells": v["far cells"]}
    if t:
        e.update({"class code": t["cells"], "class sites": t.get("class sites"), "group": t["group"], "half-B uses": t["uses"],
                  "uses with all cells set": t["uses all cells set"], "sweep": t["sweep"], "dual max k/K": t["dual max k/K"], "K": t["K"], "dual bucket": t["dual bucket"]})
        o = T.get("OWN:" + h) or (t if t["group"] == "class code = own code" else None)
        if o: e["own code on half B"] = {"sweep": o["sweep"], "dual bucket": o["dual bucket"], "uses all cells set": o["uses all cells set"],
                                          "far cells": v["far cells"], "same as class code": o is t}
    if v["uses"] < 10: r = "fewer than 10 half-A uses (code not tested)"
    elif v["far cells"]: r = "far cells (set in all uses, outside the code)"
    elif not t: r = "no class code (two sites, neither code a subset of the other)"
    elif t["uses"] < 3: r = "fewer than 3 half-B uses"
    elif t["sweep"] != "pass": r = "sweep flag"
    elif t["dual max k/K"] is None or t["dual max k/K"] > 0: r = "dual: a code cell set where the destination is undriven"
    else: r = None
    e["verdict"] = "in" if r is None else "out"
    if r: e["reason"] = r
    out[h] = e; why[(h.split("_X")[0], r or "in")] += 1
json.dump({"_what": __doc__, "counts": {f"{k[0]}: {k[1]}": n for k, n in sorted(why.items())}, "hops": out}, gzip.open(sys.argv[2], "wt"), indent=0)
for k, n in sorted(why.items()): print(n, k)
