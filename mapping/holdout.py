#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Goal D acceptance test for solved class codes (external review 2026-12-11, D1 / D2): held-out builds and known errors.

The solver (mapping/classsolve.py) never sees the held-out builds (about 10%, classsolve.held_out: a stable hash of
the build name).  For each held-out build (Quartus corpus and fuzz builds alike, its own bitstream the ground truth) and
each hop u -> v Quartus routed whose class key has a solved code:
  - extra:   a cell of the code that the build doesn't set (the code has a cell that isn't the switch's);
  - missing: a cell the build sets in v's mux that the code doesn't have (the code lacks one of the switch's cells);
    v's mux is the union of every solved code into v's key family (same v kind / index / class): only one input
    drives v, so any of those cells set in the build must come from the routed hop.
Known errors: every switch Quartus corrected in a cross-check (hopfix.json, with cells) whose key is solved: the solved
code must be Quartus's corrected one.
A key with any extra / missing / known-error failure is rejected; the passing keys are written to
out/classsolve_accepted_coordinator.json (HOLDOUT_OUT: another name, e.g. on the worker);
mapping/mergesolved.py merges the machines' tables into out/measured_classsolve_accepted.json, the only solved codes
certify may use (with C10LP_GOALD=1).

  holdout.py [--max-builds N]
"""
from __future__ import annotations

import collections
import json
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping")]
OUT = os.path.join(HERE, "out")


_SCAN = None


def _scan(bs):
    return _SCAN(bs)


def main() -> int:
    import classsolve as CS
    import muxanalyse as MA
    import numpy as np
    a = sys.argv[1:]
    maxb = int(a[a.index("--max-builds") + 1]) if "--max-builds" in a else 10 ** 9
    CS._IX = CS._load()
    ix, anc = CS._IX["ix"], CS._IX["anc"]
    sol = json.load(open(os.path.join(OUT, "measured_classsolve.json")))
    code = {k: {c[0] * CS.ROW + c[1] + CS.ROW // 2 for c in e["code"]} for k, e in sol.items()}
    # v's mux: every solved code into the same (v kind, v index, class)
    fam = collections.defaultdict(set)
    bycode = collections.defaultdict(dict)               # (v kind, index, class) -> {frozenset(code): key}
    for k, cs in code.items():
        f_ = k.split("|")
        if len(cs) <= 4:
            bycode[(f_[4], f_[5], f_[6])][frozenset(cs)] = k
    for k, cs in code.items():
        f = k.split("|")
        if len(cs) <= 4:                                 # (classsolve refuses larger codes; older tables may hold them)
            fam[(f[4], f[5], f[6])] |= cs
    held = [b for b, n in enumerate(ix["names"]) if CS.held_out(n) and CS.from_source(n)][:maxb]
    # two halves (review: the held-out set selects the keys, so it can't also give their error rate): keys are accepted
    # on the selection half; the evaluation half, untouched by any choice, counts the accepted keys' failures
    import zlib
    # (sha256, not crc32: CRC is linear, so crc32("half|" + name) % 2 is fixed by crc32(name)'s low bits, which
    # held_out had already fixed for fuzz builds: every held-out fuzz build fell into one half, 2026-12-11)
    import hashlib
    half = lambda n: "eval" if hashlib.sha256(("half|" + n).encode()).digest()[0] % 2 else "select"
    tested, fail = collections.Counter(), collections.defaultdict(collections.Counter)
    tpos = collections.defaultdict(set)
    etested, efail = collections.Counter(), collections.defaultdict(collections.Counter)
    where = collections.defaultdict(list)                # key -> failing uses (build, v, missing / extra cells)
    contra = collections.defaultdict(list)               # key -> uses where another input routed left exactly its code
    inconcl = collections.Counter()                      # key -> "missing" uses next to an R24 / C16 hop (unattributable)
    import json as _j
    import re as _re
    _XY = _re.compile(r"_X(\d+)_Y(\d+)_")
    dirs = [os.path.join(OUT, "fuzz_corpus"), os.environ.get("C10LP_CORPUS", os.path.expanduser("~/.cache/c10lp-corpus"))]

    def long_near(name, v):
        """An R24 or C16 hop into a located node within one LAB of v (their codes aren't solved: a cell they own can't be
        attributed; external review, PR #1)."""
        for d_ in dirs:
            f_ = os.path.join(d_, name)
            if os.path.exists(f_):
                r_ = _j.load(open(f_))
                break
        else:
            return False
        pv_ = CS.parse(v)
        for path in r_.get("paths", {}).values():
            ns = [n[0] for n in path if isinstance(n, list) and n and isinstance(n[0], str)]
            for a_, b_ in zip(ns, ns[1:]):
                if a_.startswith(("R24_", "C16_")):
                    m_ = _XY.search(b_)
                    if m_ and abs(int(m_[1]) - pv_[1]) <= 1 and abs(int(m_[2]) - pv_[2]) <= 1:
                        return True
        return False
    def scan(bs):
        """The held-out uses of builds bs (a chunk; the chunks run in parallel and merge in order: same result)."""
        tested, fail, tpos = collections.Counter(), collections.defaultdict(collections.Counter), collections.defaultdict(set)
        etested, efail = collections.Counter(), collections.defaultdict(collections.Counter)
        where, contra, inconcl = collections.defaultdict(list), collections.defaultdict(list), collections.Counter()
        for b in bs:
            ev = half(ix["names"][b]) == "eval"
            T, Fl = (etested, efail) if ev else (tested, fail)
            for u, v in ix["hops"][b]:
                k = CS.key_of(u, v, anc, MA)
                ks = "|".join(map(str, k)) if k else None
                if ks not in code:
                    continue
                pv = CS.parse(v)
                f0, l0 = CS.vanchor(pv[1], pv[2], anc)    # a LAB's anchor, or the grid's where there is none
                c = ix["cells"][b]
                have = set()
                for cc in code[ks] | fam[(k[4], str(k[5]), k[6])]:
                    fr, row = cc // CS.ROW, cc % CS.ROW - CS.ROW // 2
                    t = (f0 + fr) * CS.ROW + (l0 + row)
                    i = np.searchsorted(c, t)
                    if i < len(c) and c[i] == t:
                        have.add(cc)
                T[ks] += 1
                if not ev:
                    tpos[ks].add(v)
                if code[ks] - have:
                    Fl[ks]["extra"] += 1
                    where[ks].append((ix["names"][b], v, "extra", sorted(code[ks] - have)))
                # family cells set in the build but not in this code: a missing cell (unless v isn't this mux's only user:
                # the family is per v, and only one hop drives v)
                # the mux state Quartus left is exactly another input's code: one of the two codes is wrong (both out)
                other = bycode[(k[4], str(k[5]), k[6])].get(frozenset(have))
                if other and other != ks:
                    contra[other].append((ix["names"][b], v, ks))
                    contra[ks].append((ix["names"][b], v, other))
                if (have - code[ks]) & fam[(k[4], str(k[5]), k[6])]:
                    if long_near(ix["names"][b], v):
                        inconcl[ks] += 1                      # unattributable: neither a failure nor a pass
                        T[ks] -= 1
                        continue
                    Fl[ks]["missing"] += 1
                    where[ks].append((ix["names"][b], v, "missing", sorted((have - code[ks]) & fam[(k[4], str(k[5]), k[6])])))
        return tested, fail, tpos, etested, efail, where, contra, inconcl

    jobs = int(a[a.index("--jobs") + 1]) if "--jobs" in a else 1
    chunks = [held[i_:i_ + 256] for i_ in range(0, len(held), 256)]
    global _SCAN
    _SCAN = scan
    import multiprocessing as mp
    if jobs > 1:
        import gc
        gc.collect()
        gc.freeze()                                       # (forked workers share the tables: see classsolve.solve)
        with mp.get_context("fork").Pool(jobs) as pool:
            parts = pool.map(_scan, chunks, chunksize=1)
    else:
        parts = [scan(c) for c in chunks]
    for t_, f_, p_, et_, ef_, w_, c_, i_ in parts:        # merged in build order: Counter.update keeps zero counts
        tested.update(t_); etested.update(et_); inconcl.update(i_)
        for k_, c2 in f_.items():
            fail[k_].update(c2)
        for k_, c2 in ef_.items():
            efail[k_].update(c2)
        for k_, s2 in p_.items():
            tpos[k_] |= s2
        for k_, l2 in w_.items():
            where[k_] += l2
        for k_, l2 in c_.items():
            contra[k_] += l2
    # known errors: hopfix corrections with cells
    hf = json.load(open(os.path.join(OUT, "hopfix.json")))
    known = collections.Counter()
    blind = None
    import switchmodel as S
    import certify
    st = certify.Strict.__new__(certify.Strict)          # only its rel() and anchors
    st.anc, st.lutpos = anc, __import__("lutpos")
    for h, e in hf.items():
        if not isinstance(e, dict) or not e.get("cells"):
            continue
        u, v = h.split("->")
        k = CS.key_of(u, v, anc, MA)
        ks = "|".join(map(str, k)) if k else None
        if ks not in code:
            # not covered: the replay can't test it (outside the solver's switch kinds, next to the hole, or no solved
            # code); this list is the remaining exposure (review: report, don't count as a pass)
            pu_, pv_ = CS.parse(u), CS.parse(v)
            why = ("switch kind outside the solver" if not (pu_ and pv_ and pu_[0] in CS.KINDS and pv_[0] in CS.KINDS)
                   else "no LAB at the target (the hole, an edge)" if not k else "key not solved")
            known["not covered: " + why] += 1
            continue
        pv = CS.parse(v)
        want = {r[0] * CS.ROW + r[1] + CS.ROW // 2 for r in st.rel([tuple(c) for c in e["cells"]], (pv[1], pv[2]))}
        if want == code[ks]:
            known["solver reproduces Quartus's correction"] += 1
        else:
            known["solver differs from Quartus's correction"] += 1
            fail[ks]["known error"] += 1
        # blind (review): re-solve with the search window placed by a model that has no hopfix corrections, so the
        # window can't have been put where the correction is; the code must still be Quartus's
        if blind is None:
            blind = S.Model()
            blind._fix, blind._r4c = {}, {}
        seen_m = CS._IX["m"]
        CS._IX["m"] = blind
        try:
            _k, rec, _why = CS.solve_key(k)
        finally:
            CS._IX["m"] = seen_m
        bc = {c[0] * CS.ROW + c[1] + CS.ROW // 2 for c in rec["code"]} if rec else None
        known["blind: reproduces Quartus's correction" if bc == want else
              "blind: not solved" if bc is None else "blind: differs from Quartus's correction"] += 1
        if bc is not None and bc != want:
            fail[ks]["known error (blind)"] += 1
    # accepted: tested on the selection half at least 3 times at 2 or more positions, never failing there
    acc = {}
    for k in sol:
        # (#51: a key with 1-2 switches on the die needs every one of them tested instead of 2 positions)
        few = sol[k].get("die_positions")
        if tested[k] >= 3 and (set(few) <= tpos[k] if few else len(tpos[k]) >= 2) and not fail.get(k) and not contra.get(k) and not inconcl.get(k):
            # (a key with an unattributable "missing" use stays out until those cells have an owner: review, PR #1)
            acc[k] = dict(sol[k], heldout_uses=tested[k], heldout_positions=len(tpos[k]))
    # the residual error rate: accepted keys' failures on the evaluation half
    ev_t = [k for k in acc if etested[k]]
    ev_f = [k for k in ev_t if efail.get(k)]
    byuse = collections.Counter()
    for k in ev_t:
        n = etested[k]
        byuse[("1" if n == 1 else "2" if n == 2 else "3-5" if n <= 5 else "6+", bool(efail.get(k)))] += 1
    json.dump(acc, open(os.path.join(OUT, os.environ.get("HOLDOUT_OUT", "classsolve_accepted_coordinator.json")), "w"), separators=(",", ":"))
    why = collections.Counter(w for k in fail for w in fail[k])
    print(f"held-out builds {len(held)}; solved keys {len(sol)}, tested on held-out builds {len(tested)} "
          f"({sum(tested.values())} uses); failing keys {len(fail)} {dict(why)}; known errors {dict(known)}; "
          f"accepted {len(acc)} -> out/{os.environ.get('HOLDOUT_OUT', 'classsolve_accepted_coordinator.json')}")
    dec = lambda cs: [[c // CS.ROW, c % CS.ROW - CS.ROW // 2] for c in cs]
    json.dump({"eval_failures": {k: {"why": dict(efail[k]), "uses": etested[k], "code": sol[k]["code"],
                                     "positions": sol[k].get("positions"),
                                     "where": [(n_, v_, w_, dec(cs_)) for n_, v_, w_, cs_ in where[k]]} for k in ev_f},
               "select_failures": {k: dict(v) for k, v in fail.items()},
               "contradicted (a routed input left exactly this code)": {k: v[:5] for k, v in contra.items()},
               "inconclusive missing uses (R24 / C16 hop near v)": dict(inconcl)},
              open(os.path.join(OUT, os.environ.get("HOLDOUT_REPORT", "holdout_report_coordinator.json")), "w"), indent=0)
    # per use (Kepler / external review): a key's code can be right in most contexts and incomplete in some, so the
    # failure rate per use, and the chance that a design with N solved hops meets one, is the figure for a design
    ev_uses = sum(etested[k] for k in ev_t)
    ev_fail_uses = sum(len(where[k]) for k in ev_f)
    pu_ = ev_fail_uses / max(ev_uses, 1)
    print(f"per use (evaluation half): {ev_fail_uses} failing of {ev_uses} uses of accepted keys ({100 * pu_:.3f}%); "
          f"chance a design with N solved hops has one: " +
          ", ".join(f"N={n}: {100 * (1 - (1 - pu_) ** n):.1f}%" for n in (10, 50, 200)))
    print(f"contradicted keys (another routed input left exactly their code): {len(contra)}; inconclusive 'missing' uses "
          f"next to an R24 / C16 hop: {sum(inconcl.values())} ({len(inconcl)} keys)")
    print(f"residual (evaluation half): {len(ev_f)} of {len(ev_t)} accepted keys met there failed "
          f"({100 * len(ev_f) / max(len(ev_t), 1):.2f}%) {dict(collections.Counter(w for k in ev_f for w in efail[k]))}; "
          f"by uses there {dict(sorted(byuse.items()))}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
