"""m9k-read step 2: the unnamed bits left after the routed hops' cells, grouped by offset (frame - F[X], unrolled - ROW[Y]).
Per offset: builds, sites, region, decided by the layout alone (within every layout set in >= 99% or <= 1% of its builds,
and in both states across layouts or set in all), by one routed hop (a hop, coordinates relative to the site, with
Jaccard >= 0.99 between "hop present" and "bit set" over all builds), or neither; plus the best hop and its table status."""
import pickle, collections, json, re, gzip
import numpy as np
o = pickle.load(open("all2.pkl", "rb")); n = len(o)
def rel(h, s):
    x, y = map(int, s[1:].split("_Y"))
    return re.sub(r"_X(\d+)_Y(\d+)_", lambda m: f"_dx{int(m[1]) - x}_dy{int(m[2]) - y}_", h)
H = collections.defaultdict(list)
for i, r in enumerate(o):
    for h in {rel(h, r["site"]) for h in r["hops"]}: H[h].append(i)
HB = {h: np.isin(np.arange(n), v) for h, v in H.items() if len(v) >= 3}
lay = np.array([r["layout"] for r in o]); L = sorted(set(lay))
off = collections.defaultdict(list)
for i, r in enumerate(o):
    for c in set(r["left"]): off[c].append(i)
st = {}
for line in gzip.open("/home/kalle/claude-c10lp-workdir/m9k-run/codes/table_20dfaa0.jsonl.gz", "rt"):
    r = json.loads(line); st[r["pip"]] = r["status"][:40]
def region(c): return "shared with LAB X-1" if c[0] < 0 else "array frames" if c[0] < 256 else "block routing frames"
res = {}
for c, idx in off.items():
    S = np.zeros(n, bool); S[idx] = True
    rates = {l: S[lay == l].mean() for l in L}
    lay_only = all(v >= 0.99 or v <= 0.01 for v in rates.values())
    cnt = collections.Counter(h for i in idx[:400] for h in {rel(x, o[i]["site"]) for x in o[i]["hops"]})
    best = (0, None)
    for h, k in cnt.most_common(60):
        if h not in HB: continue
        j = (S & HB[h]).sum() / (S | HB[h]).sum()
        if j > best[0]: best = (j, h)
    example = None
    if best[1]:
        i = next(i for i in idx if any(rel(x, o[i]["site"]) == best[1] for x in o[i]["hops"]))
        example = next(x for x in o[i]["hops"] if rel(x, o[i]["site"]) == best[1])
    d = "layout alone" if lay_only else "one routed hop" if best[0] >= 0.99 else "neither"
    res[str(c)] = {"builds": len(idx), "region": region(c), "decided by": d, "rate by layout": {l: round(float(v), 3) for l, v in rates.items()},
                   "best hop (relative)": best[1], "jaccard": round(float(best[0]), 3), "best hop table status": st.get(example, "not in the table") if example else None}
t = collections.Counter((v["region"], v["decided by"]) for v in res.values())
print("offsets:", len(res)); [print(" ", k, v) for k, v in sorted(t.items())]
tb = collections.Counter((v["region"], v["decided by"]) for v in res.values() for _ in range(v["builds"]))
print("bit-instances:", sorted(tb.items()))
print("one routed hop, table status of the hop:", collections.Counter(v["best hop table status"] for v in res.values() if v["decided by"] == "one routed hop").most_common(6))
for c in ["(264, 3)", "(265, -65)", "(264, -58)", "(264, -62)", "(265, -45)", "(264, -52)", "(264, -17)", "(265, -61)"]:
    print(c, {k: res[c][k] for k in ("builds", "decided by", "rate by layout", "best hop (relative)", "jaccard")} if c in res else "not left (named by a routed hop's code)")
json.dump(res, open("left2.json", "w"), indent=0)
