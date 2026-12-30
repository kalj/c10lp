"""Fit the C4 Y0 home row per (x mod 4, q) on our die: for every C4 Y0 switch, predict with home rows 2..5 and judge."""
import json, sys, collections
sys.argv = ["borders.py", "."]
exec(open("borders.py").read().split('if __name__ == "__main__":')[0])
tab = json.load(open(W + "/c10lp-bl2/out/strict_switches_goald.json"))
learn = collections.defaultdict(collections.Counter)
for pip, bits in tab.items():
    u, v = pip.split("->"); rv = rename(v)
    if not bits or not rv or rv[0] is not None or rv[3] not in ANC or (rename(u) or (None,))[0] is not None: continue
    k = key(u, rv[1], rv[2], rv[3])
    if k: learn[k][rel(bits, rv[3])] += 1
rows = json.load(open("border_rows.json")); c = []
for r in rows:
    if not r["rule"].startswith("C4 Y0"): continue
    u, v = r["pip"].split("->"); t, x, y, i = P(v); kk, q = divmod(i, 4)
    if (rename(u) or (None,))[0] is not None: continue
    for h in (2, 3, 4, 5):
        if (x, h) not in ANC: continue
        cc = learn.get(key(u, "C4", 12 + kk, (x, h)))
        if cc:
            code = cc.most_common(1)[0][0]
            for b in ab(code, (x, h)): c.append([r["pip"] + f"#h{h}", b])
json.dump([[p.split("#")[0], b] for p, b in c], open("fit_cands_plain.json", "w"))
json.dump(c, open("fit_cands.json", "w")); print(len(c), "candidates")
