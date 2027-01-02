# draw.py (Tycho 2 Jan ~17:20): the trial designs' draw, before any design is made. All 293 PIPs of the trial table (research/84-trial293
# at 4ad33cee, out/entry84t_codes.json sha256 checked below), in a random order (seed 20270102); groups of 4 in that order (the last
# group 1), one design per group; a PIP not used by its group's design gets up to 2 more attempts (new placement seed) in later designs.
import json, random, hashlib, collections
F = "/home/kalle/claude-c10lp-workdir/c10lp-t293/out/entry84t_codes.json"
T = json.load(open(F)); pips = sorted(k for k in T if not k.startswith("_")); assert len(pips) == 293
order = pips[:]; random.Random(20270102).shuffle(order)
kind = lambda p: "->".join(w.split("_X")[0] for w in p.split("->"))
groups = [order[i:i + 4] for i in range(0, len(order), 4)]
json.dump(dict(table_sha256=hashlib.sha256(open(F, "rb").read()).hexdigest(), seed=20270102, order=order, groups=groups), open("draw.json", "w"), indent=0)
print("PIPs", len(order), "| groups", len(groups), "| kinds", dict(collections.Counter(kind(p) for p in order)))
print("draw.json", hashlib.sha256(open("draw.json", "rb").read()).hexdigest()[:16], "| table", hashlib.sha256(open(F, "rb").read()).hexdigest()[:16])
