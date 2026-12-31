# per WE hop (LI line -> M4K_LEFT_CONTROL_INPUT I11), uses per half (A+gA+fA = measurement, B+gB+fB = test) per column
import json, glob, collections, re, sys
R = "/home/kalle/claude-c10lp-workdir/ram106-run"
c = collections.defaultdict(lambda: [0, 0])
for i, halves in enumerate((("A", "gA", "fA"), ("B", "gB", "fB"))):
    for hf in halves:
        for f in glob.glob(f"{R}/routes/{hf}/*.route.json"):
            for p in json.load(open(f))["paths"].values():
                n = [x[0] for x in p]
                for a, b in zip(n, n[1:]):
                    if b.startswith("M4K_LEFT_CONTROL_INPUT") and b.endswith("_I11"): c[a + "->" + b][i] += 1
json.dump({k: v for k, v in sorted(c.items())}, open(f"{R}/wecount.json", "w"), indent=0)
for col in ("X13", "X25"):
    ks = [k for k in c if "_" + col + "_" in k.split("->")[1]]
    print(col, len(ks), "WE hops;", sum(1 for k in ks if min(c[k]) >= 10), ">=10 in both halves")
