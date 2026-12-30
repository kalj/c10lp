#!/usr/bin/env python3
"""exact-hop forcing: per target hop, forced tries honoured / not, with RCF messages, over every exforce2 build
(incl. the ex_5 builds stopped at 20:22). Prints the hops never honoured; writes refused.json and perhop.json."""
import json, glob, collections, os
W = "/home/kalle/claude-c10lp-workdir"; D = W + "/exforce"
t = json.load(open(D + "/targets.json")); ts = set(t)
neg = set(json.load(open(W + "/own77/reforce/controls2.json"))["neg"])
per = {h: {"tries": 0, "honoured": 0, "msgs": collections.Counter()} for h in t}
nb = 0
for f in glob.glob(W + "/c10lp-bprobe2/out/exforce2_builds/*/*.route.json"):
    try: d = json.load(open(f))
    except (OSError, ValueError): continue
    nb += 1; fm = d.get("forced_msg") or {}
    for h, v in (d.get("forced") or {}).items():
        if h in ts:
            per[h]["tries"] += 1; per[h]["honoured"] += bool(v)
            if not v: per[h]["msgs"][str(fm.get(h, "?"))[:80]] += 1
ref = {h: {"tries": p["tries"], "msgs": dict(p["msgs"]), "negative control": h in neg} for h, p in per.items() if p["tries"] and not p["honoured"]}
json.dump({h: {**p, "msgs": dict(p["msgs"])} for h, p in per.items()}, open(D + "/perhop.json", "w"), indent=0)
json.dump(ref, open(D + "/refused.json", "w"), indent=1)
c = collections.Counter("honoured" if p["honoured"] else "refused every try" if p["tries"] else "not tried" for p in per.values())
print(nb, "builds;", dict(c), "| negatives refused", sum(r["negative control"] for r in ref.values()), "of", len(neg))
for h, r in sorted(ref.items()):
    print(f'{h}  tries {r["tries"]}  {"NEG " if r["negative control"] else ""}{r["msgs"]}')
