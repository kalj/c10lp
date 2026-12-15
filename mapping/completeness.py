#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Issue #47: a completeness check for solved class codes, from Quartus's own corpus, with no decoder and no background
subtraction (Kepler's point 3).

For a class key (out/measured_classsolve_accepted.json or held), over the corpus builds (C10LP_SOLVE_SOURCE=corpus):
  uses     = builds routing an instance u -> v of the key
  without  = builds routing nothing into any line of v's LAB (sampled per position)
and, in classsolve's window around v's anchor, every cell outside the key's code that is set in >= 95% of the uses and in
<= 5% of the without builds at the same positions.  Such a cell is set when the hop is used and not otherwise: a cell the
code lacks (or a cell of something every use also routes; the report says which instances and how often).

  completeness.py KEY [KEY ...] [--min-uses N]          -> report on stdout and out/completeness.json
  completeness.py --group REGEX [--limit N]             (every accepted or held key matching REGEX)
  completeness.py --few [--limit N] [--jobs J]          (keys solved under #51's rule: 1-2 switches on the die)
"""
from __future__ import annotations

import collections
import json
import os
import random
import re
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping")]
OUT = os.path.join(HERE, "out")


_CHECK = None


def _check(k):
    return _CHECK(k)


def main() -> int:
    import classsolve as CS
    import lutpos
    a = sys.argv[1:]
    opt = lambda k, d: a[a.index(k) + 1] if k in a else d
    acc = json.load(open(os.path.join(OUT, "measured_classsolve_accepted.json")))
    held = json.load(open(os.path.join(OUT, "reject_manual.json")))["fails"]
    solved = {}
    for f in ("measured_classsolve.json", "classsolve_worker.json"):
        p = os.path.join(OUT, f)
        if os.path.exists(p):
            for k, e in json.load(open(p)).items():
                if isinstance(e, dict) and e.get("code"):
                    solved.setdefault(k, e["code"])
    code_of = lambda k: (acc.get(k) or {}).get("code") or solved.get(k)
    if "--group" in a:
        rx = re.compile(opt("--group", ""))
        keys = sorted(k for k in set(acc) | set(held) if rx.search(k))[:int(opt("--limit", "100000"))]
    elif "--few" in a:                                   # keys solved under #51's rule (1-2 switches on the die)
        keys = []
        for f in ("measured_classsolve.json", "classsolve_worker.json"):
            p = os.path.join(OUT, f)
            if os.path.exists(p):
                keys += [k for k, e in json.load(open(p)).items() if isinstance(e, dict) and e.get("die_positions")]
        keys = sorted(set(keys))[:int(opt("--limit", "1000000"))]
    else:
        keys = [x for x in a if not x.startswith("--") and "|" in x]
    CS._IX = CS._load()
    ix = CS._IX["ix"]
    lab_of = lambda v: (CS.parse(v)[1], CS.parse(v)[2])
    into_lab = collections.defaultdict(set)              # (x, y) -> builds routing anything into a line of that LAB
    for b, vs in enumerate(ix["intos"]):
        for v in vs:
            if v.startswith("LOCAL_INTERCONNECT"):
                into_lab[lab_of(v)].add(b)
    nb = len(ix["names"])
    minu = int(opt("--min-uses", "8"))

    def check(k):
        import zlib
        rnd = random.Random(zlib.crc32(k.encode()))      # per key (parallel runs give the same result)
        res = {}
        code = code_of(k)
        if not code:
            return k, {"verdict": "no code"}
        ks = tuple(int(x) if re.fullmatch(r"-?\d+", x) else x for x in k.split("|"))
        uses = CS._IX["keyed"].get(ks, [])
        if len(uses) < minu:
            return k, {"verdict": f"{len(uses)} uses (< {minu})"}
        # the window around the code's own cells (the positive control found the fixed window around v's anchor blind to
        # codes far from it: LE_BUFFER -> C4 codes at relative row ~258)
        win = ((min(f for f, _r in code) - 12, max(f for f, _r in code) + 12),
               (min(r for _f, r in code) - 80, max(r for _f, r in code) + 80))
        cu = collections.Counter()
        for b, v in uses:
            cu.update(CS.rel_window(b, v, win))
        cw, nw = collections.Counter(), 0
        for v in sorted({v for _b, v in uses}):
            busy = into_lab[lab_of(v)]
            free = [b for b in rnd.sample(range(nb), min(nb, 600)) if b not in busy][:150]
            for b in free:
                cw.update(CS.rel_window(b, v, win))
            nw += len(free)
        mine = {(f * CS.ROW + r + CS.ROW // 2) for f, r in code}
        cand = sorted(c for c, n in cu.items() if c not in mine and n >= 0.95 * len(uses) and cw[c] <= 0.05 * max(nw, 1))
        # positive control (Kepler on #47): one code cell dropped on purpose must come back as a candidate, else a
        # "no such cell" here says nothing
        control = None
        if mine:                                         # (a 1-cell code too: is its own cell found by this reading?)
            c0 = sorted(mine)[0]
            control = bool(cu[c0] >= 0.95 * len(uses) and cw[c0] <= 0.05 * max(nw, 1))
        rel = lambda c: [c // CS.ROW, c % CS.ROW - CS.ROW // 2]
        # per position too (#47: rd89007's cell is set at X3Y6 only; pooled over the class's positions it was diluted)
        bypos = collections.defaultdict(list)
        for b, v in uses:
            bypos[lab_of(v)].append((b, v))
        per = {}
        for pos, us in sorted(bypos.items()):
            if len(us) < minu:
                continue
            cp = collections.Counter()
            for b, v in us:
                cp.update(CS.rel_window(b, v, win))
            v0 = us[0][1]
            busy = into_lab[pos]
            free = [b for b in rnd.sample(range(nb), min(nb, 900)) if b not in busy][:300]
            cwp = collections.Counter()
            for b in free:
                cwp.update(CS.rel_window(b, v0, win))
            cc = sorted(c for c, n in cp.items() if c not in mine and n >= 0.95 * len(us) and cwp[c] <= 0.05 * max(len(free), 1))
            if cc:
                per[f"X{pos[0]}Y{pos[1]}"] = [[*rel(c), cp[c], len(us), cwp[c], len(free)] for c in cc]
        # a candidate is explained when it is a model cell of another hop routed in >= 95% of the uses (co-routing in a
        # sparse key's uses, as the 10 goal-C hops on #47 turned out); what remains is unexplained
        def owners_ok(c_rel, us):
            fr_, rr_ = c_rel[0], c_rel[1]
            n_ok = collections.Counter()
            for b_, v_ in us:
                pv_ = CS.parse(v_)
                f0_, l0_ = CS.vanchor(pv_[1], pv_[2], CS._IX["anc"])
                cell = (f0_ + fr_, l0_ + rr_)
                for a_, w_ in ix["hops"][b_]:
                    try:
                        bb = CS._IX["m"].bits(a_, w_)
                    except Exception:                    # noqa: BLE001
                        bb = None
                    if bb and any((f, i + lutpos.PLANE_START[p_]) == cell for f, i, p_ in bb):
                        n_ok[f"{a_}->{w_}"] += 1
            best = n_ok.most_common(1)
            return best[0] if best and best[0][1] >= 0.95 * len(us) else None
        # the solver's own subtractions (classsolve.solve_key): the source LE's configuration (le_config: output and
        # second-path selects, used / feedback, its LUT; written by the assembler whenever the LE drives a route) and
        # the destination LAB's LUT cells. A candidate counts as such only when it is one at every position of the key
        # (r3-138: 4,228 of 4,294 "possibly incomplete" #51 keys were LE-driven with exactly one such cell)
        subtr = None
        for v_ in sorted({v for _b, v in uses}):
            try:
                s_ = set(CS.le_config(ks, v_)) | set(CS.lut_of_v_lab(v_))
            except Exception:                            # noqa: BLE001
                s_ = set()
            subtr = s_ if subtr is None else subtr & s_
        subtr = subtr or set()
        unexplained, by_le = [], []
        for c in cand:
            if c in subtr:
                by_le.append(rel(c))
            elif owners_ok(rel(c), uses) is None:
                unexplained.append(rel(c))
        res[k] = {"uses": len(uses), "without": nw, "code": code,
                  "unexplained (no hop routed in >= 95% of the uses owns it)": unexplained,
                  "cells set with the hop, not without (outside the code)": [[*rel(c), cu[c], cw[c]] for c in cand],
                  "per position [rel frame, rel row, set with, uses, set without, without]": per,
                  "positive control (a dropped code cell found)": control,
                  "explained as the source LE's or the destination LUTs' configuration": by_le,
                  "verdict": ("possibly incomplete" if unexplained else
                              ("candidates explained by LE configuration" if by_le and control else
                               "candidates explained by LE configuration, but the control failed or couldn't run") if by_le else
                              "candidates all explained by co-routed hops" if cand else
                              "no such cell" if control else "no such cell, but the control failed or couldn't run")}
        return k, res[k]

    global _CHECK
    _CHECK = check
    jobs = int(opt("--jobs", "1"))
    if jobs > 1:
        import gc
        import multiprocessing as mp
        gc.collect()
        gc.freeze()
        out = []
        with mp.get_context("fork").Pool(jobs) as pool:
            for r in pool.imap(_check, keys, chunksize=16):      # (in order: same result as map)
                out.append(r)
                if len(out) % 500 == 0:
                    print(f"  {len(out)}/{len(keys)} keys", flush=True)
    else:
        out = [check(k) for k in keys]
    res = dict(out)
    for k, e in out if len(out) <= 200 else []:
        print(f"{k}: {e.get('uses')} uses, {e.get('without')} without; {e['verdict']}", flush=True)
    json.dump(res, open(os.path.join(OUT, "completeness.json"), "w"), indent=1, sort_keys=True)
    c = collections.Counter(e["verdict"] for e in res.values())
    print(dict(c))
    return 0


if __name__ == "__main__":
    sys.exit(main())
