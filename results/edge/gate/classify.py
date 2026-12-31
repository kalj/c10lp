#!/usr/bin/env python3
"""#74 gate: classes from gate.py's raw.json (Tycho 31 Dec).
(e) fails: a code bit clear in some corpus use (sweep), or max k/K > 1% over builds where the destination is undriven
    (dual, as the rule states it: no routed hop ends there). Checked first: a failing switch is (e) even if ev1-ev4 used it.
(a) used in a certified identical design of ev1-ev4.
(b) not (a); passes sweep and dual, >= 10 corpus uses.   (c) passes, 3-9 uses.
(d) fewer than 3 uses, or the dual has no undriven case (no non-baseline code bit with K > 0).
The strict dual (no routed hop ends at OR starts from the destination; route records omit some pad hops) is reported
next to it, not used for the class.
  classify.py RAWDIR OUTDIR"""
import json, sys, os, re, glob, collections
W = "/home/kalle/claude-c10lp-workdir"
raw = json.load(open(os.path.join(sys.argv[1], "raw.json"))); out = sys.argv[2]; os.makedirs(out, exist_ok=True)
R = raw["res"]
used = set()
srcs = glob.glob(W + "/ev1-run/res_*.json") + glob.glob(W + "/ev2-run/res_*.json") + glob.glob(W + "/ev3-run/res_*.json") \
    + glob.glob(W + "/ev4-run/res_*.json")
for f in srcs:
    for e in json.load(open(f)).values():
        if e.get("certified") and e.get("identical") is True:
            used |= set(e.get("routed switches") or [])
def grp(h):
    t = re.sub(r"_X\d+_Y\d+_N\d+_I\d+", "", h).replace("LOCAL_INTERCONNECT", "LI")
    m = re.search(r"C4_X\d+_Y(\d+)", h); return t, int(m.group(1)) if m else -1
cls, why = {}, {}
for p, e in R.items():
    if "#" in p:
        continue
    sweep_bad = e["some clear"] + e["all clear"]
    dual = e["max k/K"]
    if sweep_bad or (dual is not None and dual > 0.01):
        cls[p] = "e"; why[p] = {"uses": e["uses"], "uses with a code bit clear": sweep_bad, "max k/K": dual,
                                "max k/K strict": e["max k/K strict"], "in ev1-ev4": p in used,
                                "bits": [{x: b[x] for x in ("bit", "baseline", "k", "K", "k strict", "K strict", "clear in uses")} for b in e["bits"]]}
    elif p in used:
        cls[p] = "a"
    elif dual is None or e["uses"] < 3:
        cls[p] = "d"
    elif e["uses"] < 10:
        cls[p] = "c"
    else:
        cls[p] = "b"
ctl = {"sweep": [], "dual": []}
for p, e in R.items():
    if p.endswith("#sweep"):
        ctl["sweep"].append({"seed": p, "uses": e["uses"], "uses with a code bit clear": e["some clear"] + e["all clear"], "failed": e["some clear"] + e["all clear"] > 0})
    elif p.endswith("#dual"):
        ctl["dual"].append({"seed": p, "uses": e["uses"], "max k/K": e["max k/K"], "max k/K strict": e["max k/K strict"],
                            "failed": e["max k/K"] is not None and e["max k/K"] > 0.01})
tab = collections.defaultdict(collections.Counter)
for p, c in cls.items():
    k, r = grp(p); tab[f"{k} row {r}"][c] += 1
tot = collections.Counter(cls.values())
strict_e = sum(1 for p in why if not why[p]["uses with a code bit clear"] and (why[p]["max k/K strict"] or 0) <= 0.01)
summ = {"builds": raw["builds"], "switches": len(cls), "classes": dict(sorted(tot.items())),
        "ev1-ev4 designs' sources": len(srcs), "switches used in ev1-ev4 (of the list)": sum(1 for p in cls if p in used),
        "controls": {k: f"{sum(x['failed'] for x in v)} of {len(v)} failed" for k, v in ctl.items()},
        "(e) that pass the strict dual and the sweep": strict_e,
        "dual > 0 (rule) below 1%": sum(1 for p, e in R.items() if "#" not in p and e["max k/K"] and e["max k/K"] <= 0.01)}
json.dump({"summary": summ, "per group": {g: dict(sorted(c.items())) for g, c in sorted(tab.items())}, "controls": ctl, "fails": why},
          open(os.path.join(out, "gate74.json"), "w"), indent=1)
for c in "abcde":
    json.dump(sorted(p for p in cls if cls[p] == c), open(os.path.join(out, f"class_{c}.json"), "w"), indent=0)
print(json.dumps(summ, indent=1))
for p, x in why.items():
    print("E", p, {k: v for k, v in x.items() if k != "bits"})
