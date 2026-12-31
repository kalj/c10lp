#!/usr/bin/env python3
"""m9kport step 2 (31 Dec): measure the code of every (port, line), line -> PORTAADDR[k], from the 17,248 measurement builds
(m9k-read all2.pkl unnamed bits, offsets (frame - F[X], unrolled - row origin); route-code cells already removed).
Region: the address mux banks, frames -16..-4 and 254..263, rows -40..0.
Per (port, line): AND over its uses of the unnamed bits in the region, minus OR over the builds where port k is driven
from ANOTHER line (contrast; same layouts).  Per site as well (>= 3 uses at the site): is the code the same at every
site (the model assumes it)?  Compared with the old model (m9k_addr.json): agree / disagree / not in the model.
    port2.py OUT.json"""
import json, pickle, os, re, sys, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
W = "/home/kalle/claude-c10lp-workdir"
import importlib.util
spec = importlib.util.spec_from_file_location("p1", os.path.join(os.path.dirname(os.path.abspath(__file__)), "port1lib.py"))
o = pickle.load(open(W + "/m9kread/all2.pkl", "rb"))
SRC = [W + "/c10lp-m9k/out/m9kroutes2", W + "/c10lp-m9kp/out/m9kroutes2p"]
M = json.load(open(W + "/c10lp-m9kread/out/m9k_addr.json")); BANKS = {"A": (9, range(-1, 4)), "B": (275, range(270, 275))}; SHIFT = 14
def model(port, line):
    b = "A" if port == 0 else "B"; lm = M["lines"][b].get(str(line)); pr = M["ports"].get(str(port))
    if lm is None or pr is None: return None
    gf, s = lm; ra, rb = pr
    return sorted({(gf - SHIFT, ra if s < 2 else rb), (BANKS[b][0] - SHIFT, ra if s % 2 == 0 else rb)})
def region(c): return (-16 <= c[0] <= -4 or 254 <= c[0] <= 263) and -40 <= c[1] <= 0
def rec(fn):
    for d in SRC:
        p = os.path.join(d, fn)
        if os.path.exists(p): return json.load(open(p))
use = []                                    # per build: {port: line}
for r in o:
    d = rec(r["f"]); pl = {}
    for k, v in d["dests"].items():
        m = re.match(r"PORTAADDR\[(\d+)\]", v[1] or "")
        if m and d["paths"].get(k) and d["paths"][k][-1][0].startswith("LOCAL_INTERCONNECT"):
            pl[int(m[1])] = int(d["paths"][k][-1][0].rsplit("_I", 1)[1])
    use.append(pl)
L = [{tuple(c) for c in r["left"] if region(c)} for r in o]
byp = collections.defaultdict(list)
for i, pl in enumerate(use):
    for p, l in pl.items(): byp[(p, l)].append(i)
ports = collections.defaultdict(list)
for i, pl in enumerate(use):
    for p in pl: ports[p].append(i)
res = {}; cmpc = collections.Counter(); sitec = collections.Counter()
for (p, l), idx in sorted(byp.items()):
    A = set.intersection(*(L[i] for i in idx))
    other = [i for i in ports[p] if use[i][p] != l]
    O = set().union(*(L[i] for i in other)) if other else set()
    code = sorted(A - O)
    bys = collections.defaultdict(list)
    for i in idx: bys[o[i]["site"]].append(i)
    sc = {}
    for s, ii in bys.items():
        if len(ii) >= 3:
            oth = [i for i in other if o[i]["site"] == s]
            sc[s] = sorted(set.intersection(*(L[i] for i in ii)) - (set().union(*(L[i] for i in oth)) if oth else set()))
    same = len({tuple(v) for v in sc.values()}) <= 1
    sitec["one code at every site" if same and sc else "differs between sites" if sc else "< 3 uses at every site"] += 1
    mo = model(p, l)
    v = "not in the model" if mo is None else "agrees" if code == mo else "model cells within the code" if set(mo) <= set(code) else "disagrees"
    cmpc[v] += 1
    res[f"{p},{l}"] = {"uses": len(idx), "contrast builds": len(other), "code": code, "model": mo, "vs model": v, "sites": len(bys), "sites with >= 3 uses": len(sc),
                       "per site": {s: c for s, c in sc.items()} if not same else None, "layouts": dict(collections.Counter(o[i]["layout"] for i in idx))}
sz = collections.Counter(min(len(v["code"]), 4) for v in res.values())
summary = {"pairs": len(res), "vs model": dict(cmpc), "site independence": dict(sitec), "code sizes (4 = 4+)": dict(sorted(sz.items())),
           "ports seen": sorted({int(k.split(",")[0]) for k in res})}
print(json.dumps(summary, indent=1))
json.dump({"_what": __doc__, "summary": summary, "pairs": res}, open(sys.argv[1], "w"), indent=1)
