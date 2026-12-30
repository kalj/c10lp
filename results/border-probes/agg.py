#!/usr/bin/env python3
"""Per-PIP verdicts of the border probes for one rule (r4x0 / c4y1 / c4y0): all batches b_<rule>_*.json, outputs
c10lp-bprobe/out/bprobe_<batch>.json. Counts with >= 6 honoured builds as a verdict (else "too few honoured").
No bits: verdict, honoured builds, controls, far verdict per PIP.   agg.py RULE OUTDIR"""
import json, glob, os, sys, collections
D = "/home/kalle/claude-c10lp-workdir/bprobe-run"; C = "/home/kalle/claude-c10lp-workdir/c10lp-bprobe/out"
# c4y0_45..49 ran again in full at master 6cb108a (planner fix 987ab0e: probe nets only between real LABs; the main
# run's builds of these batches lost probes at LCCOMB_X6_Y0); their outputs replace the main run's
C2, REDONE = "/home/kalle/claude-c10lp-workdir/c10lp-bprobe2/out", {f"c4y0_{i}" for i in range(45, 50)}
rule, outd = sys.argv[1], sys.argv[2]
want = json.load(open(D + "/lists.json"))[rule]
per, seeded, missing_batches = {}, {}, []
for b in sorted(glob.glob(f"{D}/b_{rule}_*.json")):
    n = os.path.basename(b)[2:-5]; f = f"{C2 if n in REDONE else C}/bprobe_{n}.json"
    if not os.path.exists(f): missing_batches.append(n); continue
    d = json.load(open(f))
    for k, e in d.items():
        if k.startswith("_"): continue
        r = {"batch": n, "verdict": e["verdict"], "honoured": e.get("honoured"), "no path": e.get("no path"),
             "controls": len(e.get("controls", [])), "far verdict": e.get("far verdict")}
        if e["verdict"] in ("confirmed", "possible extra cell", "far flag (to replicate)", "far side undecided") and (e.get("honoured") or 0) < 6:
            r["verdict"] = "too few honoured (< 6)"
        (seeded if "#seeded" in k else per)[k] = r
for p in want:
    per.setdefault(p, {"verdict": "not probed (batch missing)"})
c = collections.Counter(r["verdict"] for r in per.values())
sc = collections.Counter(r["verdict"] for r in seeded.values())
out = {"_what": f"Border probes, rule {rule}: tiersample --farspan 4 --hops with the predicted codes (--pcodes, "
                "research/74 borders), --far-seeded, --builds 8 --controls 3 --pack 5, c10lp-bprobe at 4d7b2f2 (= master "
                "4368393's tiersample / rcffuzz), planner edges from C10LP_FUZZ_ROUTED_FILE (corpus-routed hops). A "
                "verdict counts with >= 6 honoured builds. No bits." + (" Batches c4y0_45..49 from a full rerun at master 6cb108a (planner fix 987ab0e), same arguments and seeds." if rule == "c4y0" else ""), "counts": dict(c.most_common()),
       "seeded controls": dict(sc.most_common()), "missing batches": missing_batches, "per PIP": dict(sorted(per.items())),
       "seeded": seeded}
os.makedirs(outd, exist_ok=True)
json.dump(out, open(f"{outd}/{rule}_verdicts.json", "w"), indent=0)
print(rule, len(want), "switches;", dict(c.most_common()), "| seeded", dict(sc), "| missing", missing_batches)
