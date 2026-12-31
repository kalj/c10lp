#!/usr/bin/env python3
"""c4y0-drivers review item 2 (31 Dec, Kepler #74 comment 8237927009): the two hops whose class code holds a cell a
certified PIP into another C4_X*_Y0 wire owns - C4_X5_Y0 I45 (cell (245,238,7), owner -> I23) and C4_X6_Y0 I42 (cell
(280,242,7), owner -> I22).  Over the whole corpus (161,911 builds; index.pkl: the C4_X*_Y0 wires each build drives):
builds with only one wire of the pair driven, both, neither; the shared cell's state in each case (every such build read,
up to CAP per case).  Then the same drive counts for every C4_X*_Y0 pair (I, I+20) and (I, I+22) in every column: a pair
where one wire is never driven without the other (with >= 20 builds driving it) is listed.   review2.py OUT.json"""
import pickle, json, os, sys, collections, random
import numpy as np
W = "/home/kalle/claude-c10lp-workdir"; CORPUS = W + "/c10lp/out/fuzz_corpus"; HDR, FB = 32, 255; CAP = 2000
B = pickle.load(open(W + "/c4drv/index.pkl", "rb"))
PAIRS = [(5, 23, 45, (245, 238, 7)), (6, 22, 42, (280, 242, 7))]
def bit(nm, c):
    with open(os.path.join(CORPUS, nm + ".rbf"), "rb") as f: f.seek(HDR + c[0] * FB + c[1]); return (f.read(1)[0] >> c[2]) & 1
out = {"_what": __doc__, "the two pairs": {}, "pairs along the row": {}}
rnd = random.Random(8237)
for x, a, b, cell in PAIRS:
    na, nb = f"C4_X{x}_Y0_N0_I{a}", f"C4_X{x}_Y0_N0_I{b}"
    case = collections.defaultdict(list)
    for nm, _h, _hops, dst in B:
        s = set(dst); case[(na in s, nb in s)].append(nm)
    r = {}
    for (ia, ib), L in sorted(case.items()):
        smp = L if len(L) <= CAP else rnd.sample(L, CAP)
        on = sum(bit(nm, cell) for nm in smp)
        r[f"I{a} {'driven' if ia else 'undriven'}, I{b} {'driven' if ib else 'undriven'}"] = {"builds": len(L), "read": len(smp), f"cell {list(cell)} set": on}
    out["the two pairs"][f"C4_X{x}_Y0 I{a} / I{b}"] = r
    print(x, a, b, json.dumps(r))
# all pairs along the row
drv = collections.Counter(); both = collections.Counter()
for nm, _h, _hops, dst in B:
    s = set(dst)
    for n in s: drv[n] += 1
    for n in s:
        x, i = n.split("_X")[1].split("_")[0], int(n.rsplit("_I", 1)[1])
        for k in (20, 22):
            m = f"C4_X{x}_Y0_N0_I{i + k}"
            if m in s: both[(n, m)] += 1
for n in list(drv):
    x, i = n.split("_X")[1].split("_")[0], int(n.rsplit("_I", 1)[1])
    for k in (20, 22):
        m = f"C4_X{x}_Y0_N0_I{i + k}"
        if m not in drv: continue
        ab = both[(n, m)]; ao, bo = drv[n] - ab, drv[m] - ab
        if (ao == 0 and drv[n] >= 20) or (bo == 0 and drv[m] >= 20):
            out["pairs along the row"][f"{n} / I{i + k}"] = {"both": ab, "first only": ao, "second only": bo}
print("pairs with a zero direction:", len(out["pairs along the row"]))
smry = collections.Counter()
for n in drv:
    x, i = n.split("_X")[1].split("_")[0], int(n.rsplit("_I", 1)[1])
    for k in (20, 22):
        m = f"C4_X{x}_Y0_N0_I{i + k}"
        if m in drv: smry[(k, "both driven in some build" if both[(n, m)] else "never both")] += 1
out["pair counts (offset, co-driven)"] = {f"+{k} {s}": v for (k, s), v in sorted(smry.items())}
print(out["pair counts (offset, co-driven)"])
json.dump(out, open(sys.argv[1], "w"), indent=1)
