# r4left2.py: as r4left.py, over a family of anchor columns for left-going R4->R4 (v.x < u.x): c = v.x + k (k = 0..5, plain columns) and
# c = the k-th LAB column after v.x (k = 1..5, block columns skipped). Per rule: classes whose positions all agree. HYPOTHESES only.
exec(open("/home/kalle/claude-c10lp-workdir/r4left-run/r4left.py").read().split("RULES = {")[0])
RULES = {}
for k in range(0, 6): RULES["v.x + %d" % k] = (lambda k: lambda ux, vx: vx + k)(k)
for k in range(1, 6): RULES["LAB column %d after v (block skipped)" % k] = (lambda k: lambda ux, vx: (sorted(x for x in labx if x > vx) + [None] * 9)[k - 1])(k)
RULES["drive_lab, but v.x + 4 if a block column lies in (v.x, v.x + 3]"] = lambda ux, vx: vx + 4 if any(vx < b <= vx + 3 for b in block) else vx + 3
T = collections.Counter()
for kk, e in sorted(SEL.items()):
    ex = e["learn"][0]; (ux, _), (vx, _) = xy(ex.split("->")[0]), xy(ex.split("->")[1])
    if not vx < ux: continue
    st = "disagree" if kk in dis else "agree"; pos = e["learn"] + e["test"]
    for nm, f in RULES.items():
        got = [r for r in (rel(p, f(xy(p.split("->")[0])[0], xy(p.split("->")[1])[0])) for p in pos) if r is not None]
        T[(nm, st, "agree" if len(got) >= 2 and len(set(got)) == 1 else "no")] += 1
for nm in RULES: print("%-70s" % nm, "| the 16:", T[(nm, "disagree", "agree")], "| the 15 agreeing left-going:", T[(nm, "agree", "agree")])
