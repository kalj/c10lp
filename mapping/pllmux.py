#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""#65 (Kepler's condition 2): do the PLLs drive any of the not-yet-supported wires near their corners?

The four PLLs sit in the die's corners (primloc.py plllock:K: PLL_1 X0/Y1, PLL_2 X41/Y28, PLL_3 X0/Y28, PLL_4 X41/Y1) and
their `locked` output enters the routing on an R4 there.  Like iomux.py for the I/O blocks: one plllock:K:X_Y design per
probe (the LUT l placed in the LAB where the continuation ends), `locked` forced onto a candidate wire, then on into l.
Candidates: the wires on out/d1_unsupported.json within 5 tiles of the corner; negative controls: 2 per PLL (the same
kind and index 8 tiles inward).  Compiled only, never loaded.

  pllmux.py [--jobs J] [--out F] [--retry EARLIER.json [--alt N]] [--positive] [--only-wires FILE]      -> out/pllmux.json {"PLL_K->wire": {honoured, message, wire hop, control}}
"""
from __future__ import annotations

import concurrent.futures as cf
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping")]
OUT = os.path.join(HERE, "out")
CORNER = {1: (0, 1), 2: (41, 28), 3: (0, 28), 4: (41, 1)}
SEQ0 = 100000                                           # probe numbers (unique build names)
NODE = re.compile(r"(\w+?)_X(\d+)_Y(\d+)_N(\d+)_I(\d+)$")


def plan():
    u = sorted({h.split("->")[0] for h in json.load(open(os.path.join(OUT, "d1_unsupported.json")))["switches"]})
    probes = []
    for k, (cx, cy) in CORNER.items():
        mine = [w for w in u if (m := NODE.match(w)) and abs(int(m[2]) - cx) <= 5 and abs(int(m[3]) - cy) <= 5]
        probes += [(k, w, False) for w in mine]
        for w in mine[:2]:                               # negative controls: 8 tiles further in
            m = NODE.match(w)
            dx = 8 if cx == 0 else -8
            dy = 8 if cy <= 1 else -8
            probes.append((k, f"{m[1]}_X{int(m[2]) + dx}_Y{int(m[3]) + dy}_N0_I{m[5]}", True))
    return probes


def one(k: int, w: str, control: bool, alt: int = 0, seq: int = 0):
    import forcemeasure as FM
    import fzreduce as R
    import rcfforce as F
    import xdev
    rec = {"pll": k, "wire": w, "control": control}
    try:
        conts = FM.continuations(w)
    except Exception as ex:                               # noqa: BLE001
        conts, rec["error"] = [], f"continuations: {str(ex)[:120]}"
    if not conts:
        rec.setdefault("error", "no continuation from the wire in the switch model")
        return rec
    (sx, sy), suffix = conts[min(alt, len(conts) - 1)]   # --retry: another continuation (another LAB and line)
    job = xdev.Job("c10_016", f"plllock:{k}:{sx}_{sy}_{seq}", (10, 10, 0))   # one build per probe (seq)
    try:
        pr = F.Project(job, R.ROOT)
        brs = F.branches(pr.base_rcf)
        sig = next(s for s in brs if s.endswith("|locked"))
        old = brs[sig][0][0]
        # the route keeps the PLL's output node (PLL_LOCKED_PIN) as its first resource: the forced path starts there,
        # then the candidate wire (replacing it gave 'rcf error at hop 0' even for the PLL's own wire: the positive
        # control); the continuation was chosen for a line feeding DATAD
        head = [old[0]] if old and old[0].startswith("PLL_") else []
        rec["wire hop"] = len(head)
        fits = pr.force_batch([(sig, old, head + [w] + suffix, "DATAD")])
        rec["honoured"] = bool(fits and fits[0][0])
        rec["message"] = (fits[0][1] if fits else "")[:200]
        # the question is only the PLL -> wire hop: Quartus may keep it and re-choose the last line and port ("rerouted",
        # the positive control PLL_1 -> R4_X1_Y1_I4 did so), so read the back-annotated route for that hop
        routes = getattr(pr, "last_routes", None) or {}
        took = any(any(a_ == head[-1] and b_ == w for a_, b_ in zip(p_, p_[1:])) for p_, _d in routes.get(sig, ())) if head else False
        rec["pll hop taken"] = took
        if took:
            rec["honoured"] = True
        km = re.search(r"hop (\d+)", rec["message"])
        if not rec["honoured"] and km:
            k_ = int(km[1])
            rec["refused at"] = ("the PLL -> wire hop" if k_ == rec["wire hop"] else "before the wire" if k_ < rec["wire hop"]
                                 else "after the wire (inconclusive)")
    except (SystemExit, Exception) as ex:                 # noqa: BLE001
        rec["error"] = str(ex)[:200]
    return rec


def first_wire(k: int, lx: int, ly: int, seq: int):
    """The wire Quartus puts PLL_K's `locked` on, unforced, with the LUT in LAB (lx, ly)."""
    import fzreduce as R
    import rcfforce as F
    import xdev
    try:
        pr = F.Project(xdev.Job("c10_016", f"plllock:{k}:{lx}_{ly}_{seq}", (10, 10, 0)), R.ROOT)
        brs = F.branches(pr.base_rcf)
        old = brs[next(s_ for s_ in brs if s_.endswith("|locked"))][0][0]
        return k, (old[1] if len(old) > 1 and old[0].startswith("PLL_") else None)
    except (SystemExit, Exception):                       # noqa: BLE001
        return k, None


def positives(jobs: int):
    """Kepler on #65: a forced positive control per PLL.  Unforced builds with the LUT at several LABs near the corner
    show which wires `locked` can take; each distinct one is then forced through one() like any candidate."""
    grid = []
    for k, (cx, cy) in CORNER.items():
        xs = [1, 2, 3, 4] if cx == 0 else [40, 39, 38, 37]
        ys = [1, 2, 3, 4] if cy <= 1 else [28, 27, 26, 25]
        grid += [(k, x, y) for x in xs for y in ys]
    seen = {}
    with cf.ProcessPoolExecutor(jobs) as ex:
        for k, w in ex.map(first_wire, *zip(*grid), range(200000, 200000 + len(grid))):
            if w:
                seen.setdefault(k, set()).add(w)
    return [(k, w, False) for k, ws in sorted(seen.items()) for w in sorted(ws)]


def main() -> int:
    a = sys.argv[1:]
    jobs = int(a[a.index("--jobs") + 1]) if "--jobs" in a else 6
    dst = os.path.join(OUT, a[a.index("--out") + 1] if "--out" in a else "pllmux.json")
    probes = plan()
    alt = 0
    if "--positive" in a:
        # only the positive controls: every wire an unforced build put `locked` on, forced
        probes = positives(jobs)
        print("positive-control wires per PLL:", {k: sum(1 for p_ in probes if p_[0] == k) for k in CORNER}, flush=True)
    if "--only-wires" in a:
        # re-probe these wires (with the PLLs whose corner they are near) and the negative controls
        want = set(json.load(open(os.path.join(OUT, a[a.index("--only-wires") + 1]))))
        probes = [p_ for p_ in probes if p_[1] in want or p_[2]]
    if "--retry" in a:
        # #65: the inconclusive probes of an earlier run (rerouted without the hop, failed build), with the next
        # continuation, so the wire gets a clean answer
        prev = json.load(open(os.path.join(OUT, a[a.index("--retry") + 1])))
        again = {(r["pll"], r["wire"]) for r in prev.values() if not r["control"] and not r.get("honoured")
                 and r.get("refused at") != "the PLL -> wire hop" and "error" not in r}
        probes = [p_ for p_ in probes if (p_[0], p_[1]) in again or p_[2]]
        alt = int(a[a.index("--alt") + 1]) if "--alt" in a else 1
    print(f"{len(probes)} probes ({sum(1 for p in probes if p[2])} controls)", flush=True)
    res = {}
    with cf.ProcessPoolExecutor(jobs) as ex:
        for r in ex.map(one, *zip(*probes), [alt] * len(probes), range(SEQ0, SEQ0 + len(probes))):
            res[f"PLL_{r['pll']}->{r['wire']}"] = r
            if len(res) % 20 == 0:
                json.dump(res, open(dst, "w"), indent=0)
    json.dump(res, open(dst, "w"), indent=0)
    real = [r for r in res.values() if not r["control"]]
    ctl = [r for r in res.values() if r["control"] and "error" not in r]
    nocont = sum(1 for r in real if r.get("error", "").startswith("no continuation"))
    # (Kepler on #65: a failed run is not "no continuation"; the two are counted apart)
    print(f"{len(res)} probes: honoured {sum(1 for r in real if r.get('honoured'))}, refused at the PLL hop "
          f"{sum(1 for r in real if r.get('refused at') == 'the PLL -> wire hop')}, other non-honoured "
          f"{sum(1 for r in real if r.get('honoured') is False and r.get('refused at') != 'the PLL -> wire hop')}, "
          f"no continuation {nocont}, failed runs {sum(1 for r in real if 'error' in r) - nocont}; "
          f"controls {len(ctl)} run, {sum(1 for r in ctl if r.get('honoured'))} honoured (must be 0)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
