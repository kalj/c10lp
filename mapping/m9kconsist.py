"""mapping/m9kconsist.py: F2 (#106): per-site consistency of M9K block-route codes (mapping/m9kcodes.py output side,
mapping/m9kcodes_in.py input side): do hops of the same kind at sites of the same class give the same relative code?

Relative code: each cell as (frame, plane-unrolled byte = byte + lutpos.PLANE_START[bit]) minus an origin: the
destination LAB's (basegen.labs()) if the destination is in a LAB; otherwise (R4 / C4 / M9K-column destinations) the
LAB left of the M9K site in the destination's row (X12 / X24).  Kind: (side, source kind + I, dest kind + I, dest offset
from the source, M9K column).  Class: the M9K column (X13 / X25).  Per site the code is equal to the kind's majority
code, a superset of it (extra cells), a subset, or other.  Hops without cells are left out.
--ymod4 (Kepler on #106: R4-destination codes vary with the row residue): the kind also carries the destination row
mod 4, so sites are compared only within the same (column, y mod 4).  Per site the result is also split by the site's
code size (2 cells vs other).
  python3 mapping/m9kconsist.py [--ymod4] OUT.json CODES.json [CODES.json ...]"""
import json, sys, os, re, collections
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); os.chdir(HERE)
sys.path[:0] = ["lib", "flow", "mapping"]; os.environ["C10LP_GOALD"] = "1"
import basegen, lutpos
O = {xy: (f, b) for xy, f, b in basegen.labs()}
P = re.compile(r"(.*)_X(\d+)_Y(\d+)_N\d+_I(\d+)")
YMOD = "--ymod4" in sys.argv
args = [x for x in sys.argv[1:] if x != "--ymod4"]
r = {}
for f in args[1:]:
    d = json.load(open(f)); r.update(d.get("hops", d))
out = {}
for MIN in (3, 10):
    kinds = collections.defaultdict(dict)
    for h, v in r.items():
        if v["uses"] < MIN or not v["cells"]: continue
        u, w = h.split("->"); a, b = P.match(u), P.match(w)
        sx, sy, dx, dy = int(a.group(2)), int(a.group(3)), int(b.group(2)), int(b.group(3))
        side = "out" if u.startswith("M4K_BUFFER") else "in"
        mx = sx if side == "out" else dx
        org = O.get((dx, dy)) or O.get((mx - 1, dy))
        if not org: continue
        f0, b0 = org
        rel = frozenset((c[0] - f0, c[1] + lutpos.PLANE_START[c[2]] - b0) for c in v["cells"])
        site = (sx, sy) if side == "out" else (dx, dy)
        kinds[(side, a.group(1), a.group(4), b.group(1), b.group(4), dx - sx, dy - sy, f"X{mx}") + ((dy % 4,) if YMOD else ())][site] = rel
    c = collections.Counter(); kc = collections.Counter(); cz = collections.Counter()
    for k, s in kinds.items():
        if len(s) < 2: kc[(k[0], "single site")] += 1; continue
        cnt = collections.Counter(s.values()); maj = cnt.most_common(1)[0][0]
        kc[(k[0], "same at every site" if len(cnt) == 1 else "differs at some site")] += 1
        for rel in s.values():
            res = "equal" if rel == maj else "superset" if rel > maj else "subset" if rel < maj else "other"
            c[(k[0], res)] += 1; cz[(k[0], "2-cell" if len(rel) == 2 else "other size", res)] += 1
    out[f"uses>={MIN}"] = {"kinds": {f"{a}:{b}": n for (a, b), n in sorted(kc.items())},
                           "sites": {f"{a}:{b}": n for (a, b), n in sorted(c.items())},
                           "sites by code size": {f"{a}:{z}:{b}": n for (a, z, b), n in sorted(cz.items())},
                           "keyed by": "(kind, column, y mod 4)" if YMOD else "(kind, column)"}
    print("uses >=", MIN, out[f"uses>={MIN}"])
json.dump(out, open(args[0], "w"), indent=1)
