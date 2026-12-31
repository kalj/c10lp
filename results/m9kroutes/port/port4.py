#!/usr/bin/env python3
"""m9kport step 4 (31 Dec): the unnamed bits of the 17,248 measurement builds (m9k-read "left": not named by the block
reader, not in a routed hop's code) minus the cells of every address net's measured port code (step2_raw.json, per
(layout, logical port, line)); what is left per layout, and by offset (frame - F[X], unrolled - row origin) with the
share of builds per layout in which it is set.   port4.py OUT.json"""
import json, pickle, os, re, sys, collections
W = "/home/kalle/claude-c10lp-workdir"
o = pickle.load(open(W + "/m9kread/all2.pkl", "rb"))
S = json.load(open("step2_raw.json"))["codes"]
SRC = [W + "/c10lp-m9k/out/m9kroutes2", W + "/c10lp-m9kp/out/m9kroutes2p"]
def rec(fn):
    for d in SRC:
        p = os.path.join(d, fn)
        if os.path.exists(p): return json.load(open(p))
n = collections.Counter(); before = collections.Counter(); after = collections.Counter(); off = collections.defaultdict(collections.Counter)
for r in o:
    d = rec(r["f"]); ly = r["layout"]; sub = set()
    for k, v in d["dests"].items():
        m = re.match(r"PORTAADDR\[(\d+)\]", v[1] or "")
        if m and d["paths"].get(k) and d["paths"][k][-1][0].startswith("LOCAL_INTERCONNECT"):
            c = S.get(f"{ly},{m[1]},{d['paths'][k][-1][0].rsplit('_I', 1)[1]}")
            if c: sub |= {tuple(x) for x in c["code"]}
    left = {tuple(c) for c in r["left"]}; rest = left - sub
    n[ly] += 1; before[ly] += len(left); after[ly] += len(rest)
    for c in rest: off[ly][c] += 1
tab = {ly: {"builds": n[ly], "unnamed per block before": round(before[ly] / n[ly], 1), "after the port codes": round(after[ly] / n[ly], 1)} for ly in sorted(n)}
offs = {ly: [[list(c), k, round(k / n[ly], 3)] for c, k in sorted(off[ly].items(), key=lambda z: -z[1])] for ly in sorted(n)}
reg = {ly: dict(collections.Counter("shared with LAB X-1 (< 0)" if c[0] < 0 else "array frames (0-255)" if c[0] < 256 else "block routing frames (256+)" for c, k in off[ly].items() if k / n[ly] >= 0.5)) for ly in sorted(n)}
tot = {"before": round(sum(before.values()) / len(o), 1), "after": round(sum(after.values()) / len(o), 1)}
print(json.dumps(tab, indent=1)); print(tot); print("offsets set in >= 50% of a layout's builds, by region:", json.dumps(reg))
json.dump({"_what": __doc__, "per layout": tab, "all": tot, "offsets >= 50% by region": reg, "by offset": offs}, open(sys.argv[1], "w"), indent=0)
