#!/usr/bin/env python3
"""r3-263 (worker on benny, 2026-12-23): strictval with an explicit box list per position group.

Coordinator's OK (2026-12-23 ~16:55): a wrapper outside the repo; mapping/strictval.py's own one() / run_design() /
summary() are used unchanged; only the list of boxes handed to each design differs.  strictval.py itself has no
option for these boxes (SV_REGIONS only takes boxes from out/regionscore_goald.json, which covers X1-19 / Y1-17;
SV_GRID_X filters columns only).

  cd <c10lp checkout>; C10LP_GOALD=1 C10LP_OUT_REGION=1,1,40,28 SV_RES=out/<res>.json \\
      python3 sv263.py GROUP N SEED0 [--jobs J] [--regions K]        (GROUP: edge | hole | m9k | edge1b)
  python3 sv263.py --boxes OUT.json                                   (write the three box lists)

Boxes: every box of 3x2 / 2x3 LABs (small, <= 6 LABs, as pick() calls them) and 4x3 / 3x4 (big) whose cells are all
LABs (basegen.labs(): no M9K / multiplier column, not the hole at X1-9 / Y15-19), then per group:
  edge: inside one edge band and touching that die edge: X1-4 (x0 = 1), X37-40 (x1 = 40), Y1-3 (y0 = 1), Y26-28 (y1 = 28)
  hole: inside X1-10 / Y13-21 (the hole's surroundings) with no hole cell
  m9k:  touching an M9K / multiplier column (X13, X25 M9K; X18, X34 multipliers: the columns basegen has no LABs in,
        named in mapping/muxanalyse.py): x1 = c - 1 or x0 = c + 1, rows 2..24 (rows 1 and 25+ are pclass "edge")
  edge1b (added 2026-12-23 ~17:25 at the coordinator's request, after group 1's entered switches all targeted pclass
        "interior"): boxes lying entirely inside mapping/indegree.pclass's edge band, every cell with x <= 1 or x >= 38
        or y <= 1 or y >= 25.  Besides the four sizes above, 1-wide / 1-high boxes (1x3..1x6 at X1, 3x1..6x1 along Y1:
        small, <= 6 LABs; only in column X1 / row Y1) since a 2-wide box at X1 or a 2-high one at Y1 would
        leave the band; elsewhere the band is 3-4 wide and takes the usual sizes.
The edge / hole / m9k lists are unchanged by the edge1b addition (same sizes, same shuffle).
Each list is shuffled with random.Random(263) (bands / sides mixed), {"box": "x0,y0,x1,y1", "pins": "ABCD"} as SV_GRID
makes them (logic in the box, output LE anywhere with C10LP_OUT_REGION=1,1,40,28, as in r3-262).  Per design the list
is rotated as SV_SPREAD=1 does (start at (seed * 7) mod len), then run_design's pick() takes the first K small boxes
and the first 2 big ones (designs of <= 15 registers: small first).
"""
import json
import os
import random
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed

HERE = os.getcwd()
sys.path[:0] = [os.path.join(HERE, d) for d in ("mapping", "lib", "flow")]

SIZES = [(3, 2), (2, 3), (4, 3), (3, 4)]
SPECIAL_COLS = (13, 18, 25, 34)          # M9K X13 / X25, multipliers X18 / X34 (no LABs there)


THIN = [(1, 3), (1, 4), (1, 5), (1, 6), (3, 1), (4, 1), (5, 1), (6, 1)]


def all_boxes(sizes=None) -> list:
    import basegen as B
    labs = {(x, y) for (x, y), _f, _l in B.labs()}
    out = []
    for w, h in (sizes or SIZES):
        for y0 in range(1, 29 - h + 1):
            for x0 in range(1, 41 - w + 1):
                x1, y1 = x0 + w - 1, y0 + h - 1
                if all((x, y) in labs for x in range(x0, x1 + 1) for y in range(y0, y1 + 1)):
                    out.append((x0, y0, x1, y1))
    return out


def groups() -> dict:
    bx = all_boxes()
    hole = {(x, y) for x in range(1, 10) for y in range(15, 20)}
    g = {
        "edge": [b for b in bx if (b[0] == 1 and b[2] <= 4) or (b[2] == 40 and b[0] >= 37)
                 or (b[1] == 1 and b[3] <= 3) or (b[3] == 28 and b[1] >= 26)],
        "hole": [b for b in bx if b[0] >= 1 and b[2] <= 10 and b[1] >= 13 and b[3] <= 21
                 and not any((x, y) in hole for x in range(b[0], b[2] + 1) for y in range(b[1], b[3] + 1))],
        "m9k": [b for b in bx if any(b[2] == c - 1 or b[0] == c + 1 for c in SPECIAL_COLS) and b[1] >= 2 and b[3] <= 24],
    }
    band = lambda x, y: x <= 1 or x >= 38 or y <= 1 or y >= 25           # indegree.pclass "edge"
    thin = [b for b in all_boxes(THIN) if b[2] == 1 or b[3] == 1]       # only in the 1-wide parts of the band
    g["edge1b"] = [b for b in all_boxes(SIZES) + thin
                   if all(band(x, y) for x in range(b[0], b[2] + 1) for y in range(b[1], b[3] + 1))]
    res = {}
    for k, v in g.items():
        v = sorted(v)
        random.Random(263).shuffle(v)
        res[k] = [{"box": "%d,%d,%d,%d" % b, "pins": "ABCD"} for b in v]
    return res


def main() -> int:
    a = sys.argv[1:]
    if a and a[0] == "--boxes":
        g = groups()
        json.dump(g, open(a[1], "w"), indent=0)
        for k, v in g.items():
            area = lambda b: (b[2] - b[0] + 1) * (b[3] - b[1] + 1)
            sm = sum(1 for r in v if area(list(map(int, r["box"].split(",")))) <= 6)
            print(f"{k}: {len(v)} boxes ({sm} small, {len(v) - sm} big)")
        return 0
    import strictval as SV
    jobs = int(a[a.index("--jobs") + 1]) if "--jobs" in a else 3
    SV.K = int(a[a.index("--regions") + 1]) if "--regions" in a else 6
    a = [x for i, x in enumerate(a) if not x.startswith("--") and (i == 0 or not a[i - 1].startswith("--"))]
    grp, n, seed0 = a[0], int(a[1]), int(a[2])
    regions = groups()[grp]
    print(f"sv263: group {grp}, {len(regions)} boxes, K={SV.K}, results {SV.RES}", flush=True)
    res = json.load(open(SV.RES)) if os.path.exists(SV.RES) else {}
    seeds = [s for s in range(seed0, seed0 + n) if f"rd{s}" not in res]
    rot = lambda s_: regions[(s_ * 7) % len(regions):] + regions[:(s_ * 7) % len(regions)]   # as SV_SPREAD=1
    with ThreadPoolExecutor(jobs) as ex:
        futs = {ex.submit(SV.one, s_, rot(s_)): s_ for s_ in seeds}
        for fu in as_completed(futs):                     # as strictval.main: saved and printed as each finishes
            s, rec = futs[fu], fu.result()
            rec["group"] = grp
            res[f"rd{s}"] = rec
            json.dump(res, open(SV.RES + ".tmp", "w"), indent=0)
            os.replace(SV.RES + ".tmp", SV.RES)
            print(f"rd{s}: " + (f"certified in {rec['region']}, equivalent {rec['equivalent']}, cross-check "
                                f"{'IDENTICAL' if rec['identical'] else 'DIFFERENT ' + str(rec.get('xcheck', {}))}" if rec.get("certified")
                                else f"not certified ({len(rec['tried'])} regions{', budget' if rec.get('budget') else ''})")
                  + f", {rec['seconds']} s", flush=True)
    print(SV.summary(res))
    return 0


if __name__ == "__main__":
    sys.exit(main())
