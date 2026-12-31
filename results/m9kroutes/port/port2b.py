#!/usr/bin/env python3
"""m9kport step 2 (31 Dec), second version.  The first (port2.py) keyed codes by the LOGICAL port PORTAADDR[k] and used a
contrast over builds where port k took another line; that removed the cells lines share (enable cells), and the logical
port maps to a different physical port per layout (1x8192 has 13).  Here:
 - physical port = the two rows the (layout, logical port)'s codes use most (AND over uses, region frames -16..-4 and
   254..263, rows -40..0, from m9k-read's unnamed bits, offsets (frame - F[X], unrolled - row origin));
 - code per (layout, logical port, line) = AND over its uses, restricted to the physical port's two rows;
 - site independence: per site with >= 5 uses the same restricted AND; one code at every site or not;
 - layout independence: per (physical port, line) the codes from different layouts;
 - input: M9KPORT_RAW = rawreg.py output (raw bits beyond the baseline); without it m9k-read's unnamed bits (first run)
 - against the old model (m9k_addr.json, 9x512 numbering; frame shift 14): per (physical port, line).   port2b.py OUT.json"""
import json, pickle, os, re, sys, collections
W = "/home/kalle/claude-c10lp-workdir"
o = pickle.load(open(W + "/m9kread/all2.pkl", "rb"))
SRC = [W + "/c10lp-m9k/out/m9kroutes2", W + "/c10lp-m9kp/out/m9kroutes2p"]
M = json.load(open(W + "/c10lp-m9kread/out/m9k_addr.json")); BANKS = {"A": (9, range(-1, 4)), "B": (275, range(270, 275))}; SHIFT = 14
PHYS9 = {("A" if k == "0" else "B", tuple(sorted(v))): int(k) for k, v in M["ports"].items()}   # (bank, row pair) -> 9x512 port number of the model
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
use = []
for r in o:
    d = rec(r["f"]); pl = {}
    for k, v in d["dests"].items():
        m = re.match(r"PORTAADDR\[(\d+)\]", v[1] or "")
        if m and d["paths"].get(k) and d["paths"][k][-1][0].startswith("LOCAL_INTERCONNECT"):
            pl[int(m[1])] = int(d["paths"][k][-1][0].rsplit("_I", 1)[1])
    use.append(pl)
L = pickle.load(open(os.environ["M9KPORT_RAW"], "rb")) if os.environ.get("M9KPORT_RAW") else [{tuple(c) for c in r["left"] if region(c)} for r in o]   # (31 Dec) raw region bits (rawreg.py)
lay = [r["layout"] for r in o]
by = collections.defaultdict(list)
for i, pl in enumerate(use):
    for p, l in pl.items(): by[(lay[i], p, l)].append(i)
AND = {k: set.intersection(*(L[i] for i in v)) for k, v in by.items() if len(v) >= 3}
rows = collections.defaultdict(collections.Counter); bank = collections.defaultdict(collections.Counter)
for (ly, p, l), A in AND.items():
    for c in A: rows[(ly, p)][c[1]] += 1; bank[(ly, p)]["A" if c[0] < 0 else "B"] += 1
# (31 Dec, v2) a physical port is (bank, row pair): each row pair carries one port in bank A's frames and one in bank B's
phys = {k: (bank[k].most_common(1)[0][0], tuple(sorted(r for r, _n in c.most_common(2)))) for k, c in rows.items() if len(c) >= 2}
res = {}; sitec = collections.Counter(); sz = collections.Counter()
for (ly, p, l), A in AND.items():
    pr = phys.get((ly, p))
    if not pr: continue
    code = sorted(c for c in A if c[1] in pr[1] and (c[0] < 0) == (pr[0] == "A"))
    bys = collections.defaultdict(list)
    for i in by[(ly, p, l)]: bys[o[i]["site"]].append(i)
    sc = {s: tuple(sorted(c for c in set.intersection(*(L[i] for i in ii)) if c[1] in pr[1] and (c[0] < 0) == (pr[0] == "A"))) for s, ii in bys.items() if len(ii) >= 5}
    one = len(set(sc.values())) <= 1
    sitec[("one code at every site" if one else "differs between sites") if sc else "no site with >= 5 uses"] += 1
    sz[len(code) if len(code) < 4 else "4+"] += 1
    res[(ly, p, l)] = {"uses": len(by[(ly, p, l)]), "physical port": list(pr[:1]) + [list(pr[1])], "code": code, "sites >= 5 uses": len(sc), "one code at every site": one,
                       "site codes": None if one else {s: list(c) for s, c in sc.items()}}
# layout independence per (physical port, line)
def pr_key(v): return (v["physical port"][0], tuple(v["physical port"][1]))
byphys = collections.defaultdict(dict)
for (ly, p, l), v in res.items(): byphys[(pr_key(v), l)][ly] = tuple(v["code"])
layc = collections.Counter(); mcmp = collections.Counter()
for (pr, l), d in byphys.items():
    layc["one code in every layout" if len(set(d.values())) == 1 else "differs between layouts"] += 1
    if pr in PHYS9:
        mo = model(PHYS9[pr], l); codes = set(d.values())
        mcmp["not in the model" if mo is None else "agrees (every layout)" if codes == {tuple(mo)} else "agrees in some layouts" if tuple(mo) in codes else "disagrees"] += 1
    else: mcmp["physical port not in the model"] += 1
summary = {"(layout, logical port, line) with >= 3 uses": len(res), "code sizes": {str(k): n for k, n in sz.items()}, "site independence": dict(sitec),
           "(physical port, line) pairs": len(byphys), "layout independence": dict(layc), "vs old model": dict(mcmp),
           "physical ports (row pairs) per layout": {ly: {p: list(phys[(ly, p)]) for (l_, p) in sorted(phys) if l_ == ly} for ly in sorted({k[0] for k in phys})}}
print(json.dumps({k: v for k, v in summary.items() if k != "physical ports (row pairs) per layout"}, indent=1))
json.dump({"_what": __doc__, "summary": summary, "codes": {f"{k[0]},{k[1]},{k[2]}": v for k, v in sorted(res.items())},
           "by physical port": {f"{pr[0]}|{list(pr[1])},{l}": {ly: list(c) for ly, c in d.items()} for (pr, l), d in sorted(byphys.items())}}, open(sys.argv[1], "w"), indent=0)
