#!/usr/bin/env python3
"""m9kport step 3 (31 Dec): the address-port codes of step 2 (step2_raw.json; measured on the 17,248 measurement builds,
raw bits) on the 8,624 m9k-holdout builds (rawh.pkl) - which are thereby used up for the address ports as well.
Per (layout, logical port, line) code (cells in the physical port's two rows):
 sweep: every code cell set in every holdout use (>= 3 uses) -> pass, else flag;
 dual: per cell, k/K over holdout builds (ALL sites) in which the physical port is not driven (no logical port of the
       build's layout maps to it, from step 2's mapping); K is large here since whole layouts leave ports unused;
 decode: over holdout builds where the same physical port is driven from ANOTHER line, how often this code would be read
       - 2-cell codes: both cells set; 1-cell codes (a third line group with no enable cell): the cell set and every
       enable cell of the port's rows (the bank's enable frame, -5 or 261) clear. v2: physical port = (bank, row pair).  Must be 0; and in its own uses the 1-cell rule must hold
       (enables clear) - counted as "decode own".
Controls: 20 seeded codes with one cell moved one frame (seed 106) must be flagged by the sweep.   port3.py OUT.json"""
import json, pickle, sys, collections, random
S = json.load(open("step2_raw.json")); H = pickle.load(open("rawh.pkl", "rb"))
codes = {tuple(k.split(",")): v for k, v in S["codes"].items()}
phys = {(ly, p): (v["physical port"][0], tuple(v["physical port"][1])) for (ly, p, l), v in codes.items()}   # (bank, rows)
allp = set(phys.values())
EN = lambda pr: {(-5 if pr[0] == "A" else 261, r) for r in pr[1]}   # the bank's enable cells
def fires(code, pr, raw):
    if not all(c in raw for c in code): return False
    return True if len(code) >= 2 else not (EN(pr) & raw)
used = []
for b in H:
    m = {}
    for p, l in b["ports"].items():
        pr = phys.get((b["layout"], str(p)))
        if pr: m[pr] = l
    used.append(m)
res = {}; tab = collections.Counter()
for (ly, p, l), v in codes.items():
    pr = (v["physical port"][0], tuple(v["physical port"][1])); code = [tuple(c) for c in v["code"]]; l = int(l)
    if not code: continue
    U = [i for i, b in enumerate(H) if b["layout"] == ly and b["ports"].get(int(p)) == l]
    full = sum(all(c in H[i]["raw"] for c in code) for i in U)
    sw = "too few" if len(U) < 3 else "pass" if full == len(U) else "flag"
    own_dec = sum(fires(code, pr, H[i]["raw"]) for i in U)
    und = [i for i, m in enumerate(used) if pr not in m]
    per = {str(list(c)): sum(c in H[i]["raw"] for i in und) for c in code}
    mx = max(per.values()) / len(und) if und else None
    oth = [i for i, m in enumerate(used) if m.get(pr) not in (None, l)]
    wrong = sum(fires(code, pr, H[i]["raw"]) for i in oth)
    res[f"{ly},{p},{l}"] = {"code": v["code"], "physical port": [pr[0], list(pr[1])], "holdout uses": len(U), "uses with all cells set": full, "sweep": sw,
                            "decode own (rule holds in its uses)": own_dec, "dual K": len(und), "dual k per cell": per, "dual max k/K": mx,
                            "other-line builds on the port": len(oth), "read as this line there": wrong}
    tab[("sweep", sw)] += 1; tab[("dual", "0" if mx == 0 else "> 0" if mx else "no K")] += 1
    tab[("decode wrong", "0" if wrong == 0 else "> 0")] += 1
    if len(U) >= 3: tab[("decode own", "all" if own_dec == len(U) else "not all")] += 1
rnd = random.Random(106); pas = sorted(k for k, v in res.items() if v["sweep"] == "pass"); ca = 0; cn = 0
for k in rnd.sample(pas, min(20, len(pas))):
    ly, p, l = k.split(","); v = res[k]; code = [tuple(c) for c in v["code"]]; j = rnd.randrange(len(code))
    m = (code[j][0] + 1, code[j][1]);
    if m in code: m = (code[j][0] - 1, code[j][1])
    code[j] = m
    U = [i for i, b in enumerate(H) if b["layout"] == ly and b["ports"].get(int(p)) == int(l)]
    cn += 1; ca += not all(all(c in H[i]["raw"] for c in code) for i in U)
summary = {"holdout builds": len(H), "codes tested": len(res), **{f"{a}: {b}": n for (a, b), n in sorted(tab.items())},
           "min dual K": min((v["dual K"] for v in res.values()), default=None), "control (moved cell flagged)": f"{ca}/{cn}"}
print(json.dumps(summary, indent=1))
json.dump({"_what": __doc__, "summary": summary, "codes": res}, open(sys.argv[1], "w"), indent=0)
