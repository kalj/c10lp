#!/usr/bin/env python3
"""rw106-run/pwcheck.py (Tycho's gate after the first 100 part-2 builds): per data pin Dk (atom q_b[k], PORTADATAIN) the distinct lines (the
route's last node, relative: block's LOCAL_INTERCONNECT I-index) and per read buffer M4K_BUFFER I(n) the distinct onward hops (the node after the
buffer, position made relative to the block), over the route files given. Pass = every D9-D35 and every I0-I17 > 1. Counts only.
  pwcheck.py ROUTE_DIR [...]"""
import sys, json, glob, re, collections
lines, onward, uses = collections.defaultdict(set), collections.defaultdict(set), collections.Counter()
nb = 0
for dr in sys.argv[1:]:
    for f in glob.glob(dr + "/*.route.json"):
        nb += 1
        rc = json.load(open(f.replace("/routes/wA/", "/XX/").replace("/routes/wB/", "/XX/"))) if False else None
        d = json.load(open(f)); site = d["design"].split(":")[2]; sx, sy = (int(v) for v in site[1:].split("_Y"))
        rel = lambda n: re.sub(r"_X(\d+)_Y(\d+)_", lambda m: f"_dx{int(m[1]) - sx}_dy{int(m[2]) - sy}_", n)
        for k, p in d["paths"].items():
            ns = [x[0] for x in p]
            if ns and ns[0].startswith("M4K_BUFFER") and len(ns) > 1:
                i = int(ns[0].rsplit("_I", 1)[1]); onward[i].add(rel(ns[1])); uses["I%d" % i] += 1
        # data pins from the rcfroutes (dest atom) file
        rr = json.load(open(glob.glob("/home/kalle/claude-c10lp-workdir/c10lp-rw106/out/builds/" + d["build"] + ".rcfroutes.json")[0]))
        for sig, bl in rr["nets"].items():
            for x in bl:
                if (x["dest"][1] or "").startswith("PORTADATAIN") and x["path"]:
                    k = int(re.search(r"\[(\d+)\]$", x["dest"][0])[1]); lines[k].add(x["path"][-1].rsplit("_I", 1)[1]); uses["D%d" % k] += 1
print(nb, "builds")
print("lines per data pin:", {f"D{k}": len(lines[k]) for k in range(36)})
print("onward hops per buffer:", {f"I{i}": len(onward[i]) for i in range(36)})
bad = [f"D{k}" for k in range(9, 36) if len(lines[k]) <= 1] + [f"I{i}" for i in range(18) if len(onward[i]) <= 1]
print("uses min D9-35:", min(uses[f"D{k}"] for k in range(9, 36)), "min I0-17:", min(uses[f"I{i}"] for i in range(18)))
print("PASS" if not bad else f"FAIL: {bad}")
