#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""#78 step 2: calibrate #60's static mux rule (mapping/muxcheck.py) on the R4 / C4 driver muxes with seeded faults,
as #71 did for the line muxes (linecheck.py), before any driver-mux input enters the model.

The rule (muxcheck.py, per target with >= 3 coded inputs): the block is the frame / row span of the cells >= 2 inputs
share; an input is flagged when its code has fewer cells than the siblings' usual count, a cell more than 1 frame /
1 row outside the block, or (2-cell muxes) no cell shared with any sibling ("lonely").
Calibration on the certified driver muxes (strict table, targets R4 / C4 with >= MINI certified coded inputs):
  - false flags: inputs the rule flags in the unmodified muxes;
  - per fault kind, the share of seeded faults the rule flags:
      drop       remove one cell of a 2-cell code;
      neighbour  replace one cell with a cell of another driver mux's code next to this one (frames / rows within 4);
      far        move one cell by 2-6 frames or 2-4 rows;
      swap       exchange two inputs' codes (statically undetectable by construction: a known blind spot).

  drvcheck.py [--mini N] [--faults N] [--seed S] [--refined]   -> out/drvcheck.json and a summary
"""
from __future__ import annotations

import collections
import json
import os
import random
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping")]
OUT = os.path.join(HERE, "out")


def flags(code: dict, v: str = "", refined: bool = False) -> set:
    """muxcheck.py's rule on one mux {input: set of (frame, row)} -> the flagged inputs.  refined (#78): C4 targets'
    blocks reach 3 frames beyond the shared core (their member cells sit at +2 / +3 frames), and a 1-cell code inside a
    sibling's code is the group-only make-up (as for line muxes), not short."""
    code = {u: c for u, c in code.items() if c}
    if len(code) < 3:
        return set()
    size = collections.Counter(len(c) for c in code.values()).most_common(1)[0][0]
    cnt = collections.Counter(c for cs in code.values() for c in cs)
    core = [c for c, k in cnt.items() if k >= 2]
    if not core:
        return set()
    f0, f1 = min(c[0] for c in core), max(c[0] for c in core)
    r0, r1 = min(c[1] for c in core), max(c[1] for c in core)
    fhi = 3 if (refined and v.startswith("C4_")) else 1
    out = set()
    for u, cs in code.items():
        outside = [c for c in cs if not (f0 - 1 <= c[0] <= f1 + fhi and r0 - 1 <= c[1] <= r1 + 1)]
        others = set().union(*[c for w, c in code.items() if w != u])
        lonely = size >= 2 and not (cs & others)
        short = len(cs) < size and not (refined and any(cs < c for w, c in code.items() if w != u))
        if refined and v.startswith("R4_") and len(cs) == 1:
            # R4 targets: a 1-cell code sharing no cell is a normal shape (flagged ones are validated end to end at the
            # base rate of their kind: R4 -> R4 326 / 1,268, C4 -> R4 71 / 88; 2026-12-23)
            short = lonely = False
        if short or outside or lonely:
            out.add(u)
    return out


def main() -> int:
    import lutpos as LP
    import switchmodel as S
    a = sys.argv[1:]
    opt = lambda k, d: int(a[a.index(k) + 1]) if k in a else d
    mini, nf, rnd = opt("--mini", 4), opt("--faults", 3000), random.Random(opt("--seed", 78))
    m = S.Model()
    by = collections.defaultdict(dict)
    for h in json.load(open(os.path.join(OUT, "strict_switches_goald.json"))):
        u, v = h.split("->")
        if v.startswith(("R4_", "C4_")):
            b = m.bits(u, v)
            if b:
                by[v][u] = {(f, i + LP.PLANE_START[p]) for f, i, p in b}
    muxes = {v: c for v, c in by.items() if len(c) >= mini}
    # false flags on the unmodified muxes
    refined = "--refined" in a
    ff = {v: flags(c, v, refined) for v, c in muxes.items()}
    nin = sum(len(c) for c in muxes.values())
    nff = sum(len(x) for x in ff.values())
    clean = [v for v, x in ff.items() if not x]          # faults are seeded only into muxes the rule passes as they are
    # neighbour cells: other driver muxes' cells near each mux
    cells_of = {v: set().union(*c.values()) for v, c in muxes.items()}
    grid = collections.defaultdict(list)
    for v, cs in cells_of.items():
        f, r = min(cs)
        grid[(f // 8, r // 8)].append(v)
    res = collections.Counter()
    for kind in ("drop", "neighbour", "far", "swap"):
        done = tries = 0
        while done < nf and tries < 20 * nf:
            tries += 1
            v = rnd.choice(clean)
            code = {u: set(c) for u, c in muxes[v].items()}
            u = rnd.choice(sorted(code))
            if kind == "drop":
                if len(code[u]) != 2:
                    continue
                code[u].discard(rnd.choice(sorted(code[u])))
            elif kind == "neighbour":
                f, r = min(cells_of[v])
                near = [w for gx in (-1, 0, 1) for gy in (-1, 0, 1) for w in grid[(f // 8 + gx, r // 8 + gy)] if w != v]
                pool = [c for w in near for c in cells_of[w] if c not in cells_of[v]
                        and abs(c[0] - f) <= 4 and abs(c[1] - r) <= 4]
                if not pool:
                    continue
                old = rnd.choice(sorted(code[u]))
                code[u] = (code[u] - {old}) | {rnd.choice(sorted(pool))}
            elif kind == "far":
                old = rnd.choice(sorted(code[u]))
                df = rnd.choice([-1, 1]) * rnd.randint(2, 6) if rnd.random() < 0.5 else 0
                dr = rnd.choice([-1, 1]) * rnd.randint(2, 4) if df == 0 else 0
                code[u] = (code[u] - {old}) | {(old[0] + df, old[1] + dr)}
            else:
                w = rnd.choice(sorted(set(code) - {u}))
                if code[u] == code[w]:
                    continue
                code[u], code[w] = code[w], code[u]
            done += 1
            res[(kind, "caught" if u in flags(code, v, refined) else "missed")] += 1
    rate = {k: f"{res[(k, 'caught')]} / {res[(k, 'caught')] + res[(k, 'missed')]}" for k in ("drop", "neighbour", "far", "swap")}
    out = {"muxes": len(muxes), "inputs": nin, "false flags": nff, "muxes with a false flag": len(muxes) - len(clean),
           "seeded faults caught": rate, "false-flag examples": {v: sorted(x) for v, x in list(ff.items()) if x}}
    json.dump(out, open(os.path.join(OUT, "drvcheck.json"), "w"), indent=0, default=list)
    print(f"{len(muxes)} driver muxes (>= {mini} certified coded inputs), {nin} inputs; false flags {nff} "
          f"({len(muxes) - len(clean)} muxes); seeded faults caught: {rate}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
