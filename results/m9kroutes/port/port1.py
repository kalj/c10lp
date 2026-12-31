#!/usr/bin/env python3
"""m9kport step 1 (31 Dec, Tycho): the last hop of each address net, LOCAL_INTERCONNECT line -> PORTAADDR[k], has cells of its
own that were never subtracted (a port is not a route node).  Old model: c10lp mapping/m9kaddr.py + out/m9k_addr.json
(9x512 corpus): port k picks line I with two cells, (group frame of the line, one of the port's two rows) and (the bank's
enable frame, one of the two rows); frames relative to the block column's first frame (next LAB column's f0 - 300 =
F[X] - 14 in m9k-read's offsets), rows relative to the row anchor (= m9k-read's unrolled origin).
Here: per measurement build (m9k-read all2.pkl, 17,248 builds) take (port, line) of every address net from its route
record, convert the model's cells to m9k-read offsets, subtract them from the build's unnamed bits ("left"), and recount
per layout.  Also: per (port, line) whether the model knows it, and whether its two cells are among the build's unnamed
bits.    port1.py OUT.json"""
import json, pickle, os, re, sys, collections
W = "/home/kalle/claude-c10lp-workdir"
SRC = [W + "/c10lp-m9k/out/m9kroutes2", W + "/c10lp-m9kp/out/m9kroutes2p"]
M = json.load(open(W + "/c10lp-m9kread/out/m9k_addr.json"))
BANKS = {"A": (9, range(-1, 4)), "B": (275, range(270, 275))}
SHIFT = 14                                   # F[X] - (col[X+1] - 300): 517 - 503, 1185 - 1171
def cells(port, line):
    b = "A" if port == 0 else "B"; lm = M["lines"][b].get(str(line)); pr = M["ports"].get(str(port))
    if lm is None or pr is None: return None
    gf, s = lm; ra, rb = pr
    return sorted({(gf - SHIFT, ra if s < 2 else rb), (BANKS[b][0] - SHIFT, ra if s % 2 == 0 else rb)})
o = pickle.load(open(W + "/m9kread/all2.pkl", "rb"))
def rec(fn):
    for d in SRC:
        p = os.path.join(d, fn)
        if os.path.exists(p): return json.load(open(p))
before, after, n = collections.Counter(), collections.Counter(), collections.Counter()
pairs = collections.defaultdict(lambda: {"builds": 0, "model": None, "both cells unnamed": 0, "layouts": collections.Counter()})
left_after = []
for r in o:
    d = rec(r["f"]); lay = r["layout"]; left = {tuple(c) for c in r["left"]}
    sub = set()
    for k, v in d["dests"].items():
        m = re.match(r"PORTAADDR\[(\d+)\]", v[1] or "")
        if not m or not d["paths"].get(k): continue
        last = d["paths"][k][-1][0]
        if not last.startswith("LOCAL_INTERCONNECT"): continue
        port, line = int(m[1]), int(last.rsplit("_I", 1)[1]); c = cells(port, line)
        P = pairs[(port, line)]; P["builds"] += 1; P["layouts"][lay] += 1; P["model"] = c
        if c:
            sub |= set(c)
            if set(c) <= left: P["both cells unnamed"] += 1
    n[lay] += 1; before[lay] += len(left); after[lay] += len(left - sub)
    left_after.append(sorted(left - sub))
tab = {l: {"builds": n[l], "unnamed per block before": round(before[l] / n[l], 1), "after the port model": round(after[l] / n[l], 1)} for l in sorted(n)}
tot = {"before": round(sum(before.values()) / len(o), 1), "after": round(sum(after.values()) / len(o), 1)}
pc = collections.Counter("not in the model" if P["model"] is None else "both cells unnamed in every build" if P["both cells unnamed"] == P["builds"] else "both unnamed in some builds" if P["both cells unnamed"] else "never both unnamed" for P in pairs.values())
print(json.dumps(tab, indent=1)); print(tot); print(dict(pc))
json.dump({"_what": __doc__, "per layout": tab, "all": tot, "pairs": dict(pc),
           "per pair": {f"{p},{l}": {**v, "layouts": dict(v["layouts"])} for (p, l), v in sorted(pairs.items())}}, open(sys.argv[1], "w"), indent=1)
pickle.dump(left_after, open(os.path.join(os.path.dirname(sys.argv[1]), "left_after1.pkl"), "wb"))
