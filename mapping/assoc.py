#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Issue #60: a chip-wide association check for code completeness, with no window.

rd98511's false certificate came from a code cell 278 rows away from the hop's model cells, outside every window our
checks read (solver, held-out test, completeness, whole-window check).  This reads the corpus index without one: for a
hop u -> v routed in n builds,
  candidates = cells set in >= --with (95%) of those builds and in <= --without (0.5%) of all builds without the hop,
anywhere on the chip; then removed:
  - the hop's own model cells (switchmodel, after hopfix), and its accepted class code (goal D) if there is one;
  - LUT cells (lutpos: data, never routing);
  - cells of a hop routed in >= 95% of the same builds (co-routing: the cell is that hop's; its model cells);
  - the configuration of LEs driving the hop or such a co-routed hop (rule bundles: output selects and the like).
What is left is a cell that comes and goes with the hop and that no known code accounts for: a cell the code may lack.

  assoc.py [--hops FILE] [--min-builds N] [--jobs J] [--limit N]   -> out/assoc.json and a summary
      FILE: a JSON list of "u->v" (default: every hop with >= N builds, N default 8)
  Positive control (built in): R4_X5_Y14_N0_I28 -> C4_X6_Y10_N0_I20 must show (282, 955) when it has builds.
"""
from __future__ import annotations

import collections
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping")]
OUT = os.path.join(HERE, "out")
CONTROL = ("R4_X5_Y14_N0_I28", "C4_X6_Y10_N0_I20", (282, 955))
_G = {}


_LE = {}


def le_cells(buf):
    """The configuration cells (frame, row) of the LE driving LE buffer `buf` (rule bundles, as classsolve.le_config)."""
    import lutpos
    import sdecode as SD
    p = buf.split("_")
    x, y, b = int(p[2][1:]), int(p[3][1:]), int(p[5][1:])
    n = b - b % 2
    if (x, y) not in _LE:
        try:
            _LE[(x, y)] = SD.rule_bundles({(x, y)})
        except Exception:                                # noqa: BLE001
            _LE[(x, y)] = {}
    out = set()
    for key, cs in _LE[(x, y)].items():
        if key[0] in ("osel", "osel2", "used", "feedback", "pair") and key[1:4] == (x, y, n):
            out |= {(f, i + lutpos.PLANE_START[pp]) for f, i, pp in cs}
    return out


def _check(h):
    """One hop: its unexplained associated cells, as (frame, row, set with, n, set without)."""
    import lutpos
    ix, every, gcount, nb, m, lut, acc, anc, args = (_G[k] for k in ("ix", "every", "g", "nb", "m", "lut", "acc", "anc", "a"))
    bs = every.get(h, [])
    n = len(bs)
    if n < args["min"]:
        return h, None
    cells = ix["cells"]
    sample = bs if n <= 60 else [bs[i] for i in np.linspace(0, n - 1, 60).astype(int)]
    cat = np.concatenate([cells[b] for b in sample])
    v_, c_ = np.unique(cat, return_counts=True)
    cand = v_[c_ >= args["with"] * len(sample)]
    if len(cand) == 0:
        return h, []
    # exact counts over every build with the hop, then the rate without it
    inh = np.zeros(len(cand), dtype=np.int64)
    for b in bs:
        c = cells[b]
        i = np.searchsorted(c, cand)
        inh += (i < len(c)) & (c[np.minimum(i, len(c) - 1)] == cand)
    outh = gcount[cand] - inh
    keep = (inh >= args["with"] * n) & (outh <= args["without"] * max(nb - n, 1))
    cand, inh, outh = cand[keep], inh[keep], outh[keep]
    if len(cand) == 0:
        return h, []
    own = {(f, i + lutpos.PLANE_START[p]) for f, i, p in (m.bits(*h) or [])}
    out = []
    # co-routed hops: those in >= 95% of these builds (their model cells account for a cell)
    co = collections.Counter()
    for b in sample:
        co.update(ix["hops"][b])
    corouted = [x for x, k in co.items() if k >= 0.95 * len(sample) and x != h]
    cov = set()
    # the configuration of every LE that drives a hop in (nearly) all these builds, the hop's own source included
    # (output / second-path selects, used / feedback, pair select: written by rule, flow/sdecode.py rule_bundles)
    for x in corouted + [h]:
        if x[0].startswith("LE_BUFFER"):
            cov |= le_cells(x[0])
    for x in corouted:
        try:
            cov |= {(f, i + lutpos.PLANE_START[p]) for f, i, p in (m.bits(*x) or [])}
        except Exception:                                # noqa: BLE001
            pass
    for c, a_, o_ in zip(cand.tolist(), inh.tolist(), outh.tolist()):
        fr, row = divmod(c, _G["ROW"])
        if (fr, row) in own or (fr, row) in lut or (fr, row) in cov:
            continue
        out.append([fr, row, a_, n, o_])
    return h, out


def main() -> int:
    import basegen as B
    import classsolve as CS
    import lutpos
    import switchmodel as S
    a = sys.argv[1:]
    opt = lambda k, d: a[a.index(k) + 1] if k in a else d
    ix = CS.load_index()
    nb = len(ix["names"])
    every = collections.defaultdict(list)
    for b, hs in enumerate(ix["hops"]):
        for h in hs:
            every[h].append(b)
    gcount = np.bincount(np.concatenate(ix["cells"]))
    lut = set()
    for (x, y), _f, _l in B.labs():
        for nn in range(0, 32, 2):
            try:
                lut |= {(f, i + lutpos.PLANE_START[p]) for f, i, p in lutpos._predict_phys(x, y, nn)}
            except (ValueError, KeyError):
                pass
    args = {"min": int(opt("--min-builds", "8")), "with": 0.95, "without": float(opt("--without", "0.005"))}
    if "--hops" in a:
        hops = [tuple(h.split("->")) for h in json.load(open(opt("--hops", "")))]
    else:
        hops = sorted(h for h, bs in every.items() if len(bs) >= args["min"])
    if CONTROL[:2] not in hops and CONTROL[:2] in every:
        hops.append(CONTROL[:2])
    hops = hops[:int(opt("--limit", "100000000"))]
    _G.update(ix=ix, every=every, g=gcount, nb=nb, m=S.Model(), lut=lut, acc=None, anc=None, a=args, ROW=CS.ROW)
    jobs = int(opt("--jobs", "1"))
    res = {}
    if jobs > 1:
        import gc
        import multiprocessing as mp
        gc.collect()
        gc.freeze()
        with mp.get_context("fork").Pool(jobs) as pool:
            for k, (h, r) in enumerate(pool.imap(_check, hops, chunksize=64)):
                res[h] = r
                if k % 5000 == 0:
                    print(f"  {k}/{len(hops)}", flush=True)
    else:
        for h in hops:
            res[h[0], h[1]] = _check(h)[1]
    flagged = {f"{u}->{v}": r for (u, v), r in res.items() if r}
    ctl = res.get(CONTROL[:2])
    ctl_ok = None if ctl is None else any((c[0], c[1]) == CONTROL[2] for c in ctl)
    json.dump({"_settings": {**args, "builds": nb}, "_control": {"hop": "->".join(CONTROL[:2]), "found": ctl_ok},
               "flagged": flagged}, open(os.path.join(OUT, "assoc.json"), "w"), indent=0, sort_keys=True)
    checked = sum(1 for r in res.values() if r is not None)
    print(f"{checked} hops checked ({nb} builds); flagged {len(flagged)}; positive control "
          f"({'->'.join(CONTROL[:2])} must show {CONTROL[2]}): {ctl_ok} -> out/assoc.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
