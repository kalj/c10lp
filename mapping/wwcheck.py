#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Goal D: the whole-window check of accepted solved class codes on Quartus's own bitstreams (external review, PR #1).

mapping/holdout.py tests a solved code against the cells of its own mux family.  This check is wider: the strict
decoder (flow/sdecode.py, with C10LP_GOALD=1: its own cache, out/strict_switches_goald.json) decodes a Quartus corpus
build, and for each hop u -> v Quartus routed whose class key is accepted (out/measured_classsolve_accepted.json), every
set or cleared cell in a box around the switch's mux (the model's cells, +-2 frames, +-6 rows) must be explained by the decoded
configuration.  A cell left unexplained there is either one this switch's code lacks or one of a neighbouring switch the
tables don't know; a use counts as a failure only when every routed hop into a LAB within one column / row of v is in the
decoder's tables, of any kind (I/O, C16 / R24, block inputs; else: inconclusive).

Independence: benny's codes were solved from fuzz builds only, so every corpus build is unseen by them; a key the
coordinator accepted is tested on held-out corpus builds only (classsolve.held_out).

  C10LP_GOALD=1 wwcheck.py [--builds N] [--jobs J]      -> out/wwcheck_report.json
  wwcheck.py --goalc [--builds N] [--jobs J]            -> out/wwcheck_goalc_report.json

--goalc (issue #7): the same check of goal C's class codes (measured_class.json: line selects / neighbour links;
measured_drv_class.json: drivers), with the goal-C decoder (no C10LP_GOALD).  Those codes come from forced probe builds
(muxenum), never from the Quartus corpus, so every corpus build is unseen by them.  Unlike the class acceptance
(muxanalyse / drvanalyse, which write off a superset as a stray pair), this check fails a code whose true code has an
extra cell: the extra cell is set and unexplained in the box.
"""
from __future__ import annotations

import collections
import glob
import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping")]
OUT = os.path.join(HERE, "out")
CORPUS = os.environ.get("C10LP_CORPUS", os.path.expanduser("~/.cache/c10lp-corpus"))
# the box around the switch's mux; C10LP_WW_BOX=F,R widens it (issue #47: a cell shared by a group of C4 -> line hops sat
# 5 frames / 8-9 rows from the mux cells, outside the default box, and the solved code lacking it passed)
BOX_F, BOX_R = (int(x) for x in os.environ.get("C10LP_WW_BOX", "2,6").split(","))
GOALC = "--goalc" in sys.argv
REPORT = os.environ.get("C10LP_WW_REPORT") or ("wwcheck_goalc_report.json" if GOALC else "wwcheck_report.json")
import re  # noqa: E402
XY = re.compile(r"_X(\d+)_Y(\d+)")


def _chunk(rps):
    import classsolve as CS
    import lutpos
    import muxanalyse as MA
    import sdecode
    import switchmodel as S
    CS._init()
    dec = sdecode.Decoder()                              # one per chunk: add_labs grows with every LAB decoded
    m = S.Model()
    acc = {} if GOALC else json.load(open(os.path.join(OUT, "measured_classsolve_accepted.json")))
    if GOALC:
        import certify
        st = certify.Strict(m)
    anc = dec.anc
    res = []
    for rp in rps:
        one = CS._one(rp)
        if not one:
            res.append((os.path.basename(rp), None, "unreadable", None))
            continue
        name, _cells, hops, _intos = one
        # every routed edge with a located end (any kind: I/O, C16 / R24, block inputs), for the neighbour test
        route = json.load(open(rp))
        edges = []
        for path in route.get("paths", {}).values():
            ns = [n[0] for n in path if isinstance(n, list) and n and isinstance(n[0], str)]
            edges += list(zip(ns, ns[1:]))
        loc = lambda n: tuple(map(int, XY.search(n).groups())) if XY.search(n) else None
        rbf = open(rp[:-len(".route.json")] + ".rbf", "rb").read()
        held = CS.held_out(name)
        try:
            d = dec.decode(rbf)
        except Exception as e:                           # noqa: BLE001
            res.append((name, None, "decode error", repr(e)[:200]))
            continue
        setc = dec.cells(rbf)
        # unexplained cells, set or cleared (review, PR #1: a route that must clear a default cell would otherwise pass;
        # in 1,000 corpus builds every cleared cell in a LAB region was the empty design's own driver, zero_own_bits)
        unk = {(f, i + lutpos.PLANE_START[p]) for c in d["unknown"] if isinstance(c, tuple) and len(c) == 3
               and isinstance(c[0], int) for f, i, p in [c]}
        chosen = set(d["switches"])
        known = set(dec.sw)
        for u, v in hops:
            if GOALC:
                ck, alab, table = st.class_key(u, v)
                if not ck or table not in (st.cls, st.dcls) or st.status(u, v) != "measured for its class":
                    continue
                ks = ("class|" if table is st.cls else "drv|") + ck
            else:
                k = CS.key_of(u, v, anc, MA)
                ks = "|".join(map(str, k)) if k else None
                alab = None
                e = acc.get(ks)
                if not e:
                    continue
                by = e.get("accepted_by", [])
                if "worker" not in by and not held:      # coordinator-only key: held-out corpus builds only
                    continue
            try:
                mc = m.bits(u, v)
            except Exception:                            # noqa: BLE001
                mc = None
            if not mc:
                res.append((name, ks, "no model cells", None))
                continue
            fs = [f for f, _i, _p in mc]
            rs = [i + lutpos.PLANE_START[p] for _f, i, p in mc]
            box = [c for c in unk if min(fs) - BOX_F <= c[0] <= max(fs) + BOX_F and min(rs) - BOX_R <= c[1] <= max(rs) + BOX_R]
            if (u, v) not in known:
                res.append((name, ks, "not in the decoder's tables", None))
                continue
            if (u, v) not in chosen:
                # code not all set on a hop Quartus routed: the code is contradicted (a failure, review); a set code
                # the decoder couldn't choose between equals: ambiguous, its own category
                # the raw bit: setc is the cells set beyond the empty design, and a code cell may be set there already
                # (2026-12-12: (385, 152, 6) of a driver code, reported "not set" in 4 uses where it was set)
                lack = [(f, i + lutpos.PLANE_START[p]) for f, i, p in dec.sw[(u, v)] if not rbf[32 + f * 255 + i] >> p & 1]
                if lack:
                    pv = CS.parse(v)
                    f0, l0 = anc[alab] if alab else CS.vanchor(pv[1], pv[2], anc)   # goal C: the class key's LAB (a driver's v may be off the grid)
                    res.append((name, ks, "fail", sorted(("code cell not set", f - f0, r - l0) for f, r in lack)))
                else:
                    res.append((name, ks, "not decoded (ambiguous)", None))
                continue
            if not box:
                res.append((name, ks, "pass", None))
                continue
            pv = CS.parse(v)
            # around v, and (goal C) around the class key's LAB, where a driver code's box lies (the source LAB); and
            # around u: a C4 / R4 continuing 4 rows / columns has its mux at u's end, where an unknown routed hop's cells
            # were charged to the key (issue #27: C4 I20-I23, dy 4; C10LP_WW_NEAR_UV=0 for the old test)
            pu_ = CS.parse(u)
            centres = [(pv[1], pv[2])] + ([alab] if alab else []) + \
                ([(pu_[1], pu_[2])] if pu_ and os.environ.get("C10LP_WW_NEAR_UV", "1") == "1" else [])
            near = [(a_, b_) for a_, b_ in edges if (a_, b_) not in known and (a_, b_) != (u, v)
                    and any(q and any(abs(q[0] - cx) <= 1 and abs(q[1] - cy) <= 1 for cx, cy in centres)
                            for q in (loc(a_), loc(b_)))]
            if not near and os.environ.get("C10LP_WW_CELLS", "1") == "1":
                # any unknown routed hop whose model cells are among the unexplained ones, wherever it lies (issue #27:
                # an unaccepted LE -> C4 driver 2-3 rows from u set exactly the failing use's two cells)
                for a_, b_ in edges:
                    if (a_, b_) in known or (a_, b_) == (u, v):
                        continue
                    try:
                        mb = m.bits(a_, b_) or []
                    except Exception:                    # noqa: BLE001
                        mb = []
                    if {(f, i + lutpos.PLANE_START[p]) for f, i, p in mb} & set(box):
                        near = [(a_, b_)]
                        break
            f0, l0 = anc[alab] if alab else CS.vanchor(pv[1], pv[2], anc)   # goal C: the class key's LAB (a driver's v may be off the grid)
            rel = sorted((f - f0, r - l0) for f, r in box)
            res.append((name, ks, "inconclusive (unknown routed hop nearby)" if near else "fail", rel))
    return res


def main() -> int:
    if GOALC and os.environ.get("C10LP_GOALD") == "1":
        raise SystemExit("--goalc: run without C10LP_GOALD (the goal-C decoder)")
    if not GOALC and os.environ.get("C10LP_GOALD") != "1":
        raise SystemExit("run with C10LP_GOALD=1 (the decoder with the accepted solved codes)")
    a = sys.argv[1:]
    nb = int(a[a.index("--builds") + 1]) if "--builds" in a else 2000
    jobs = int(a[a.index("--jobs") + 1]) if "--jobs" in a else 4
    rps = sorted(glob.glob(os.path.join(CORPUS, "c10_016__xrkn*.route.json")))
    rps = [r for r in rps if os.path.exists(r[:-len(".route.json")] + ".rbf")]
    # a stable sample, held-out builds first (they test the coordinator's keys too)
    import classsolve as CS
    h = lambda r: hashlib.sha256(os.path.basename(r).encode()).digest()
    rps.sort(key=lambda r: (not CS.held_out(os.path.basename(r)), h(r)))
    rps = rps[:nb]
    chunks = [rps[i:i + 50] for i in range(0, len(rps), 50)]
    import multiprocessing as mp
    with mp.get_context("fork").Pool(jobs, maxtasksperchild=1) as pool:
        res = [r for part in pool.imap_unordered(_chunk, chunks) for r in part]
    cat = collections.Counter(r[2] for r in res)
    fails = collections.defaultdict(list)
    uses = collections.Counter()
    inconc = collections.Counter()
    for name, ks, why, rel in res:
        if why in ("pass", "fail"):
            uses[ks] += 1
        elif why.startswith("inconclusive"):
            inconc[ks] += 1
        if why == "fail":
            fails[ks].append((name, rel))
    tested = [k for k in uses]
    nuse, nfail = sum(uses.values()), sum(len(v) for v in fails.values())
    json.dump({"categories": dict(cat), "keys_tested": len(tested), "keys_failing": len(fails),
               "fails": {k: {"uses": uses[k], "failing": v} for k, v in fails.items()},
               # issue #27: keys the check could judge in none of their uses (inconclusive every time)
               "inconclusive uses by key": dict(inconc),
               # issue #27 (Kepler, 2026-12-13): every key's conclusive uses and failures, to test a family as a whole
               "conclusive uses by key": dict(uses),
               "keys inconclusive only": sorted(k for k in inconc if not uses[k])},
              open(os.path.join(OUT, REPORT), "w"), indent=0)
    # every use's verdict (untracked; for comparing two runs over the same builds, issue #27)
    json.dump([[n_, k_, w_] for n_, k_, w_, _r in res],
              open(os.path.join(OUT, REPORT.replace("_report", "_uses")), "w"), separators=(",", ":"))
    print(f"builds {len(rps)}; uses {dict(cat)}")
    print(f"conclusive uses {nuse}, failing {nfail} ({100 * nfail / max(nuse, 1):.3f}% per use); keys tested {len(tested)}, "
          f"failing {len(fails)} ({100 * len(fails) / max(len(tested), 1):.2f}%) -> out/{REPORT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
