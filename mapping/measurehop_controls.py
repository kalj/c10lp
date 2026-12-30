#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""For a measurehop --window result: each cell set in every honoured build, counted in the corpus builds where another
source drives v (negatives) and where u drives another target (source controls).  A cell set in neither consistently is
specific to the hop (a cell its code may lack).  Issue #26 (the one-cell codes).
  measurehop_controls.py               (reads the r3-101 result; writes out/measurehop_r3101_controls.json)
"""
import json, glob, os, sys, collections
sys.path[:0] = ["lib"]
import numpy as np, routegraph as G
m = json.load(open("out/measurehop_r3101.json"))
hops = {k: [tuple(c) for c in e["always set in window"]] for k, e in m.items()}
st = {k: {"neg": 0, "uctl": 0, "negset": collections.Counter(), "uctlset": collections.Counter()} for k in hops}
for rp in glob.glob(os.path.join(__import__("corpusdir").default(), "*.route.json")):
    try: rt = json.load(open(rp))
    except Exception: continue
    edges = set()
    for p in rt.get("paths", {}).values():
        ns = [n[0] for n in p if isinstance(n, list) and n and isinstance(n[0], str)]
        edges |= set(zip(ns, ns[1:]))
    rbf = None
    for k, cells in hops.items():
        u, v = k.split("->")
        hop = (u, v) in edges
        intov = any(b == v for a, b in edges); fromu = any(a == u for a, b in edges)
        kind = "neg" if intov and not hop else "uctl" if fromu and not hop else None
        if not kind: continue
        if rbf is None: rbf = np.frombuffer(open(rp[:-len(".route.json")] + ".rbf", "rb").read(), dtype=np.uint8)
        st[k][kind] += 1
        for c in cells:
            f = G.cell_of(*c)
            st[k][kind + "set"][c] += int((rbf[32 + f[0] * 255 + f[1]] >> f[2]) & 1)
out = {}
for k, cells in hops.items():
    s = st[k]
    spec = [c for c in cells if s["negset"][c] < s["neg"] and s["uctlset"][c] < s["uctl"]]
    out[k] = {"always set": len(cells), "negatives": s["neg"], "source controls": s["uctl"],
              "set in every negative": sum(1 for c in cells if s["neg"] and s["negset"][c] == s["neg"]),
              "set in every source control": sum(1 for c in cells if s["uctl"] and s["uctlset"][c] == s["uctl"]),
              "in neither (hop-specific)": [[list(c), s["negset"][c], s["uctlset"][c]] for c in spec]}
    print(k[:52], {x: y for x, y in out[k].items() if x != "in neither (hop-specific)"}, "hop-specific:", out[k]["in neither (hop-specific)"][:5])
json.dump(out, open("out/measurehop_r3101_controls.json", "w"), indent=1)
