#!/usr/bin/env python3
"""rk106-run/anal4.py: for every tied-0 cell of anal2.py (seed-independent difference from the partner): over all 156 builds at that site,
the routed hop (any net, any hop u->v of the RCF paths, plus 'dest pin' hops last-node->PORT[bit]) whose use coincides best with the
cell being set (exact = set in every build that uses it and in no other)."""
import sys, json, glob, re, collections
sys.argv = ["x", "/dev/null"]
exec(open("/home/kalle/claude-c10lp-workdir/rk106-run/anal.py").read().split("res = collections")[0])
loc = json.load(open("/home/kalle/claude-c10lp-workdir/rk106-run/anal2_local_cells.json"))
def hops(p):
    hs = set()
    for sig, bl in json.load(open(p + ".rcfroutes.json"))["nets"].items():
        for x in bl:
            pa = x["path"]
            hs.update(zip(pa, pa[1:]))
            if pa:
                md = re.search(r"\|(?:q_[ab]|ram_block\w*?)\[?(\d+)", x["dest"][0] or "")
                hs.add((pa[-1], f"{x['dest'][1]}" + (f"/bit{md[1]}" if md else "")))
    return hs
for site in ("X13_Y9", "X25_Y10"):
    builds = []
    for p in sorted(glob.glob(BD + f"c10_016__ramp-*-{site}-s*__vidor.rcfroutes.json")):
        p = p[:-len(".rcfroutes.json")]
        builds.append((hops(p), band(open(p + ".rbf", "rb").read(), site)))
    for key, cells in loc.items():
        if not cells or site not in key or not key.endswith("tied 0"):
            continue
        for c in cells:
            off = tuple(c[:2]); S = {i for i, (h, b) in enumerate(builds) if off in b}
            use = collections.defaultdict(set)
            for i, (h, b) in enumerate(builds):
                for x in h: use[x].add(i)
            best = max(use, key=lambda x: len(use[x] & S) / len(use[x] | S))
            j = len(use[best] & S) / len(use[best] | S)
            print(key, "cell set in", len(S), "of", len(builds), "| best hop", best, "used in", len(use[best]), "jaccard", round(j, 3), flush=True)
