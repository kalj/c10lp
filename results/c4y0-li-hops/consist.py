#!/usr/bin/env python3
"""Per-site consistency of the C4 Y0 -> LI Y1 codes (lihop.py output, after m9kown.py), as mapping/m9kconsist.py: relative code =
cells as (frame - first frame of the destination LAB column, plane-unrolled byte); kind = (source I, destination I, dx) and the
destination column mod MOD (1, 2, 4, 8); per site: equal to the kind's majority code, superset, subset or other.
Also: the next-hop test's flagged cells (nexthop/selection.json) against the code of each switch's usual next hop.
  python3 consist.py CODES.json OUT.json"""
import json, re, sys, os, collections
W = "/home/kalle/claude-c10lp-workdir"; os.chdir(W + "/c10lp-brepl"); sys.path[:0] = ["lib", "flow", "mapping"]; os.environ["C10LP_GOALD"] = "1"
import routemap as R
PL = {7: 0, 6: 251, 5: 502, 4: 753, 3: 1005, 2: 1257, 1: 1509, 0: 1761}
P = re.compile(r"C4_X(\d+)_Y0_N0_I(\d+)->LOCAL_INTERCONNECT_X(\d+)_Y1_N0_I(\d+)")
r = json.load(open(sys.argv[1]))["hops"]; out = {}
for MOD in (1, 2, 4, 8):
    res = {}
    for MIN in (3, 10):
        kinds = collections.defaultdict(dict)
        for h, v in r.items():
            if v["uses"] < MIN or not v["cells"]: continue
            xs, i, xd, j = map(int, P.match(h).groups()); f0 = R._col_frame(xd)
            kinds[(i, j, xd - xs, xd % MOD)][xd] = frozenset((f - f0, b + PL[p]) for f, b, p in v["cells"])
        kc = collections.Counter(); sc = collections.Counter(); sz = collections.Counter(); odd = []
        for k, s in kinds.items():
            if len(s) < 2: kc["single site"] += 1; continue
            cnt = collections.Counter(s.values()); maj = cnt.most_common(1)[0][0]
            kc["same at every site" if len(cnt) == 1 else "differs at some site"] += 1
            for x, rel in s.items():
                t = "equal" if rel == maj else "superset" if rel > maj else "subset" if rel < maj else "other"
                sc[t] += 1; sz[("1-cell" if len(rel) == 1 else "2-cell" if len(rel) == 2 else "3+") + ":" + t] += 1
                if t != "equal": odd.append({"kind (src I, dst I, dx, x mod)": list(k), "column": x, "result": t})
        res[f"uses>={MIN}"] = {"kinds": dict(kc), "sites": dict(sc), "sites by code size": dict(sorted(sz.items())), "non-equal sites": odd}
    out[f"keyed by (src I, dst I, dx, x mod {MOD})"] = res
    print("mod", MOD, {k: (v["kinds"], v["sites"]) for k, v in res.items()})
sel = json.load(open(W + "/nexthop/selection.json")); c = collections.Counter()
for k, v in sel.items():
    h = k.split("->")[1] + "->" + v["old next"]
    if h not in r: c["hop not measured"] += 1; continue
    code = {(f, b + PL[p]) for f, b, p in r[h]["cells"]}; fl = {tuple(x) for x in v["cells"]}
    c["flagged cells == code" if fl == code else "flagged cells a subset of code" if fl < code else "code a subset of flagged" if code < fl else "other"] += 1
out["next-hop test flagged cells vs code"] = dict(c); print("next-hop test:", dict(c))
json.dump(out, open(sys.argv[2], "w"), indent=1)
