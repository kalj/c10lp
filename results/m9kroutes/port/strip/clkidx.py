#!/usr/bin/env python3
"""Tycho 31 Dec: how does the global clock reach the block?  For every global-clock (BUF) measurement build: the index k
of the block's own hop LAB_CLK_X{x}_Y{y}_I{k} -> BLK_CLK_BUF_X{x}_Y{y}_I{k} (route record), against the set cells of
records.jsonl.gz (mkrec.py; line 3*i = build i's own block) in frames -40..-12.  Per index: cells set in >= 99% of its
builds and <= 1% of the other BUF builds; with rates in I0/I1 builds and unused blocks as controls.  clkidx.py OUT.json"""
import sys, os, json, gzip, pickle, re, collections
W = "/home/kalle/claude-c10lp-workdir"; OUTF = os.path.abspath(sys.argv[1])
o = pickle.load(open(W + "/m9kread/all2.pkl", "rb"))
sys.path.insert(0, W + "/m9kread"); os.environ["C10LP_GOALD"] = "1"; _a = sys.argv; sys.argv = ["x"]; import read1; sys.argv = _a
os.chdir(W + "/c10lp-m9kread")
idx = {}; how = collections.Counter()
for i, r in enumerate(o):
    if r["clock"] != "BUF": continue
    for d_, wk in read1.SRC:
        p = os.path.join(d_, r["f"])
        if os.path.exists(p): break
    d = json.load(open(p)); ks = set()
    for pth in d["paths"].values():
        ns = [n[0] for n in pth]
        for a, b in zip(ns, ns[1:]):
            m = re.fullmatch(r"BLK_CLK_BUF_" + r["site"] + r"_N0_I(\d+)", b)
            if m: ks.add((a.split("_X")[0], int(m.group(1)), a.split("_N0_")[0].endswith(r["site"])))
    idx[i] = sorted(ks); how[str(sorted(ks))[:80]] += 1
L = {}; F = lambda c: -40 <= c[0] <= -12
for j, l in enumerate(gzip.open(W + "/strip/records.jsonl.gz", "rt")):
    r = json.loads(l); i = j // 3
    if j % 3 == 0: L[i] = (o[i]["site"], o[i]["clock"], {tuple(c) for c in r["cells"] if F(c)}); assert list(r["site"]) == [int(o[i]["site"][1:].split("_Y")[0]), int(o[i]["site"].split("_Y")[1])]
    else: L.setdefault(("u", i, j), ("-", "unused", {tuple(c) for c in r["cells"] if F(c)}))
by = collections.defaultdict(list)
for i, ks in idx.items():
    if len(ks) == 1: by[ks[0][1]].append(i)
other_clk = [v[2] for k, v in L.items() if not isinstance(k, tuple) and v[1] != "BUF"]
unused = [v[2] for k, v in L.items() if isinstance(k, tuple)]
res = {"hop kinds per build (first 80 chars)": dict(how), "per index": {}}
for k, ii in sorted(by.items()):
    n = collections.Counter(c for i in ii for c in L[i][2])
    rest = [i for kk, jj in by.items() if kk != k for i in jj]
    m = collections.Counter(c for i in rest for c in L[i][2])
    cells = [c for c in n if n[c] >= 0.99 * len(ii) and m[c] <= 0.01 * max(1, len(rest))]
    res["per index"][f"I{k}"] = {"builds": len(ii), "sites": dict(collections.Counter(L[i][0] for i in ii)),
        "cells": [{"cell": list(c), "set with this index": [n[c], len(ii)], "other BUF indices": [m[c], len(rest)],
                   "I0/I1 builds": [sum(c in s for s in other_clk), len(other_clk)], "unused blocks": [sum(c in s for s in unused), len(unused)]} for c in sorted(cells)],
        "(-24,-34) set": [n[(-24, -34)], len(ii)]}
for s in ("X13_Y28", "X25_Y1"):
    ii = [i for i in idx if L[i][0] == s]
    res[s] = {"index counts": dict(collections.Counter(str(idx[i]) for i in ii))}
miss = [i for i in idx if L[i][0] not in ("X13_Y28", "X25_Y1") and (-24, -34) not in L[i][2]]
res["builds elsewhere without (-24,-34)"] = {"n": len(miss), "index": dict(collections.Counter(str(idx[i]) for i in miss))}
json.dump(res, open(OUTF, "w"), indent=1)
for k, v in res["per index"].items(): print(k, v["builds"], len(v["sites"]), "sites", [(c["cell"], c["set with this index"], c["other BUF indices"], c["I0/I1 builds"][0], c["unused blocks"][0]) for c in v["cells"]], "(-24,-34)", v["(-24,-34) set"])
print({s: res[s] for s in ("X13_Y28", "X25_Y1")}); print(res["builds elsewhere without (-24,-34)"]); print(res["hop kinds per build (first 80 chars)"])
