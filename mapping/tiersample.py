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
  - "too few honoured builds": fewer than MIN_HONOURED = 4 (Kepler on #63, 2026-12-19: verdicts from 2-3 builds were
    false alarms twice; was 2);
  - "not measured": no planned path, or no honoured build.
LUT cells of the LABs around the switch are left out of the window (data, never routing).
The error rate's 95% upper bound (Clopper-Pearson) over the measured keys is printed.

  tiersample.py [--keys N] [--builds B] [--nets K] [--seed S] [--workers W] [--from FILE] [--out F]  -> out/tiersample.json
  (--from: sample these keys instead of the one-machine tier: a JSON list, or a wwcheck report's "keys inconclusive only")
  (--cells FILE: #60, {"held": {hop: [[frame, row], ...]}}: each hop at its position, model cells as the code, the far
   cells read chip-wide in every build and control)
  (--farspan N --hops FILE: #60's far-end measurement: every routing-zone cell of the LABs along each switch's long
   wire, up to N LABs either way, read in every build and control, minus what the build's own routes explain)
  (--at FILE: a JSON list of switches "u->v": each key measured at that switch's position, one per key; #52)
  (--near FILE: a JSON list of switches "u->v": each switch at its own position with its model code, one entry per
   switch, near side only: for switches without a long wire; those without a model code are listed in _no_code)
  (--pack K: up to K probes / controls share one build in place of random context nets; shuffled partners)
  (--from-partial FILE: the verdicts from a stopped run's FILE (its --out + ".partial"), with the run's own arguments)
Builds go to C10LP_FUZZ (default out/tiersample_builds/): bitstreams, never pushed.
"""
from __future__ import annotations

MIN_HONOURED = 4                                       # see "too few honoured builds" above
import collections
import json
import threading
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


def pcode_rel(pc, a0):
    """--pcodes: an absolute code [[frame, byte, plane], ...] -> tiersample's code form (frame, row) relative to a0."""
    import lutpos as LP_
    return [[f - a0[0], i + LP_.PLANE_START[q] - a0[1]] for f, i, q in pc]


def seeded_code(code):
    """A run's own seeded control: the code with its first cell moved one row (a code that can't be right)."""
    return [[code[0][0], code[0][1] + 1]] + [list(c) for c in code[1:]]


def code_verdict(obs, code, controls, min_honoured):
    """The near-code verdict from the honoured builds' cell sets (obs) and the controls' (as in main)."""
    if not obs:
        return "not measured", None
    if any(not code <= o for o in obs):
        return "code cell not set", None
    if len(obs) < min_honoured:
        return "too few honoured builds", None
    extra = set.intersection(*obs) - code - set().union(*[set(map(tuple, c)) for c in controls])
    return ("possible extra cell", sorted(extra)) if extra else ("confirmed", None)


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
    pack, tasks = opt("--pack", 1), []
    # --controls N (default 2): control builds per probe; Kepler on #78 (2026-12-25): a far verdict needs >= 2 usable
    # controls, and a cell refutes only if in every one, so a retry asks for more. At most 8 (30 Dec, was 4: the
    # replication bar in DECISIONS 2026-12-29 is 6 controls). Without --pack a key's builds and controls take seed
    # offsets ki*10 + 0..4 and + 5..; more than 5 builds or controls overlap the next key's: use --pack for those
    nctl = min(opt("--controls", 2), 8)
    acc = json.load(open(os.path.join(OUT, "measured_classsolve_accepted.json")))
    import switchmodel as S_e
    for nm_ in S_e.entries():
        # #71 / #78 entry probes (Kepler's condition 4): the entered keys are measured like accepted ones, flag on
        if os.path.exists(os.path.join(OUT, f"{nm_}_keys.json")):
            for k_, e_ in json.load(open(os.path.join(OUT, f"{nm_}_keys.json")))["keys"].items():
                acc.setdefault(k_, e_)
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
    no_code = []                                         # --near: listed switches without a model code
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
    if "--near" in a:
        # r3-289b (2026-12-29): the near-side probe of each listed switch ("u->v") at its own position, with the code
        # the switch model certifies it with (any source: class-carried codes too), one entry per switch (--at keeps one
        # per accepted key). For switches without a long wire, whose code lies within the LAB: no far side to read. A
        # switch without a model code is not probed (fail-closed: listed in "_no_code")
        import switchmodel as S_
        import lutpos as LP_
        m_ = S_.Model()
        for h in json.load(open(a[a.index("--near") + 1])):
            u_, v_ = h.split("->")
            pv_ = CS.parse(v_)
            a0 = CS.vanchor(pv_[1], pv_[2], anc) if pv_ else None
            mc = m_.bits(u_, v_) or []
            if not (a0 and mc):
                no_code.append(h)
                continue
            at[h] = (u_, v_, pv_[1], pv_[2])
            mcode[h] = [[f - a0[0], i + LP_.PLANE_START[p] - a0[1]] for f, i, p in mc]
        if at:
            # the run's own control: the first switch again, with one code cell moved one row (a code that can't be
            # right): it must come out "code cell not set", or the run can't catch a wrong code (zero needs a control)
            h0 = sorted(at)[0]
            at[h0 + "#seeded"] = at[h0]
            mcode[h0 + "#seeded"] = [[mcode[h0][0][0], mcode[h0][0][1] + 1]] + mcode[h0][1:]
        prov = sorted(at)
        print(f"--near: {len(at) - bool(at)} switches with a model code (+ 1 seeded control), {len(no_code)} without "
              f"(not probed)", flush=True)
    farspan = int(a[a.index("--farspan") + 1]) if "--farspan" in a else 0
    far_na = {}                                           # --hops switches the far-span measurement can't take
    if farspan:
        # #60: the far-end measurement: for each switch "u->v" of --hops FILE on a long wire, the cells to read are every
        # routing-zone cell of the LABs along that wire (up to --farspan LABs either way), not a flagged list; in each
        # build the cells its own routes, LUTs and LE input selects account for are subtracted (below)
        import re as re_
        import switchmodel as S_
        import lutpos as LP_
        m_ = S_.Model()
        _BITS = {}
        NODE_ = re_.compile(r"(\w+?)_X(\d+)_Y(\d+)_N\d+_I\d+$")
        lutset = set()
        for (x_, y_) in anc:
            for n_ in range(0, 32, 2):
                try:
                    lutset |= {(f_, i_ + LP_.PLANE_START[p_]) for f_, i_, p_ in LP_._predict_phys(x_, y_, n_)}
                except (ValueError, KeyError):
                    pass
        import sdecode as SD_
        dec_, zc_ = SD_.Decoder(), {}

        def _zone_r(f, r):
            # only routing-zone cells are read: LE / LAB configuration cells (osel, used, clocks) are the decoder's
            z = zc_.get((f, r))
            if z is None:
                for pp, st in sorted(LP_.PLANE_START.items(), key=lambda t: -t[1]):
                    if r >= st:
                        z = dec_.zone((f, r - st, pp))
                        break
                zc_[(f, r)] = z
            return z
        for h in json.load(open(a[a.index("--hops") + 1])):
            u_, v_ = h.split("->")
            labs_ = set()
            for w_ in (u_, v_):
                mm = NODE_.match(w_)
                if mm and mm[1] in ("C4", "C16"):
                    labs_ |= {(int(mm[2]) + dx, int(mm[3]) + dy) for dy in range(-farspan, farspan + 1) for dx in (-1, 0, 1)}
                elif mm and mm[1] in ("R4", "R24"):
                    labs_ |= {(int(mm[2]) + dx, int(mm[3]) + dy) for dx in range(-farspan, farspan + 1) for dy in (-1, 0, 1)}
            cells_ = set()
            for xy in labs_:
                if xy in anc:
                    f0_, l0_ = anc[xy]
                    cells_ |= {(f_, r_) for f_ in range(f0_ - 22, f0_ + 27) for r_ in range(l0_ - 68, l0_ + 4)}
            pv_ = CS.parse(v_)
            a0 = CS.vanchor(pv_[1], pv_[2], anc) if pv_ else None
            ax_, ay_ = (pv_[1], pv_[2]) if pv_ else (None, None)
            if not a0:                                   # v in the I/O row (C4 at Y0): the anchor of u's LAB
                pu_ = CS.parse(u_)
                a0 = CS.vanchor(pu_[1], pu_[2], anc) if pu_ else None
                ax_, ay_ = (pu_[1], pu_[2]) if pu_ else (None, None)
            mc = m_.bits(u_, v_) or []
            # --codes FILE (#59): check the solved class code of the switch's key (a classsolve accepted table, codes
            # relative to v's anchor) instead of the switch model's, e.g. for long-wire keys the model doesn't price
            ccode = None
            if "--codes" in a and pv_ and (pv_[1], pv_[2]) == (ax_, ay_):
                if "_codes" not in _BITS:
                    import muxanalyse as MA_
                    _BITS["_codes"] = (json.load(open(a[a.index("--codes") + 1])), MA_)
                tab_, MA_ = _BITS["_codes"]
                k_ = CS.key_of(u_, v_, anc, MA_)
                ccode = (tab_.get("|".join(map(str, k_))) or {}).get("code") if k_ else None
            # --pcodes FILE (benny, border probes 2026-12-30): {"u->v": [[frame, byte, plane], ...]} absolute predicted
            # codes (research/74 borders), tested in place of the model's / class code
            if "--pcodes" in a:
                if "_pcodes" not in _BITS:
                    _BITS["_pcodes"] = json.load(open(a[a.index("--pcodes") + 1]))
                pc_ = _BITS["_pcodes"].get(h)
                if pc_ and a0:
                    ccode = pcode_rel(pc_, a0)
                elif "--pcodes-only" in a:
                    ccode, mc = None, []
            if not (cells_ and a0 and (mc or ccode)):
                # Kepler on #74 (2026-12-26): said, not silently dropped: no long wire to read along (a neighbour link,
                # an LE -> line hop), no anchor, or no code to test
                far_na[h] = ("no long wire (C4 / C16 / R4 / R24) to read along" if not cells_ else
                             "no anchor" if not a0 else "no code to test")
                continue
            at[h] = (u_, v_, ax_, ay_)
            far[h] = sorted(c for c in cells_ - lutset if _zone_r(*c) == "routing")
            mcode[h] = ([list(c) for c in ccode] if ccode else
                        [[f - a0[0], i + LP_.PLANE_START[p] - a0[1]] for f, i, p in mc])
        if at and "--far-seeded" in a:
            # benny 2026-12-30: the far run's own control too (as --near's): the first switch again, one code cell
            # moved one row; it must come out "code cell not set"
            h0 = sorted(at)[0]
            at[h0 + "#seeded"] = at[h0]; far[h0 + "#seeded"] = far[h0]
            mcode[h0 + "#seeded"] = seeded_code(mcode[h0])
        prov = sorted(at)
        import limuxcells as LMC
        _LIM = {tuple(c) for c in json.load(open(LMC.ensure()))}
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
            if pack > 1:
                tasks.append((ks, u, v, None))
                continue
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
        for ci, v2 in enumerate(alts[:nctl]):
            s = seed * 10000 + ki * 10 + 5 + ci
            if pack > 1:
                tasks.append((ks, u, v2, v2))
                continue
            r2 = random.Random(s)
            ctx = P.plan(nets, r2)
            used = {n for _u, _v, p, _s, _d, _q in ctx for n in p}
            used_le = {z for _u, _v, _p, sl, dl, _q in ctx for z in (sl, dl)}
            r = P.net(u, v2, used, used_le, r2)
            if r:
                jobs.append((ks, [(u, v2) + tuple(r)] + ctx, s, v2))
    if pack > 1:
        # --pack K (2026-12-25, benny offline): up to K probe / control tasks share one build, each from another key and
        # source wire, in place of K of the random context nets; partners are shuffled so no two keys always share
        # builds (a cell of one would otherwise look like the other's)
        rnd.shuffle(tasks)
        pending, bi = tasks, 0
        while pending:
            group, rest, kin, srcs = [], [], set(), set()
            for t in pending:
                if len(group) < pack and t[0] not in kin and t[1] not in srcs:
                    group.append(t); kin.add(t[0]); srcs.add(t[1])
                else:
                    rest.append(t)
            s = seed * 10000 + 9000000 + bi
            r2 = random.Random(s)
            ctx = P.plan(max(0, nets - len(group)), r2)
            used = {n for _u, _v, p, _s, _d, _q in ctx for n in p}
            used_le = {z for _u, _v, _p, sl, dl, _q in ctx for z in (sl, dl)}
            nets_, entries = [], []
            for ks_, u_, vv, v2_ in group:
                r = P.net(u_, vv, used, used_le, r2)
                if r:
                    nets_.append((u_, vv) + tuple(r)); entries.append((ks_, v2_))
                    used |= set(r[0]); used_le |= {r[1], r[2]}
                else:
                    jobs.append((ks_, None, s, v2_))
            if entries:
                jobs.append((entries, nets_ + ctx, s, None))
            pending, bi = rest, bi + 1
    res = {ks: {"position": keyinfo[ks]["position"], "code": mcode[ks] if ks in mcode else acc[ks]["code"], "builds": 0,
                "honoured": 0, "no path": 0, "observations": [], "controls": [],
                **({"far cells": far[ks], "far set (builds)": [], "far set (controls)": []} if ks in far else {})}
           for ks in sample}

    _FARIX = {}                                          # per switch: far cells' (list, byte offsets, bits)

    # every read and write of res (and the _BITS cache) by the worker threads, and the partial dump, hold this lock:
    # the dump iterated res while workers added to it (r3-288 chunk06, 2026-12-28: "dictionary changed size during
    # iteration", a torn .partial). The builds themselves run outside it.
    res_lock = threading.Lock()

    def one(job):
        # a job serves one entry (ks, v2), or with --pack several (a list of (ks, v2)): one build, read per entry
        ks, plan, s, v2 = job
        entries = ks if isinstance(ks, list) else [(ks, v2)]
        if plan is None:
            with res_lock:
                for k_, _v in entries:
                    res[k_]["no path"] += 1
            return
        r = rcffuzz.build(plan, s)
        with res_lock:
            for k_, _v in entries:
                res[k_]["builds"] += 1
        if "error" in r:
            return
        spec = "-".join(f"{p_[3][0]}_{p_[3][1]}_{p_[3][2]}_{p_[4][0]}_{p_[4][1]}_{p_[4][2]}" for p_ in plan)
        nm = xdev.Job("c10_016", f"fz:{s}:{spec}", (10, 10, 0), "vidor").name
        rp = os.path.join(os.environ["C10LP_FUZZ"], nm + ".route.json")
        if not os.path.exists(rp):
            return
        rj = json.load(open(rp))
        with res_lock:
            for k_, v_ in entries:
                take(k_, v_, rj, rp, plan)

    def take(ks, v2, rj, rp, plan):
        e = res[ks]
        u, v, x, y = e["position"]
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
            # (r3-264: per-cell lookups and a copy of the 677,952-cell _LIM per build kept the main thread at ~92% of a
            # core; the far cells' byte / bit positions are now computed once per switch and read with numpy)
            import numpy as np_
            if ks not in _FARIX:
                fl_, ix_, bt_ = [], [], []
                for fc in e["far cells"]:
                    c_ = G.cell_of(*fc)
                    if c_:
                        fl_.append(list(fc)); ix_.append(32 + c_[0] * 255 + c_[1]); bt_.append(c_[2])
                _FARIX[ks] = (fl_, np_.array(ix_, dtype=np_.int64), np_.array(bt_, dtype=np_.uint8))
            fl_, ix_, bt_ = _FARIX[ks]
            buf_ = np_.frombuffer(rbf, dtype=np_.uint8)
            on_ = ((buf_[ix_] >> bt_) & 1).astype(bool) if len(ix_) else np_.zeros(0, dtype=bool)
            fs_ = [fl_[i] for i in np_.flatnonzero(on_)]
            if farspan:
                # subtract what this build's own routes (every net), LE input selects and LUTs account for
                import lutpos as LP2
                expl = set()                             # (with _LIM tested separately: never copied)
                for pth in rj.get("paths", {}).values():
                    ns = [x[0] for x in pth if isinstance(x, list) and x and isinstance(x[0], str)]
                    for hh in zip(ns, ns[1:]):
                        if hh not in _BITS:
                            try:
                                _BITS[hh] = {(f_, i_ + LP2.PLANE_START[p_]) for f_, i_, p_ in (m_.bits(*hh) or [])}
                            except Exception:            # noqa: BLE001
                                _BITS[hh] = set()
                            if not _BITS[hh] and "_codes" in _BITS:
                                # a routed hop the model doesn't price (long wires): its solved class code, if any
                                # (r3-165: the next hop off a long wire looked like a missing far cell)
                                tab_, MA_ = _BITS["_codes"]
                                k_ = CS.key_of(hh[0], hh[1], anc, MA_)
                                e_ = tab_.get("|".join(map(str, k_))) if k_ else None
                                pv2 = CS.parse(hh[1])
                                a2 = CS.vanchor(pv2[1], pv2[2], anc) if (e_ and pv2) else None
                                if a2:
                                    _BITS[hh] = {(a2[0] + c_[0], a2[1] + c_[1]) for c_ in e_["code"]}
                        expl |= _BITS[hh]
                expl |= {tuple(c) for c in code}         # the code under test explains its own cells (--codes)
                fs_ = [c for c in fs_ if tuple(c) not in expl and tuple(c) not in _LIM]
            e["far set (controls)" if v2 else "far set (builds)"].append(fs_)
        if v2:
            e["controls"].append(sorted(on))
            return
        e["honoured"] += 1
        e["observations"].append(sorted(on))

    if "--from-partial" in a:
        # r3-264 (2026-12-23): verdicts from a stopped run's saved observations (DST.partial), no builds; the same
        # arguments as the run (planning is repeated only to rebuild its bookkeeping); keys without builds read as
        # "not measured"
        res = json.load(open(a[a.index("--from-partial") + 1]))
        jobs = []
    with ThreadPoolExecutor(workers) as ex:
        # the raw observations are saved as they come (DST.partial, every 25 builds), so a stopped run keeps them
        # (2026-12-19); the verdicts below are computed at the end
        for n_, _ in enumerate(ex.map(one, [j for j in jobs]), 1):
            if n_ % 25 == 0:
                pp = (a[a.index("--out") + 1] if "--out" in a else os.path.join(OUT, "tiersample.json")) + ".partial"
                with res_lock:                           # whole or not at all: written aside, then renamed
                    json.dump(res, open(pp + ".tmp", "w"), default=list)
                os.replace(pp + ".tmp", pp)
    # far-span background (#60): cells set in at least half of all honoured builds of the run, across switches, are the
    # fuzz designs' own (set whatever is routed); a switch without control builds would otherwise keep them all
    bgfar = set()
    if farspan:
        cnt_, nb_ = collections.Counter(), 0
        for e in res.values():
            for x in e.get("far set (builds)", []):
                cnt_.update(map(tuple, x)); nb_ += 1
        bgfar = {c for c, k in cnt_.items() if k >= 0.5 * max(nb_, 1)} if nb_ >= 8 else set()
    # probe-template background, per cell (Kepler on #71, 2026-12-23): a cell set in >= 95% of the run's builds that
    # READ it (honoured and controls, every switch whose window holds it; >= 8 such builds) is the template's, not a
    # switch's: e.g. the whole frame +10 column next to a LAB, and frames 487 / 1592 / 1593 in the far reading.  Each
    # switch reads its own window, so the run-wide count above (>= 50% of all builds) misses them.
    R_ = CS.ROW
    rdn, stn = collections.Counter(), collections.Counter()
    for e in res.values():
        if not e.get("position") or not e.get("code"):
            continue
        a0_ = CS.vanchor(e["position"][2], e["position"][3], anc)
        if not a0_:
            continue
        sets_ = e["observations"] + e["controls"]
        if not sets_:
            continue
        cf = [c[0] for c in e["code"]]
        cr = [c[1] for c in e["code"]]
        for df in range(min(cf) - 3, max(cf) + 4):
            for dr in range(min(cr) - 8, max(cr) + 9):
                rdn[(a0_[0] + df) * R_ + a0_[1] + dr] += len(sets_)
        for o in sets_:
            stn.update((a0_[0] + c[0]) * R_ + a0_[1] + c[1] for c in o)
    bgnear = {c for c, k in stn.items() if rdn[c] >= 8 and k >= 0.95 * rdn[c]}
    if farspan:
        rdf, stf = collections.Counter(), collections.Counter()
        for e in res.values():
            sets_ = e.get("far set (builds)", []) + e.get("far set (controls)", [])
            if not sets_ or not isinstance(e.get("far cells"), list):
                continue
            rdf.update({fc[0] * R_ + fc[1]: len(sets_) for fc in e["far cells"]})
            for x in sets_:
                stf.update(c[0] * R_ + c[1] for c in x)
        bgfar |= {divmod(c, R_) for c, k in stf.items() if rdf[c] >= 8 and k >= 0.95 * rdf[c]}
    verdicts = {}
    for ks, e in res.items():
        obs = [set(map(tuple, o)) for o in e["observations"]]
        code = {tuple(c) for c in e["code"]}
        a0_ = CS.vanchor(e["position"][2], e["position"][3], anc) if e.get("position") else None
        if a0_ and obs:                                  # the template background out of the near window
            bgrel = {(c // R_ - a0_[0], c % R_ - a0_[1]) for c in bgnear}
            obs = [o - (bgrel - code) for o in obs]
        # Kepler on #63 (2026-12-19): no "confirmed", "possible extra cell" or "lacks" from fewer than MIN_HONOURED builds
        v_, ex_ = code_verdict(obs, code, e["controls"], MIN_HONOURED)
        if ex_ is not None:
            e["extra"] = ex_
        if "far cells" in e and len(obs) >= MIN_HONOURED:
            fb = [set(map(tuple, x)) for x in e["far set (builds)"]]
            # background cells (set in most builds, with the hop or without) are removed first, as they are from the stored
            # sets below (Kepler on #69, 2026-12-22: with them in, cells common to every build were only background, and
            # the verdict read "u's, not the hop's" where the stored data shows no common far cell at all)
            always = (set.intersection(*fb) if fb else set()) - bgfar
            # Kepler on #78 (2026-12-25): refuted only if in every control (>= 2), "some controls" is undecided, fewer than
            # two controls is not measured (lib/farrule.py; before: refuted if in any control)
            import farrule
            fcl = [set(map(tuple, x)) for x in e["far set (controls)"]]
            e["far verdict"] = farrule.verdict(fb, fcl, bgfar)
            # (Kepler on #60: "confirmed" must mean complete, not only "the code's own cells are set")
            if v_ == "confirmed" and farrule.blocks_confirmation(e["far verdict"]):
                v_ = farrule.blocks_confirmation(e["far verdict"])
        e["verdict"] = v_
        verdicts[v_] = verdicts.get(v_, 0) + 1
    n = (verdicts.get("confirmed", 0) + verdicts.get("code cell not set", 0) + verdicts.get("possible extra cell", 0)
         + verdicts.get("code lacks a far cell", 0) + verdicts.get("far flag (to replicate)", 0))
    k = verdicts.get("code cell not set", 0) + verdicts.get("possible extra cell", 0) + verdicts.get("code lacks a far cell", 0)
    k += verdicts.get("far flag (to replicate)", 0)      # (lib/farrule.py FLAG: the main verdict of a far flag since 2026-12-29)
    dst = a[a.index("--out") + 1] if "--out" in a else os.path.join(OUT, "tiersample.json")
    if farspan:                                          # (the read lists are ~35,000 cells per switch: keep the count)
        for e in res.values():
            if isinstance(e.get("far cells"), list):
                e["far cells"] = len(e["far cells"])
            # and the background (~1,000 cells a build) left out of the stored sets: the verdicts above already used it
            for k_ in ("far set (builds)", "far set (controls)"):
                if k_ in e:
                    e[k_] = [[c for c in x if tuple(c) not in bgfar] for x in e[k_]]
            e["far background cells"] = len(bgfar)
    if no_code:
        res["_no_code"] = no_code
    if far_na:
        res["_far_side_not_applicable"] = far_na
        print(f"far side not applicable (not measured): {len(far_na)} of the --hops switches, e.g. "
              f"{next(iter(far_na.items()))}")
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
