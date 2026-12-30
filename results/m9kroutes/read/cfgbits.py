import pickle, collections, sys
o = pickle.load(open("all.pkl", "rb"))
B = {"(-10, -32)": "set", "(-5, -17)": "set", "(-11, -32)": "clear"}      # expected for a used block
def val(r, b):                       # 1 = as Tycho's table expects
    return 0 if any(p.startswith(f"config bit {b} is") for p in r["config problems"]) else 1
for b in B:
    v = [val(r, b) for r in o]; print(b, "as expected in", sum(v), "of", len(v))
    for name, key in (("site", lambda r: r["site"]), ("layout", lambda r: r["layout"]), ("column", lambda r: r["site"][:3])):
        g = collections.defaultdict(list)
        for r, x in zip(o, v): g[key(r)].append(x)
        pure = sum(1 for l in g.values() if len(set(l)) == 1)
        print(f"  by {name}: {pure} of {len(g)} groups pure")
    # best single hop predictor (both directions), per hop kind name stripped of coordinates
    import re
    H = collections.Counter(); HS = collections.Counter(); n1 = sum(v)
    for r, x in zip(o, v):
        for h in set(re.sub(r"_X\d+_Y\d+_N\d+", "", hh) for hh in r["hops"]): H[h] += 1; HS[h] += x
    best = sorted(H, key=lambda h: -abs(HS[h] / H[h] - (n1 - HS[h]) / max(1, len(o) - H[h])) if H[h] > 200 else 0)[:6]
    for h in best: print("   ", h, "present", H[h], "expected-value rate", round(HS[h] / H[h], 3), "| absent rate", round((n1 - HS[h]) / max(1, len(o) - H[h]), 3))
