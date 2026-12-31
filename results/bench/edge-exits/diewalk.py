# nextpnr's LAB pips (the strict walk, as coverage.py): is each switch a pip, and how many die switches has its class key
import collections, json, os, sys
os.environ["C10LP_GOALD"] = "1"
C = "/home/kalle/claude-c10lp-workdir/c10lp-115"; os.chdir(C)
sys.path[:0] = [os.path.join(C, d) for d in ("mapping", "lib", "flow", "nextpnr")]
import classsolve as CS, muxanalyse as MA, strictgap as SG, stwalk
rows = json.load(open("/home/kalle/claude-c10lp-workdir/edge-run/reasons.json"))
want = {r["key"] for r in rows.values() if r["key"]}
pips, cnt, posv = set(), collections.Counter(), collections.defaultdict(set)
for (x, y) in sorted(SG.labs):
    for s_, d_ in stwalk.tile(x, y):
        u, v = SG.absn(s_, x, y), SG.absn(d_, x, y)
        if not (u and v) or (u, v) in pips: continue
        pips.add((u, v))
        if u.startswith("LE_BUFFER") and v.startswith(("R4_", "C4_")):
            k = CS.key_of(u, v, SG.st.anc, MA)
            ks = "|".join(map(str, k)) if k else None
            if ks in want: cnt[ks] += 1; posv[ks].add(v)
    SG.m.clear_cache()
out = {h: {"pip": tuple(h.split("->")) in pips, "die switches of its key": cnt.get(r["key"], 0) if r["key"] else None} for h, r in rows.items()}
json.dump(out, open("/home/kalle/claude-c10lp-workdir/edge-run/diewalk.json", "w"), indent=0)
for a in ("corner", "row Y20", "interior (control)"):
    hs = [h for h in rows if rows[h]["area"] == a]
    print(a, "pips", sum(out[h]["pip"] for h in hs), "of", len(hs))
    for rs in ("fewer than 3 positions (class rule)",):
        g = [h for h in hs if rows[h]["solver"] == rs]
        print("   ", rs, len(g), "die switches per key:", dict(sorted(collections.Counter(out[h]["die switches of its key"] for h in g).items())[:12]))
