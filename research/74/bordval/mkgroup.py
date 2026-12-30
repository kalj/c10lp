"""Border validation inputs (coordinator 2026-12-30 ~09:30). Group: border switches whose predicted code (research/74
e792484, our C4 Y0 home-row table) held in the judgefast screen (every predicted bit set in every use, k = 0), not
certified, destination column not X12 / X29. Controls: identical-design proven PIPs (proven_before303; master codes),
seeded wrong codes: (a) C4 Y0 group PIPs at x mod 4 != 0 with his table's home row (a different, wrong prediction),
(b) group PIPs with the first code bit moved one frame (sweep2's seeding)."""
import json, collections, random, re, gzip, os, sys
W = "/home/kalle/claude-c10lp-workdir"; L = W + "/own77/borders_local"
rows = {r["pip"]: r for r in json.load(open(L + "/ours/border_rows.json"))}
J = collections.defaultdict(list)
for e in json.load(open(L + "/ours/judged.json"))["judged"]: J[e["pip"]].append(e)
X = lambda p: int(re.search(r"_X(\d+)_", p.split("->")[1])[1])
grp = {}
for p, es in J.items():
    r = rows[p]
    if r["certified"] or not r.get("pred") or X(p) in (12, 29): continue
    if all(e["with the PIP"][1] > 0 and e["with the PIP"][0] == e["with the PIP"][1] and e["destination undriven"][0] == 0 for e in es):
        grp[p] = r["pred"]
print("group", len(grp), collections.Counter(rows[p]["rule"] for p in grp))
his = {r["pip"]: r for r in json.load(open(L + "/his/border_rows.json"))}
rnd = random.Random(74)
seedA = {}
for p in grp:
    if rows[p]["rule"] == "C4 Y0" and X(p) % 4 and his.get(p, {}).get("pred") and sorted(map(tuple, his[p]["pred"])) != sorted(map(tuple, grp[p])):
        seedA[p + "#seeded-hishome"] = his[p]["pred"]
seedA = dict(rnd.sample(sorted(seedA.items()), min(300, len(seedA))))
seedB = {}
for p in rnd.sample(sorted(grp), 300):
    c = grp[p]; seedB[p + "#seeded-frame"] = [[c[0][0] + 1, c[0][1], c[0][2]]] + c[1:]
print("seeded his-home", len(seedA), "frame-shift", len(seedB))
json.dump(grp, open("group_codes.json", "w")); json.dump({**seedA, **seedB}, open("seeded.json", "w"))
