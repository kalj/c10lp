#!/usr/bin/env python3
"""r3-263 per-group table: designs, certified, identical, false, entered switches used (out/entry71_codes.json keys) and
those switches per position class of the target (mapping/indegree.pclass of the switch's target node).
  cd <checkout>; python3 cov263.py RES_EDGE RES_HOLE RES_M9K [RES_EDGE1B]
(edge1b added 2026-12-23 ~17:25; also prints the entered switches per target pclass over the whole entry71_codes.json)"""
import collections, json, os, re, sys
sys.path[:0] = ["mapping", "lib"]
from indegree import pclass
e = set(k for k in json.load(open("out/entry71_codes.json")) if not k.startswith("_"))
NODE = re.compile(r"_X(\d+)_Y(\d+)_")
rows = ["| group | designs | certified | identical | false | designs using >= 1 entered switch | distinct entered switches | by target pclass (distinct) | uses by target pclass |",
        "|---|---|---|---|---|---|---|---|---|"]
alld = set()
for name, f in zip(("edge", "hole", "m9k", "edge1b"), sys.argv[1:5]):
    if not os.path.exists(f):
        rows.append(f"| {name} | 0 | - | - | - | - | - | - | - |"); continue
    r = json.load(open(f))
    cert = [v for v in r.values() if v.get("certified")]
    ident = sum(1 for v in cert if v.get("identical")); false = sum(1 for v in cert if v.get("false_certificate"))
    used = 0; dist = set(); uses = collections.Counter()
    for v in cert:
        u = e.intersection(v.get("switches") or {})
        if u: used += 1
        dist |= u
        for s in u:
            m = NODE.search(s.split("->")[1]); uses[pclass(int(m[1]), int(m[2]))] += 1
    byc = collections.Counter()
    for s in dist:
        m = NODE.search(s.split("->")[1]); byc[pclass(int(m[1]), int(m[2]))] += 1
    alld |= dist
    fmt = lambda c: ", ".join(f"{k} {n}" for k, n in sorted(c.items())) or "-"
    rows.append(f"| {name} | {len(r)} | {len(cert)} ({100 * len(cert) // max(len(r), 1)}%) | {ident} | {false} | {used} | {len(dist)} | {fmt(byc)} | {fmt(uses)} |")
print("\n".join(rows))
allc = collections.Counter()
for s in e:
    m = NODE.search(s.split("->")[1]); allc[pclass(int(m[1]), int(m[2]))] += 1
print(f"\nAll groups: {len(alld)} distinct entered switches used (of {len(e)}). The {len(e)} entered switches "
      "(out/entry71_codes.json) by target pclass: " + ", ".join(f"{k} {n:,}" for k, n in sorted(allc.items())) + ".")
