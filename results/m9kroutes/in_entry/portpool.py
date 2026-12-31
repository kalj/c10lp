#!/usr/bin/env python3
"""m9kport: port-code entry at the standard of the outputs (31 Dec, Tycho item 2).  Per (physical port, line) code
(step 2 raw, layout-independent: one code per physical port and line):
 uses on each side: measurement builds (17,248, raw.pkl) and holdout builds (8,624, rawh.pkl) routing a logical port that
   maps to this physical port from this line;
 pooled far test: per site the AND of the raw region bits (frames -16..-4 and 254..263, rows -40..0 relative to the block)
   over all uses at that site, minus the code; the intersection over the sites (needs >= 3 sites, >= 10 uses outside each
   site); each surviving cell must be 0 in builds at those sites in which the physical port is not driven at all;
 hidden-cell control: one code cell is left in the AND; it must come back as a survivor;
 verdict "in": step 3 passed (sweep, dual 0, 0 wrong decodes) for every logical (layout, port) mapped to it, >= 10 uses on
   each side, pooled and no surviving cell.  Limit: far cells only within the raw region.   portpool.py OUT.json"""
import json, pickle, os, re, sys, collections, random
W = "/home/kalle/claude-c10lp-workdir"
sys.path.insert(0, W + "/m9kread"); os.environ["C10LP_GOALD"] = "1"; _a = sys.argv; sys.argv = ["x"]; import read1; sys.argv = _a
o = pickle.load(open(W + "/m9kread/all2.pkl", "rb")); RM = pickle.load(open(W + "/m9kport/raw.pkl", "rb")); H = pickle.load(open(W + "/m9kport/rawh.pkl", "rb"))
S2 = json.load(open(W + "/m9kport/step2_raw.json"))["codes"]; S3 = json.load(open(W + "/m9kport/step3.json"))["codes"]
phys = {}; code = {}; logical = collections.defaultdict(list)
for k, v in S2.items():
    ly, p, l = k.split(","); pr = (v["physical port"][0], tuple(v["physical port"][1]))
    phys[(ly, int(p))] = pr
    if v["code"]: code[(pr, int(l))] = [tuple(c) for c in v["code"]]; logical[(pr, int(l))].append(k)
def rec(fn):
    for d, _w in read1.SRC:
        p = os.path.join(d, fn)
        if os.path.exists(p): return json.load(open(p))
B = []                                                       # (side, site, raw set, {phys: line})
for i, r in enumerate(o):
    d = rec(r["f"]); m = {}
    for k, v in d["dests"].items():
        mm = re.match(r"PORTAADDR\[(\d+)\]", v[1] or "")
        if mm and d["paths"].get(k) and d["paths"][k][-1][0].startswith("LOCAL_INTERCONNECT"):
            pr = phys.get((r["layout"], int(mm[1])))
            if pr: m[pr] = int(d["paths"][k][-1][0].rsplit("_I", 1)[1])
    B.append(("A", r["site"], RM[i], m))
for b in H:
    m = {}
    for p, l in b["ports"].items():
        pr = phys.get((b["layout"], int(p)))
        if pr: m[pr] = l
    B.append(("B", b["site"], b["raw"], m))
print(len(B), "builds", flush=True)
rnd = random.Random(1061); res = {}; ctl = collections.Counter(); tab = collections.Counter()
for (pr, l), c in code.items():
    U = [i for i, b in enumerate(B) if b[3].get(pr) == l]
    ua = sum(B[i][0] == "A" for i in U); ub = len(U) - ua
    bys = collections.defaultdict(list)
    for i in U: bys[B[i][1]].append(i)
    hid = c[rnd.randrange(len(c))] if len(c) == 2 else None
    keep = set(c) - {hid}
    pooled = len(bys) >= 3 and all(len(U) - len(v) >= 10 for v in bys.values())
    e = {"code": [list(x) for x in c], "physical port": [pr[0], list(pr[1])], "line": l, "logical codes": logical[(pr, l)],
         "measurement uses": ua, "holdout uses": ub, "sites": len(bys),
         "witness (measurement)": o[next(i for i in U if B[i][0] == "A")]["f"] if ua else None,
         "witness (holdout)": B[next(i for i in U if B[i][0] == "B")] and H[next(i for i in U if B[i][0] == "B") - len(o)]["f"] if ub else None}
    s3 = [S3.get(k) for k in logical[(pr, l)]]
    e["step 3 passed (all logical codes)"] = all(v and v["sweep"] == "pass" and v["dual max k/K"] == 0 and v["read as this line there"] == 0 for v in s3)
    if pooled:
        S = set.intersection(*(set.intersection(*(B[i][2] for i in v)) for v in bys.values())) - keep
        und = [i for i, b in enumerate(B) if b[1] in bys and pr not in b[3]]
        surv = sorted(x for x in S if not any(x in B[i][2] for i in und))
        if hid: back = hid in surv; ctl["hidden cell back" if back else "hidden cell lost"] += 1
        surv = [list(x) for x in surv if x != hid]
        e.update({"pooled": True, "undriven builds at its sites": len(und), "surviving cells (relative)": surv})
    else: e["pooled"] = False
    r = None
    if not e["step 3 passed (all logical codes)"]: r = "a logical code did not pass step 3"
    elif not pooled: r = "too few sites or other-site uses to pool"
    elif e["surviving cells (relative)"]: r = "surviving cells (pooled over the sites)"
    elif ua < 10 or ub < 10: r = "thin"
    e["verdict"] = "in" if r is None else "thin" if r == "thin" else "out"
    if r and r != "thin": e["reason"] = r
    res[f"{pr[0]}{list(pr[1])},{l}"] = e; tab[(e["verdict"], e.get("reason", ""))] += 1
summary = {"physical-port codes": len(res), **{f"{a}: {b}" if b else a: n for (a, b), n in sorted(tab.items())}, "control": dict(ctl)}
print(json.dumps(summary, indent=1))
json.dump({"_what": __doc__, "summary": summary, "codes": res}, open(sys.argv[1], "w"), indent=0)
