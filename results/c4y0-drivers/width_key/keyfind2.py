import sys, collections, json
src = open("c4chk.py").read(); pre = src.split("# seeded codes")[0]
sys.argv = ["x", "/tmp/none"]; g = {"__name__": "x"}; exec(pre, g)
big, rel, GROUP, HOP, cls, R = g["big"], g["rel"], g["GROUP"], g["HOP"], g["cls"], g["R"]
diff = [h for h, x in GROUP.items() if x == "own code differs: class code"]
t = collections.Counter(); col = collections.Counter(); colall = collections.Counter()
for h, v in big.items():
    if v["cells"]: colall[int(HOP.match(h).group(5))] += 1
for h in diff:
    k, r = rel(h, big[h]["cells"]); m = cls[k].most_common(1)[0][0]
    a, b = sorted(r), sorted(m)
    if len(a) == len(b):
        sh = {(x[0] - y[0], x[1] - y[1]) for x, y in zip(a, b)}
        t["same size, shift " + (str(sh.pop()) if len(sh) == 1 else "mixed")] += 1
    else: t[f"sizes {len(a)} vs class {len(b)}" + (" subset" if set(a) < set(b) else " superset" if set(a) > set(b) else "")] += 1
    col[int(HOP.match(h).group(5))] += 1
for k, n in t.most_common(12): print(n, k)
print("by destination column (differing / all):", [(x, col[x], colall[x]) for x in sorted(col) if col[x] >= 5])
