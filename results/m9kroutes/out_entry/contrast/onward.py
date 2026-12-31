#!/usr/bin/env python3
"""Tycho 31 Dec, point 2: does a "follows the destination" cell change with the ONWARD input the destination local line
feeds?  Measurement builds (17,248) where the destination line ends a net (any source): the sink's physical input
(route record "dests": [cell, logical, physical]); the cell's state per physical input.  A cell set for every input
(>= 2 inputs with >= 3 builds each) does not follow the onward input; set for some inputs only: it belongs to the onward
switch.   onward.py VERDICTS.json OUT.json"""
import sys, os, json, glob, collections
import numpy as np
W = "/home/kalle/claude-c10lp-workdir"; HDR, FB = 32, 255
V = json.load(open(sys.argv[1]))["hops"]; OUTF = os.path.abspath(sys.argv[2])
sys.path.insert(0, W + "/m9kread"); os.environ["C10LP_GOALD"] = "1"; _a = sys.argv; sys.argv = ["x"]; import read1; sys.argv = _a
want = collections.defaultdict(list)                     # dest line -> [(hop, cell)]
for h, v in V.items():
    for c in v["cells"]:
        if c["verdict v2"] == "follows the destination": want[h.split("->")[1]].append((h, tuple(c["cell"])))
os.chdir(W + "/c10lp-m9kread")
st = collections.defaultdict(lambda: collections.defaultdict(lambda: [0, 0]))   # (hop, cell) -> (port, via hop?) -> [n, set]
for d_, wk in read1.SRC:
    for f in glob.glob(d_ + "/*.route.json"):
        d = json.load(open(f)); hit = []
        for k, p in d["paths"].items():
            ns = [n[0] for n in p]
            if ns and ns[-1] in want and k in d.get("dests", {}):
                hit.append((ns[-1], d["dests"][k][2], ns[-2] if len(ns) > 1 else None))
        if not hit: continue
        rb = read1.rbf_of(f, wk, d)
        if not rb: continue
        r = np.frombuffer(open(rb, "rb").read(), np.uint8)
        for line, port, src in hit:
            for h, c in want[line]:
                s = st[(h, c)][(port, "this hop" if src == h.split("->")[0] else "other source")]
                s[0] += 1; s[1] += int((r[HDR + c[0] * FB + c[1]] >> c[2]) & 1)
res = {}; summ = collections.Counter()
for (h, c), d in st.items():
    ports = collections.defaultdict(lambda: [0, 0])
    for (port, _src), (n, k) in d.items(): ports[port][0] += n; ports[port][1] += k
    big = {p: v for p, v in ports.items() if v[0] >= 3}
    if len(big) < 2: v = "fewer than 2 onward inputs seen"
    elif all(k == n for n, k in big.values()): v = "set for every onward input (does not follow the onward switch)"
    elif any(k == 0 for n, k in big.values()) and any(k == n for n, k in big.values()): v = "set for some inputs only (belongs to the onward switch)"
    else: v = "mixed"
    summ[v] += 1
    res.setdefault(h, {})[str(list(c))] = {"verdict": v, "per onward input (n, set)": {p: big.get(p, ports[p]) for p in sorted(ports)},
                                           "per (input, source)": {f"{p} / {s}": x for (p, s), x in sorted(d.items())}}
print(json.dumps(summ, indent=1))
json.dump({"_what": __doc__, "summary": summ, "hops": res}, open(OUTF, "w"), indent=1)
