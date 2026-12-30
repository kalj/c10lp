#!/usr/bin/env python3
"""#77 (Kepler 8215578396): for each exact hop "u->v" of a list, over every build record on benny (the corpus
c10lp/out/fuzz_corpus and every worktree's out/*builds* / out/fuzz* directory): routed in N builds (consecutive path
nodes), forced and honoured (route.json "forced": {hop: true}) in N, forced and not honoured in N.
   check.py HOPS.json OUT.json [workers]"""
import json, os, sys, glob, collections
from multiprocessing import Pool
W = "/home/kalle/claude-c10lp-workdir"
H = set(json.load(open(sys.argv[1])))
H = set(H) if isinstance(H, (set, list)) else set(H)
def files():
    dirs = [W + "/c10lp/out/fuzz_corpus"] + sorted(d for d in glob.glob(W + "/*/out/*builds*") + glob.glob(W + "/*/out/fuzz*") if os.path.isdir(d) and not d.endswith("fuzz_corpus"))
    out = []
    for d in dirs:
        for r, _ds, fs in os.walk(d):
            out += [os.path.join(r, f) for f in fs if f.endswith(".route.json")]
    return dirs, out
def work(fs):
    c = collections.defaultdict(lambda: [0, 0, 0, []])
    for f in fs:
        try: rj = json.load(open(f))
        except (OSError, ValueError): continue
        hops = set()
        for p in (rj.get("paths") or {}).values():
            n = [x[0] for x in p if isinstance(x, list) and x and isinstance(x[0], str)]
            hops |= {f"{a}->{b}" for a, b in zip(n, n[1:])}
        for h in hops & H:
            c[h][0] += 1
            if len(c[h][3]) < 3: c[h][3].append(f)
        fo = rj.get("forced") or {}
        if isinstance(fo, dict):
            for h in H.intersection(fo):
                c[h][1 if fo[h] else 2] += 1
    return dict(c)
if __name__ == "__main__":
    dirs, fs = files()
    print(len(dirs), "dirs,", len(fs), "build records", flush=True)
    tot = collections.defaultdict(lambda: [0, 0, 0, []])
    with Pool(int(sys.argv[3]) if len(sys.argv) > 3 else 8) as p:
        for c in p.imap_unordered(work, [fs[i::256] for i in range(256)]):
            for h, v in c.items():
                t = tot[h]; t[0] += v[0]; t[1] += v[1]; t[2] += v[2]; t[3] = (t[3] + v[3])[:3]
    res = {h: {"routed in builds": tot[h][0], "forced, honoured": tot[h][1], "forced, not honoured": tot[h][2],
               "example records": [os.path.relpath(x, W) for x in tot[h][3]]} for h in sorted(H)}
    json.dump(res, open(sys.argv[2], "w"), indent=1)
    cnt = collections.Counter("routed" if r["routed in builds"] else "honoured when forced (not routed)" if r["forced, honoured"] else "neither" for r in res.values())
    print(dict(cnt))
