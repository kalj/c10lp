#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""M9: hops onto and off the long wires (R24 across, C16 down) from the corpus (corpus_vert.py --long and the older
batches): per key, the cells near the long wire's start that every build using the hop sets.

Key: (u type, u index, v type, v index, u.x - v.x, u.y - v.y, (v.x + v.y) mod 4, v.x mod 8), the hop u -> v; cells relative to
the LAB at v's start (its f0 and row anchor; columns v.x - 1 .. v.x + 1, frames -24..+22, rows -69..0 of v's row and
the rows above / below), kept when every use sets them, at least 5 uses at 3+ positions, 1-3 cells (a driver is a
pair or a single cell; more is co-occurring hops).  For long wires starting outside the LAB columns there is no
anchor: skipped.

  longwire.py [--check]     -> out/longwire.json {"key": [[frame, row], ...]}  (--check: learn on 80%, test 20%)
"""
from __future__ import annotations

import collections
import glob
import json
import os
import random
import re
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # the repo root
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping")]
import lutpos  # noqa: E402
import routegraph as G  # noqa: E402
import routes  # noqa: E402
import xdev  # noqa: E402

OUT = os.path.join(HERE, "out")
P = re.compile(r"(\w+?)_X(\d+)_Y(\d+)_N0_I(\d+)$")
LONG = ("R24", "C16")
MIN_USES, MIN_POS = 5, 3


def anchor(x, y):
    try:
        c0 = lutpos._predict_phys(x, y, 0)
    except (ValueError, KeyError):
        return None
    return min(c[0] for c in c0), min(c[1] for c in c0) + lutpos.PLANE_START[c0[0][2]]


def key(u, v):
    mu, mv = P.match(u), P.match(v)
    if not mu or not mv or not (mu[1] in LONG or mv[1] in LONG):
        return None
    vx, vy = int(mv[2]), int(mv[3])
    # with the column class (v.x mod 8, as the database's tile classes): legality varies by position beyond the row
    # phase (a C16 -> R4 exit and an R4 -> R24 entry learnt elsewhere were refused at X3Y6 / X9Y3)
    return (f"{mu[1]}|{mu[4]}|{mv[1]}|{mv[4]}|{int(mu[2]) - vx}|{int(mu[3]) - vy}|{(vx + vy) % 4}|{vx % 8}", (vx, vy))


def uses(files):
    u = collections.defaultdict(list)
    for name in files:
        rp = os.path.join(OUT, name + ".route.json")
        buf = xdev.load(OUT, name)
        if buf is None or not os.path.exists(rp):
            continue
        for a, b in routes.pips(json.load(open(rp))):
            k = key(a, b)
            if not k:
                continue
            kk, (vx, vy) = k
            an = anchor(vx, vy)
            if an is None:
                continue
            f0, l0 = an
            cells = frozenset((f, r) for f in range(-59, 58) for r in range(-139, 70)
                              if (c := G.cell_of(f0 + f, l0 + r)) and 32 + c[0] * 255 + c[1] < len(buf)
                              and buf[32 + c[0] * 255 + c[1]] >> c[2] & 1)
            u[kk].append(((vx, vy), cells))
    return u


def learn(lst, base_sets):
    # at least 5 uses at 3+ positions: with 3 at 2 the exits off long wires (C16 -> R4, R24 -> R4) generalised badly:
    # first-build exact fell from 36 to 27 of 40 small stress designs (13 corrections, all such exits)
    if len(lst) < MIN_USES or len({p for p, _s in lst}) < MIN_POS:
        return None
    com = set.intersection(*(set(s) for _p, s in lst))
    # minus the cells set at that relative place in the baseline anyway (any LAB pattern): in nearly every build
    com -= base_sets
    return sorted(com) if 1 <= len(com) <= 3 else None   # 1-3: a driver pair / single, more = co-occurring hops


def main() -> int:
    files = []
    for f in sorted(glob.glob(os.path.join(OUT, "*_jobs.json"))):
        if "holdout" in f or "m9k" in f:
            continue
        files += json.load(open(f))
    files = sorted(set(files))
    check = "--check" in sys.argv
    rnd = random.Random(7)
    test = set(rnd.sample(files, len(files) // 5)) if check else set()
    u = uses([n for n in files if n not in test])
    # cells common to every use of every key (the baseline's LAB pattern around any anchor)
    allsets = [set(s) for lst in u.values() for _p, s in lst]
    freq = collections.Counter(c for s in allsets for c in s)
    # cells set around most long-wire starts anyway (the LAB pattern, popular routes): not a hop's own
    base_sets = {c for c, n in freq.items() if n >= 0.2 * len(allsets)}
    # not C16 -> R4: after the stricter evidence still 8 of 9 corrections in 40 small stress designs (those exits keep the
    # exact per-position solves of the pin paths only)
    model = {k: m for k, lst in u.items() if not k.startswith("C16|") or k.split("|")[2] != "R4"
             if (m := learn(lst, base_sets))}
    kinds = collections.Counter("|".join(k.split("|")[0:3:2]) for k in model)
    print(f"{len(u)} keys, {sum(map(len, u.values()))} uses; {len(model)} learnt {dict(kinds)}")
    if check:
        ut = uses(sorted(test))
        ok = bad = unk = 0
        for k, lst in ut.items():
            for _p, s in lst:
                if k not in model:
                    unk += 1
                elif all(tuple(c) in s for c in model[k]):
                    ok += 1
                else:
                    bad += 1
        print(f"held out: {ok} uses with all cells set, {bad} not, {unk} keys unknown")
        return 0
    json.dump({k: [list(c) for c in v] for k, v in model.items()}, open(os.path.join(OUT, "longwire.json"), "w"),
              indent=0)
    print("-> out/longwire.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
