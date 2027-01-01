"""own56-run/reach.py SET N CONFIG... (run in c10lp-own56, C10LP_GOALD=1 C10LP_ENTRY56=1): planning only, no builds. For N targets of
targets.json.gz[SET] (a fixed random sample, seed 5601; N=0: all), per planner CONFIG (base = as r3-288; routed = C10LP_FUZZ_ROUTED_FILE
= bprobe-run/routed_hops.json; translate = + C10LP_FUZZ_TRANSLATE=1): is the probe plannable (rcffuzz Planner.net(u, v) in any of 10 seeds,
as tiersample tries per build), how many controls (u -> another v2 of u in the graph, as tiersample's) plan; by group (hole, rim, next,
interior: groups.py). -> own56-run/reach_SET_N.json"""
import os, sys, json, gzip, random, collections, importlib
sys.path[:0] = ["lib", "flow", "mapping", "/home/kalle/claude-c10lp-workdir/own56-run"]
W = "/home/kalle/claude-c10lp-workdir"; D = W + "/own56-run"
import groups
S, N = sys.argv[1], int(sys.argv[2]); T = json.load(gzip.open(D + "/targets.json.gz"))[S]
if N: T = random.Random(5601).sample(T, N)
res = {}
for cfg in sys.argv[3:]:
    for k in ("C10LP_FUZZ_ROUTED_FILE", "C10LP_FUZZ_TRANSLATE"): os.environ.pop(k, None)
    if cfg in ("routed", "translate"): os.environ["C10LP_FUZZ_ROUTED_FILE"] = W + "/bprobe-run/routed_hops.json"
    if cfg == "translate": os.environ["C10LP_FUZZ_TRANSLATE"] = "1"
    import rcffuzz; importlib.reload(rcffuzz); P = rcffuzz.Planner()
    out = {}
    for h in T:
        u, v = h.split("->")
        ok = sum(1 for s in range(10) if P.net(u, v, set(), set(), random.Random(s)))
        alts = [m for m, _c in P.g.get(u, ()) if m != v]; random.Random(7).shuffle(alts)
        nc = 0
        for v2 in alts[:8]:
            if any(P.net(u, v2, set(), set(), random.Random(100 + s)) for s in range(3)): nc += 1
        out[h] = {"group": groups.group(u, v), "plannable seeds": ok, "alts": len(alts), "controls plannable (of <= 8 tried)": nc, "edge in graph": any(m == v for m, _c in P.g.get(u, ()))}
    c = collections.Counter((r["group"], r["plannable seeds"] > 0, min(r["controls plannable (of <= 8 tried)"], 2)) for r in out.values())
    print(cfg, "plannable", sum(r["plannable seeds"] > 0 for r in out.values()), "of", len(out), "| >= 2 controls", sum(r["controls plannable (of <= 8 tried)"] >= 2 for r in out.values()), flush=True)
    for k in sorted(c): print("  ", k, c[k], flush=True)
    res[cfg] = out; del P
json.dump(res, open(f"{D}/reach_{S}_{N}.json", "w"), indent=0)
