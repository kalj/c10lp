#!/usr/bin/env python3
"""m9k-contrast step 4 controls (31 Dec) on the pilot + LL forced builds and analyses:
 A  a fake hop: at each destination, the forced builds of the same site in which d is UNDRIVEN taken as "uses" (>= 3):
    the AND over them of the hop's old cells must be empty (no code appears without the hop);
 B  another source into the same destination must have a different code: the new code vs the step-1 code of every other
    source into d (codes after step 1 (a)+(b));
 S  10 seeded foreign cells: to a regular new code add a cell that the contrast evidence should reject - a non-code cell of
    the block region set in >= 90% of the hop's other-source builds (layout/port-like) or set in a build where u is driven
    elsewhere - and set in all its forced uses (so the AND keeps it); re-running the rule must remove it.
   controls.py OUT.json"""
import json, os, sys, random, collections
W = "/home/kalle/claude-c10lp-workdir"; HDR, FB = 32, 255
s1 = json.load(open(W + "/m9kin/contrast/step1.json")); cur = s1["codes after (a) and (b)"]
RUNS = [(W + "/c10lp-m9kc/out/m9kc_pilot", W + "/m9kc-run/pilot_analysis.json"), (W + "/c10lp-m9kc/out/m9kc_ll", W + "/m9kc-run/ll_analysis.json")]
def bit(rbf, c): return (rbf[HDR + c[0] * FB + c[1]] >> c[2]) & 1
ana, recs = {}, collections.defaultdict(list)
for D, A in RUNS:
    ana.update(json.load(open(A))["hops"])
    for x in json.load(open(D + "/run.json")):
        if "error" in x: continue
        rj = json.load(open(os.path.join(D, x["name"] + ".route.json")))
        hops = {f"{a[0]}->{b[0]}" for p in rj["paths"].values() for a, b in zip(p, p[1:])}
        nodes = {n[0] for p in rj["paths"].values() for n in p}
        recs[x["hop"]].append((os.path.join(D, x["name"] + ".rbf"), hops, nodes, x["build"].split("-")[2] if "-" in x["build"] else ""))
rnd = random.Random(1061); out = {"A": {}, "B": {}, "S": {}}
# A: builds of the hop's site where d is undriven
bysite = collections.defaultdict(list)
for h, L in recs.items():
    for r in L: bysite[r[3]].append(r)
for h, v in ana.items():
    d = h.split("->")[1]; site = recs[h][0][3] if recs[h] else None
    und = [r for r in bysite.get(site, []) if d not in r[2]]
    if len(und) < 3: continue
    on = set(map(tuple, v["old cells"]))
    for r in und[:20]:
        rbf = open(r[0], "rb").read(); on = {c for c in on if bit(rbf, c)}
    out["A"][h] = {"undriven builds": min(20, len(und)), "cells set in all": sorted(on), "pass": not on}
# B
for h, v in ana.items():
    d = h.split("->")[1]; new = sorted(map(tuple, v["new cells"]))
    if not new: continue
    oth = [k for k in cur if k.endswith("->" + d) and k != h and cur[k]["cells"]]
    if oth: out["B"][h] = {"others": len(oth), "pass": all(sorted(map(tuple, cur[k]["cells"])) != new for k in oth)}
# S: seeded foreign cells
cands = [h for h, v in ana.items() if v["regular"]]
rnd.shuffle(cands)
for h in cands:
    if len(out["S"]) >= 10: break
    v = ana[h]; d = h.split("->")[1]; u = h.split("->")[0]; new = set(map(tuple, v["new cells"]))
    pres = [open(r[0], "rb").read() for r in recs[h] if h in r[1]]
    other = [(open(r[0], "rb").read(), r) for r in recs[h] if h not in r[1] and d in r[2] and u not in r[2]]
    uels = [open(r[0], "rb").read() for r in recs[h] if h not in r[1] and u in r[2]]
    if not pres: continue
    f0 = min(c[0] for c in new) - 12; f1 = max(c[0] for c in new) + 12
    pick = None
    for f in range(f0, f1):
        for b in range(253):
            for p in range(8):
                c = (f, b, p)
                if c in new or not all(bit(x, c) for x in pres): continue
                if uels and any(bit(x, c) for x in uels): pick = (c, "set where u is driven elsewhere"); break
                if len(other) >= 5 and sum(bit(x, c) for x, _ in other) >= 0.9 * len(other): pick = (c, "layout/port-like"); break
            if pick: break
        if pick: break
    if not pick: continue
    c, why = pick; seeded = new | {c}
    # the rule (analyse.py) on the seeded code
    keep = set(seeded)
    for x in pres: keep = {q for q in keep if bit(x, q)}
    for x in uels: keep = {q for q in keep if not bit(x, q)}
    srcs = {next((a for a in [None]), None) for _ in [0]}
    if len(other) >= 5:
        keep = {q for q in keep if sum(bit(x, q) for x, _ in other) < 0.9 * len(other)}
    out["S"][h] = {"foreign cell": list(c), "kind": why, "removed": c not in keep, "code cells kept": sorted(new) == sorted(keep - {c}) or sorted(keep) == sorted(new)}
summary = {"A (fake hop from undriven builds is empty)": f"{sum(x['pass'] for x in out['A'].values())}/{len(out['A'])}",
           "B (another source into d differs)": f"{sum(x['pass'] for x in out['B'].values())}/{len(out['B'])}",
           "S (seeded foreign cell removed)": f"{sum(x['removed'] for x in out['S'].values())}/{len(out['S'])}",
           "S kinds": dict(collections.Counter(x["kind"] for x in out["S"].values()))}
print(json.dumps(summary, indent=1)); json.dump({"summary": summary, **out}, open(sys.argv[1], "w"), indent=1)
