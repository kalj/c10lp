#!/usr/bin/env python3
"""ram106-run/recheck.py (Tycho 1 Jan): every "in" switch of the four RAM files (x13/x25 entry = inputs, x13/x25 out = outputs),
sweep and dual over ALL builds now on disk (ramp sdpold + sdpoldq, forced, top-up; both halves).
sweep: every code cell set in every use; dual: per cell, builds where the destination is undriven (no route into it at
all) with the cell set, baseline-set cells excepted; a worse verdict = sweep flag or any dual > 0.
  recheck.py X13_ENTRY X25_ENTRY X13_OUT X25_OUT OUT.json"""
import json, gzip, glob, sys, collections, os
import numpy as np
W = "/home/kalle/claude-c10lp-workdir"; R = W + "/ram106-run"; HDR, FB = 32, 255
_a = sys.argv
BASE = np.frombuffer(open(W + "/c10lp-brepl/out/lo_quartus_0000.rbf", "rb").read(), np.uint8)
ins = {}
for f in _a[1:5]:
    for h, e in json.load(gzip.open(f, "rt"))["hops"].items():
        if e["verdict"] == "in": ins[h] = [tuple(c[:3]) for c in e["class code"]]
print(len(ins), "in switches", flush=True)
cells = sorted({c for cs in ins.values() for c in cs}); ci = {c: i for i, c in enumerate(cells)}
pos = np.array([HDR + c[0] * FB + c[1] for c in cells]); pl = np.array([c[2] for c in cells], np.uint8)
basebit = ((BASE[pos] >> pl) & 1).astype(bool)
dsts = {h.split("->")[1] for h in ins}
use = collections.defaultdict(list); und = collections.defaultdict(list); modes = collections.Counter(); rows = []
dirs = [(R + "/routes/" + h, wk) for h in ("A", "B") for wk in [W + "/c10lp-ram106/out/builds"]] + \
       [(R + "/routes/" + h, R + "/force2") for h in ("gA", "gB")] + [(R + "/routes/" + h, R + "/force") for h in ("fA", "fB")]
for d_, wk in dirs:
    for f in sorted(glob.glob(d_ + "/*.route.json")):
        d = json.load(open(f)); hs, ds = set(), set()
        for p in d["paths"].values():
            n = [x[0] for x in p]
            for a, b in zip(n, n[1:]): hs.add(a + "->" + b); ds.add(b)
        rb = f"{wk}/{d['build']}.rbf"
        if not os.path.exists(rb): continue
        b = np.frombuffer(open(rb, "rb").read(), np.uint8); i = len(rows); rows.append(((b[pos] >> pl) & 1).astype(bool))
        modes[d["design"].split(":")[1] + (" forced" if "force" in wk else "")] += 1
        for h in ins:
            if h in hs: use[h].append(i)
        for v in dsts:
            if v not in ds: und[v].append(i)
M = np.stack(rows); print(len(rows), "builds", dict(modes), flush=True)
res, worse = {}, []
for h, cs in ins.items():
    idx = [ci[c] for c in cs]; U = use[h]; D = und[h.split("->")[1]]
    sw = "pass" if U and M[np.ix_(U, idx)].all() else "flag" if U else "no use"
    ks = [int(M[D, j].sum()) if not basebit[j] else None for j in idx]
    mx = max((k for k in ks if k is not None), default=0)
    res[h] = {"uses": len(U), "sweep": sw, "dual k per cell": ks, "K": len(D)}
    if sw == "flag" or mx > 0: worse.append(h)
print("worse verdicts:", len(worse)); [print("  ", h, res[h]) for h in worse]
json.dump({"_what": __doc__, "builds read per mode": dict(modes), "worse": worse, "switches": res}, open(_a[5], "w"), indent=0)
