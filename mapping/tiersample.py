#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Bound the error rate of the one-machine tier of solved class codes by direct measurement of a random sample
(the user's decision, 2026-12-12: campaign agreement is not a second test; a measured random sample is).

A random sample of keys accepted by one machine only (out/measured_classsolve_accepted.json).  For each: a random
position where the key applies (classsolve.key_of(u, v) gives back the key), and --builds fresh fuzz designs with a
net forced through u -> v among --nets random context nets (rcffuzz's planner and build).  In every honoured build the
code's cells are read at their real bytes, and a window around the code (+-3 frames, +-8 rows) is read too.
Per key:
  - "confirmed": every code cell set in every honoured build, and no window cell outside the code set in all of them;
  - "code cell not set": a code cell clear in some honoured build: the code is wrong;
  - "possible extra cell": a window cell outside the code set in every honoured build and in none of the controls (up
    to two builds routing the same source u to another target: a cell set there belongs to u's use, not to the hop);
  - "too few honoured builds": fewer than 2 (one build can't separate the key's cells from its surroundings);
  - "not measured": no planned path, or no honoured build.
LUT cells of the LABs around the switch are left out of the window (data, never routing).
The error rate's 95% upper bound (Clopper-Pearson) over the measured keys is printed.

  tiersample.py [--keys N] [--builds B] [--nets K] [--seed S] [--workers W] [--from FILE] [--out F]  -> out/tiersample.json
  (--from: sample these keys instead of the one-machine tier: a JSON list, or a wwcheck report's "keys inconclusive only")
  (--cells FILE: #60, {"held": {hop: [[frame, row], ...]}}: each hop at its position, model cells as the code, the far
   cells read chip-wide in every build and control)
  (--at FILE: a JSON list of switches "u->v": each key measured at that switch's position, one per key; #52)
Builds go to C10LP_FUZZ (default out/tiersample_builds/): bitstreams, never pushed.
"""
from __future__ import annotations

import collections
import json
import os
import random
import sys
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping")]
OUT = os.path.join(HERE, "out")
os.environ.setdefault("C10LP_FUZZ", os.path.join(OUT, "tiersample_builds"))


def upper95(k: int, n: int) -> float:
    """Clopper-Pearson 95% upper bound for k failures in n (bisection on the binomial tail)."""
    from math import comb
    if n == 0:
        return 1.0
    lo, hi = k / n, 1.0
    for _ in range(60):
        p = (lo + hi) / 2
        tail = sum(comb(n, i) * p ** i * (1 - p) ** (n - i) for i in range(k + 1))
        lo, hi = (p, hi) if tail > 0.025 else (lo, p)
    return hi


def main() -> int:
    import basegen as B
    import classsolve as CS
    import muxanalyse as MA
    import rcffuzz
    import routegraph as G
    import xdev
    a = sys.argv[1:]
    opt = lambda k, d: int(a[a.index(k) + 1]) if k in a else d
    nkeys, nb, nets, seed, workers = opt("--keys", 300), opt("--builds", 4), opt("--nets", 20), opt("--seed", 5150), opt("--workers", 8)
    acc = json.load(open(os.path.join(OUT, "measured_classsolve_accepted.json")))
    prov = sorted(k for k, e in acc.items() if len(e.get("sources", e.get("accepted_by", []))) == 1)   # one data source
    if "--from" in a:
        # issue #27: the population from a file instead (a JSON list of keys, or a wwcheck report's "keys inconclusive
        # only"), accepted keys of either tier
        src = json.load(open(a[a.index("--from") + 1]))
        src = src.get("keys inconclusive only", []) if isinstance(src, dict) else src
        prov = sorted(k for k in set(src) if k in acc)
    rnd = random.Random(seed)
    anc = {(x, y): (f0, l0) for (x, y), f0, l0 in B.labs()}
    at = {}
    if "--at" in a:
        # #52: measure the accepted class code at exactly these switches ("u->v"; one per key), e.g. where the code and
        # the switch model disagree: a confirmed code there says the model is wrong at that position
        for h in json.load(open(a[a.index("--at") + 1])):
            u_, v_ = h.split("->")
            k_ = CS.key_of(u_, v_, anc, MA)
            ks_ = "|".join(map(str, k_)) if k_ else None
            if ks_ in acc and ks_ not in at:
                pv_ = CS.parse(v_)
                at[ks_] = (u_, v_, pv_[1], pv_[2])
        prov = sorted(at)
    far, mcode = {}, {}
    if "--cells" in a:
        # #60: hops (any certification source) with cells far from their code that may belong to it ({"held": {hop:
        # [[frame, row, ...], ...]}}, out/assoc_hold.json); each measured at its own position with its model cells as
        # the code, and the far cells read in every honoured build and control wherever they are on the chip
        import switchmodel as S_
        import lutpos as LP_
        m_ = S_.Model()
        src_ = json.load(open(a[a.index("--cells") + 1]))
        for h, cs in src_.get("held", src_).items():
            u_, v_ = h.split("->")
            pv_ = CS.parse(v_)
            a0 = CS.vanchor(pv_[1], pv_[2], anc) if pv_ else None
            mc = m_.bits(u_, v_) or []
            if not (a0 and mc):
                continue
            at[h] = (u_, v_, pv_[1], pv_[2])
            far[h] = [(c[0], c[1]) for c in cs]
            mcode[h] = [[f - a0[0], i + LP_.PLANE_START[p] - a0[1]] for f, i, p in mc]
        prov = sorted(at)
    sample = rnd.sample(prov, min(nkeys, len(prov)))
    P = rcffuzz.Planner()
    jobs, keyinfo = [], {}
    for ki, ks in enumerate(sample):
        f = ks.split("|")
        # every grid position, not only LABs: keys of wires starting where there is no LAB (N classes) live there
        cands = [(x, y) for x in range(0, 42) for y in range(1, 29)]
        rnd.shuffle(cands)
        pos = at.get(ks)
        for (x, y) in ([] if pos else cands):
            u = f"{f[0]}_X{x + int(f[2])}_Y{y + int(f[3])}_N0_I{f[1]}"
            v = f"{f[4]}_X{x}_Y{y}_N0_I{f[5]}"
            k = CS.key_of(u, v, anc, MA)
            if k and "|".join(map(str, k)) == ks:
                pos = (u, v, x, y)
                break
        keyinfo[ks] = {"position": pos}
        if not pos:
            continue
        u, v, x, y = pos
        for b in range(nb):
            s = seed * 10000 + ki * 10 + b
            r2 = random.Random(s)
            ctx = P.plan(nets, r2)
            used = {n for _u, _v, p, _s, _d, _q in ctx for n in p}
            used_le = {z for _u, _v, _p, sl, dl, _q in ctx for z in (sl, dl)}
            r = P.net(u, v, used, used_le, r2)
            jobs.append((ks, [(u, v) + tuple(r)] + ctx if r else None, s, None))
        # controls: the same source u to other targets v2 (a cell set there too belongs to u's use, e.g. the driver
        # of u, not to the hop u -> v; the smoke test kept 5 such cells across 4 builds)
        alts = [m for m, _c in P.g.get(u, ()) if m != v]
        rnd.shuffle(alts)
        for ci, v2 in enumerate(alts[:2]):
            s = seed * 10000 + ki * 10 + 5 + ci
            r2 = random.Random(s)
            ctx = P.plan(nets, r2)
            used = {n for _u, _v, p, _s, _d, _q in ctx for n in p}
            used_le = {z for _u, _v, _p, sl, dl, _q in ctx for z in (sl, dl)}
            r = P.net(u, v2, used, used_le, r2)
            if r:
                jobs.append((ks, [(u, v2) + tuple(r)] + ctx, s, v2))
    res = {ks: {"position": keyinfo[ks]["position"], "code": mcode[ks] if ks in mcode else acc[ks]["code"], "builds": 0,
                "honoured": 0, "no path": 0, "observations": [], "controls": [],
                **({"far cells": far[ks], "far set (builds)": [], "far set (controls)": []} if ks in far else {})}
           for ks in sample}

    def one(job):
        ks, plan, s, v2 = job
        e = res[ks]
        if plan is None:
            e["no path"] += 1
            return
        r = rcffuzz.build(plan, s)
        e["builds"] += 1
        if "error" in r:
            return
        spec = "-".join(f"{p_[3][0]}_{p_[3][1]}_{p_[3][2]}_{p_[4][0]}_{p_[4][1]}_{p_[4][2]}" for p_ in plan)
        nm = xdev.Job("c10_016", f"fz:{s}:{spec}", (10, 10, 0), "vidor").name
        rp = os.path.join(os.environ["C10LP_FUZZ"], nm + ".route.json")
        if not os.path.exists(rp):
            return
        u, v, x, y = e["position"]
        rj = json.load(open(rp))
        if not rj.get("forced", {}).get(f"{u}->{v2 or v}"):
            return
        if v2 and any(isinstance(n_, list) and n_ and n_[0] == v for pth in rj.get("paths", {}).values() for n_ in pth):
            # a control must route nothing into v (Kepler on #51, 2026-12-16): else a cell of the hop itself, or of
            # v's mux, would be discounted as u's
            e["controls rejected (v routed)"] = e.get("controls rejected (v routed)", 0) + 1
            return
        rbf = open(rp[:-len(".route.json")] + ".rbf", "rb").read()
        f0, l0 = CS.vanchor(x, y, anc)                    # also where there is no LAB (N classes)
        code = [(f0 + c[0], l0 + c[1]) for c in e["code"]]
        fs = [c[0] for c in code]
        rs = [c[1] for c in code]
        # LUT cells of the LABs around (data, never routing: the destination LEs' masks, as classsolve strips them)
        import lutpos
        lut = set()
        for xx in (x - 1, x, x + 1):
            for yy in (y - 1, y, y + 1):
                for n_ in range(0, 32, 2):
                    try:
                        lut |= {(ff, ii + lutpos.PLANE_START[pp]) for ff, ii, pp in lutpos._predict_phys(xx, yy, n_)}
                    except (ValueError, KeyError):
                        pass
        on = set()
        for fr in range(min(fs) - 3, max(fs) + 4):
            for row in range(min(rs) - 8, max(rs) + 9):
                c = G.cell_of(fr, row)
                if c and (fr, row) not in lut and (rbf[32 + c[0] * 255 + c[1]] >> c[2]) & 1:
                    on.add((fr - f0, row - l0))
        if "far cells" in e:
            fs_ = [list(fc) for fc in e["far cells"] if (lambda c_: c_ and (rbf[32 + c_[0] * 255 + c_[1]] >> c_[2]) & 1)(G.cell_of(*fc))]
            e["far set (controls)" if v2 else "far set (builds)"].append(fs_)
        if v2:
            e["controls"].append(sorted(on))
            return
        e["honoured"] += 1
        e["observations"].append(sorted(on))

    with ThreadPoolExecutor(workers) as ex:
        list(ex.map(one, [j for j in jobs]))
    verdicts = {}
    for ks, e in res.items():
        obs = [set(map(tuple, o)) for o in e["observations"]]
        code = {tuple(c) for c in e["code"]}
        if not obs:
            v_ = "not measured"
        elif any(not code <= o for o in obs):
            v_ = "code cell not set"
        elif len(obs) < 2:
            v_ = "too few honoured builds"                # one build can't tell a key's cell from its surroundings
        elif set.intersection(*obs) - code - set().union(*[set(map(tuple, c)) for c in e["controls"]]):
            v_ = "possible extra cell"
            e["extra"] = sorted(set.intersection(*obs) - code - set().union(*[set(map(tuple, c)) for c in e["controls"]]))
        else:
            v_ = "confirmed"
        if "far cells" in e and len(obs) >= 2:
            fb = [set(map(tuple, x)) for x in e["far set (builds)"]]
            fcs = set().union(*[set(map(tuple, x)) for x in e["far set (controls)"]]) if e["far set (controls)"] else set()
            always = set.intersection(*fb) if fb else set()
            e["far verdict"] = ("far cell set in every honoured build, in no control: the code lacks it" if always - fcs
                                else "far cells not with the hop (refuted)" if not always
                                else "far cell set with the hop and in a control (u's, not the hop's)")
            # (Kepler on #60: "confirmed" must mean complete, not only "the code's own cells are set")
            if always - fcs and v_ == "confirmed":
                v_ = "code lacks a far cell"
        e["verdict"] = v_
        verdicts[v_] = verdicts.get(v_, 0) + 1
    n = (verdicts.get("confirmed", 0) + verdicts.get("code cell not set", 0) + verdicts.get("possible extra cell", 0)
         + verdicts.get("code lacks a far cell", 0))
    k = verdicts.get("code cell not set", 0) + verdicts.get("possible extra cell", 0) + verdicts.get("code lacks a far cell", 0)
    dst = a[a.index("--out") + 1] if "--out" in a else os.path.join(OUT, "tiersample.json")
    json.dump(res, open(dst, "w"), indent=1, default=list)
    print(f"{len(sample)} sampled of {len(prov)} {"keys from " + a[a.index("--from") + 1] if "--from" in a else "one-machine keys"}: {verdicts}")
    fv = collections.Counter(e.get("far verdict") for e in res.values() if e.get("far verdict"))
    if fv:
        print(f"far cells (#60): {dict(fv)}")
    print(f"measured {n}: wrong or doubtful {k} -> error rate {100 * k / max(n, 1):.2f}%, 95% upper bound "
          f"{100 * upper95(k, n):.2f}% (counting every 'possible extra cell' as an error until followed up)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
