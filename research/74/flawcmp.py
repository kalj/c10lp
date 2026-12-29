import json, re, ast
C = "/home/kalle/claude-c10lp-workdir/c10lp-own77/out/"
runs = [json.load(open(C + f)) for f in ("flaws21.json", "flaws21b_1302077.json", "flaws21b_1303077.json")]
old = {}; cur = None
for l in open("/home/kalle/claude-c10lp-workdir/research74/farsets.txt"):
    if l.startswith("== "): cur = l[3:].strip(); continue
    m = re.match(r"\s+(\S+)\s+honoured (\d+) ctl (\d+)\s+all-builds-not-ctl (\[.*?\])", l)
    if m and cur and cur not in old:
        old[cur] = (m[1], int(m[2]), int(m[3]), [tuple(x) for x in ast.literal_eval(m[4])])
fl = json.load(open("flaws21.json"))
print("flaw | old record: honoured / controls, cells set in all builds & no control | new (3 runs pooled): builds with ALL those cells / honoured builds, controls with any of them / controls")
for h in fl:
    b, c = [], []
    for r in runs:
        e = r.get(h) or {}
        b += [set(map(tuple, s)) for s in e.get("far set (builds)", [])]
        c += [set(map(tuple, s)) for s in e.get("far set (controls)", [])]
    o = old.get(h)
    if not o or not o[3]:
        print(f"{h} | no old far-set record | new honoured {len(b)}, controls {len(c)}"); continue
    cells = set(o[3])
    nb = sum(cells <= s for s in b); nany = sum(bool(cells & s) for s in b); nc = sum(bool(cells & s) for s in c)
    print(f"{h} | {o[0].split('/')[0]}: {o[1]}/{o[2]}, cells {sorted(cells)} | all cells {nb}/{len(b)} (any {nany}), controls {nc}/{len(c)}")
