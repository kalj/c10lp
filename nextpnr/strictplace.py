#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Goal C (C2, bigger designs): connectivity-aware LAB assignment before nextpnr, in strict mode.

nextpnr places for wire length and timing; in strict mode only measured or proven switches exist, and for designs of
16+ registers almost every placement had one LAB-to-LAB net without a measured path (0 of 10 refused 26-37-register
designs certified even in a 6 x 7 box, 2026-12-08).  This assigns every LUT (its register follows it) a LAB so that
each net's source LAB reaches each sink's LAB over strictly accepted switches (out/labconn.json: per LAB and LE slot,
the LABs reached; mapping/labconn.py), and writes the assignment as one-LAB sets into the netlist's regions file
(nextpnr/region_row.py reads it; nextpnr then picks slots and routes).  Constraints: at most 14 LEs per LAB (LE13 /
LE15 are left out in strict mode), pin-fed LUTs within their pin path LABs (the regions file c10lp_netlist.py
wrote), the LUT driving D5 in a LAB with a strict output path.  Simulated annealing; cost per (net, sink LAB):
0 if a majority of the source LAB's slots reach it, more as fewer do, 10 if none.

  strictplace.py NETLIST.json BOX [--seed S]      (BOX x0,y0,x1,y1; the regions file is NETLIST with _regions.json)
"""
from __future__ import annotations

import json
import math
import os
import random
import re
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping", "nextpnr")]
OUT = os.path.join(HERE, "out")
CAP = 14
EXC = int(os.environ.get("C10LP_SP_EXC", "1"))     # allowed path excursion beyond a net's box (LABs)
FANIN = int(os.environ.get("C10LP_SP_FANIN", "4"))   # external nets into one LAB before a congestion cost


# the tables certify.Strict reads (sdecode.SOURCES and the drivers accepted at their position): a content hash, so a
# cached derived result is used only with the tables it was computed from (file times aren't kept by a clone)
TABLES = ("measured_class.json", "measured_class_hold.json", "measured_drv_class.json", "measured_corner_class.json",
          "measured_corner_pooled.json", "measured_sel.json", "measured_iopath.json", "hopfix.json", "iopaths.json",
          "measured_drv_here.json")


def tables_fp() -> str:
    import hashlib
    h = hashlib.sha256()
    for f in TABLES:
        p = os.path.join(OUT, f)
        h.update(f.encode() + (open(p, "rb").read() if os.path.exists(p) else b"-"))
    return h.hexdigest()[:16]


def output_labs() -> set:
    """LEs (x, y, LE) whose buffer starts a strictly certifiable D5 output path (as mapping/regionscore.py; a path
    starts at one buffer, so the LE matters, not just the LAB).  Read from out/labconn.json when mapping/labconn.py
    computed it from the current tables (loading the switch model for it took ~14 s of every placer run)."""
    lc = os.path.join(OUT, "labconn.json")
    if os.path.exists(lc):
        c = json.load(open(lc))
        if c.get("outles_fp") == tables_fp() and "outles" in c:
            return {tuple(t) for t in c["outles"]}
    return output_labs_compute()


def output_labs_compute() -> set:
    import strictgap as SG
    d = json.load(open(os.path.join(OUT, "iopaths.json")))
    bad = lambda nodes: any(SG.S.parse(a) and SG.S.parse(b) and a != b and not a.startswith(("IOPAD", "IOIBUF"))
                            and SG.st.status(a, b).startswith("not") for a, b in zip(nodes, nodes[1:]))
    out = set()
    for b, p in d["output"].items():
        if not bad([b] + p):
            mm = re.match(r"LE_BUFFER_X(\d+)_Y(\d+)_N0_I(\d+)", b)
            out.add((int(mm[1]), int(mm[2]), int(mm[3]) // 2))
    return out


def place(netlist: str, box: tuple, seed: int = 1, outlabs=None) -> dict:
    mod = next(iter(json.load(open(netlist))["modules"].values()))
    cells = mod["cells"]
    lc = json.load(open(os.path.join(OUT, "labconn.json")))
    bx = lc["box"]
    reach = {}
    for k, v in lc["reach"].items():
        x, y, _s = map(int, k.split(","))
        for t in v:
            reach[((x, y), tuple(t))] = reach.get(((x, y), tuple(t)), 0) + 1
    labs = sorted({(int(k.split(",")[0]), int(k.split(",")[1])) for k in lc["reach"]})
    x0, y0, x1, y1 = box
    labs = [l for l in labs if x0 <= l[0] <= x1 and y0 <= l[1] <= y1]
    if not labs:
        raise SystemExit(f"box {box} outside the connectivity table's box {bx}")
    rpath = netlist.replace(".json", "_regions.json")
    regions = json.load(open(rpath)) if os.path.exists(rpath) else {}
    luts = sorted(k for k, c in cells.items() if c["type"] == "LUT4")
    f_of = {cells[k]["connections"]["F"][0]: k for k in luts}
    reg_of = {}                                          # DFF -> its LUT (D = the LUT's output)
    for k, c in cells.items():
        if c["type"] == "DFF" and c["connections"]["D"][0] in f_of:
            reg_of[k] = f_of[c["connections"]["D"][0]]
    drv = {}                                             # net -> unit driving it
    for k in luts:
        drv[cells[k]["connections"]["F"][0]] = k
    for k, u in reg_of.items():
        drv[cells[k]["connections"]["Q"][0]] = u
    sinks = {}
    out_unit = None
    for k, c in cells.items():
        if c["type"] == "LUT4":
            for p, v in c["connections"].items():
                if p.startswith("I[") and v[0] in drv and drv[v[0]] != k:
                    sinks.setdefault(v[0], set()).add(k)
        if c["type"] == "OBUF" and c["connections"]["I"][0] in drv:
            out_unit = drv[c["connections"]["I"][0]]
    nets = [(drv[n], sorted(s)) for n, s in sinks.items()]
    les = [n for n in range(16) if n not in (13, 15)]   # strict mode: LE13 / LE15 left out (region_row.py)
    rset = {}                                            # (x, y, LE) -> LABs its slot reaches strictly
    for k, v in lc["reach"].items():
        x, y, sl = map(int, k.split(","))
        rset[(x, y, sl // 2)] = {tuple(t) for t in v}
    ol = outlabs if outlabs is not None else output_labs()
    allowed = {}
    for u in luts:
        # entries are LABs [x, y] or LEs [x, y, LE] (the output LUT: LEs with a strict D5 path)
        ent = regions.get(u, [])
        if any(len(e) == 3 for e in ent):
            a = [(e[0], e[1], e[2]) for e in ent if len(e) == 3]
        else:
            la = sorted({(e[0], e[1]) for e in ent}) or labs
            a = [(x, y, n) for x, y in la for n in les]
        a = [p_ for p_ in a if (p_[0], p_[1]) in labs and p_[2] in les]
        if u == out_unit:
            a = [p_ for p_ in a if p_ in ol]
        if not a:
            raise SystemExit(f"{u}: no allowed LE in the box")
        allowed[u] = a

    # per LE: the LE inputs a net can arrive on (LAB lines the source reaches -> this LE's inputs; same LAB: the source
    # LE's local line); a LUT's incoming nets need distinct inputs (each line feeds ~16 of 38 into each input)
    lines = {tuple(map(int, k.split(","))): v for k, v in lc["lines"].items()}
    rlines = {}
    for k, v in lc["reach"].items():
        x, y, sl = map(int, k.split(","))
        # lines whose path stays within EXC LABs of the source / sink box (nextpnr's routers search near the net)
        rlines[(x, y, sl // 2)] = {tuple(map(int, t.split(","))): {int(ln) for ln, e in ls.items() if e <= EXC}
                                   for t, ls in v.items()}
    pin_nets = {c["connections"]["O"][0] for c in cells.values() if c["type"] == "IBUF"}
    ins, npin = {u: [] for u in luts}, {u: 0 for u in luts}
    for k in luts:
        seen_ = set()
        for p_, v in cells[k]["connections"].items():
            if not p_.startswith("I[") or v[0] in seen_:
                continue
            seen_.add(v[0])
            if v[0] in pin_nets:
                npin[k] += 1
            elif v[0] in drv and drv[v[0]] != k:
                ins[k].append(drv[v[0]])
    fans = {u: [] for u in luts}
    for u in luts:
        for d in ins[u]:
            fans[d].append(u)

    # memo tables: cands / unmatched / lab_unmatched are pure functions of a few positions, evaluated millions of
    # times by the annealing (98 + 57 of 169 s for cnt_en, 2026-12-10); the memoised results are the same
    _mc, _mu, _ml = {}, {}, {}

    def cands(src, dst):
        r = _mc.get((src, dst))
        if r is None:
            r = _mc[(src, dst)] = _cands(src, dst)
        return r

    def _cands(src, dst):
        """The inputs (0-3) of the LE at dst a net from the LE at src can arrive on."""
        lab = (dst[0], dst[1])
        ld = lines.get(lab, {"LINE": {}, "LL": {}})
        if (src[0], src[1]) == lab:
            feeds = ld["LL"].get(str(src[2]), [])
        else:
            feeds = [f for ln in rlines.get(src, {}).get(lab, ()) for f in ld["LINE"].get(str(ln), [])]
        return {j for le, j in feeds if le == dst[2]}

    def unmatched(u, pos):
        k = (u, pos[u], tuple(pos[d] for d in ins[u]))
        r = _mu.get(k)
        if r is None:
            r = _mu[k] = _unmatched(u, pos)
        return r

    def _unmatched(u, pos):
        cs = sorted((cands(pos[d], pos[u]) for d in ins[u]), key=len)
        best = len(cs) + max(0, npin[u])

        def go(k, used):
            nonlocal best
            if k == len(cs):
                miss = max(0, npin[u] - (4 - len(used)))
                best = min(best, miss)
                return
            for j in cs[k] - used:
                go(k + 1, used | {j})
            if best:                                     # leave this net out (counts as unmatched) only if needed
                pass
        go(0, frozenset())
        if best:                                         # partial matching: greedy count of nets with no free input
            used, miss = set(), 0
            for c in cs:
                f = sorted(c - used)
                if f:
                    used.add(f[0])
                else:
                    miss += 1
            best = min(best, miss + max(0, npin[u] - (4 - len(used))))
        return best

    # per LAB: the nets entering it from other LABs need distinct LAB lines (a line carries one signal; router2
    # stalled on one overused wire otherwise, rd32044): a maximum bipartite matching nets -> reachable lines
    inlab = {}                                           # LAB -> the LUTs placed in it (kept with pos)

    def setpos(x, p_):
        old = pos.get(x)
        if old is not None:
            inlab[(old[0], old[1])].discard(x)
        pos[x] = p_
        inlab.setdefault((p_[0], p_[1]), set()).add(x)

    def lab_unmatched(lab, pos):
        need = {}
        for u in inlab.get(lab, ()):
            for d in ins[u]:
                if (pos[d][0], pos[d][1]) != lab:
                    need[d] = pos[d]
        # the matching's size depends only on which nets enter and from where (a maximum matching: order-free)
        k = (lab, frozenset(need.items()))
        r = _ml.get(k)
        if r is None:
            r = _ml[k] = _lab_unmatched(lab, {d: rlines.get(p_, {}).get(lab, set()) for d, p_ in need.items()})
        return r

    def _lab_unmatched(lab, need):
        match = {}

        def aug(d, seen):
            for ln in need[d]:
                if ln in seen:
                    continue
                seen.add(ln)
                if ln not in match or aug(match[ln], seen):
                    match[ln] = d
                    return True
            return False
        miss = sum(1 for d in sorted(need, key=lambda d_: len(need[d_])) if not aug(d, set()))
        # spread: the wires feeding a LAB's lines are few; many external nets into one LAB congest them (router2 stalled
        # on X7Y11 / X7Y12 receiving nets from many sources, rd32044): beyond FANIN external nets, each costs 0.3
        return miss + 0.3 * max(0, len(need) - FANIN)

    def aff_of(us):
        a = set(us)
        for u in us:
            a.update(fans[u])
        return a

    def cost_of(aff, pos, labs_=None):
        labs_ = {(pos[x][0], pos[x][1]) for x in aff} if labs_ is None else labs_
        return 10.0 * sum(unmatched(x, pos) for x in aff) + 10.0 * sum(lab_unmatched(l, pos) for l in labs_)

    # issue #11: the delta was taken over the LABs the affected cells occupy before the move and, separately, after it;
    # a LAB the move enters counted after but not before, so the tracked cost drifted negative and "cost == 0" never
    # fired.  C10LP_SP_DELTA=union evaluates both over the union of the LABs before and after the move: it tracks
    # exactly (rd43022 in a 4 x 5 box: old -4,014 tracked against 150 true; union 80 = 80, a lower final cost), but it
    # changes the examples' placements and left lock unroutable (2026-12-12), so it stays off until decided (issue #11)
    union = os.environ.get("C10LP_SP_DELTA") == "union"

    rnd = random.Random(seed)
    pos, occ = {}, {}
    for u in sorted(luts, key=lambda u_: len(allowed[u_])):
        free = [p_ for p_ in allowed[u] if p_ not in occ]
        if not free:
            raise SystemExit(f"{u}: no free LE")
        setpos(u, rnd.choice(free))
        occ[pos[u]] = u
    cost = cost_of(luts, pos)
    t, steps = 3.0, 60000 + 1500 * len(luts)
    for it in range(steps):
        if cost == 0:
            break
        u = rnd.choice(luts)
        a, b = pos[u], rnd.choice(allowed[u])
        if a == b:
            continue
        v = occ.get(b)
        if v is not None and a not in allowed[v]:
            continue
        aff = aff_of([u] + ([v] if v else []))
        labs_u = None
        if union:
            labs_u = {(pos[x][0], pos[x][1]) for x in aff} | {(b[0], b[1]), (a[0], a[1])}
        before = cost_of(aff, pos, labs_u)
        setpos(u, b)
        if v:
            setpos(v, a)
        after = cost_of(aff, pos, labs_u)
        dlt = after - before
        if dlt <= 0 or rnd.random() < math.exp(-dlt / max(t, 1e-3)):
            cost += dlt
            occ[b] = u
            if v:
                occ[a] = v
            else:
                occ.pop(a, None)
        else:
            setpos(u, a)
            if v:
                setpos(v, b)
        t = 3.0 * (1 - it / steps) + 0.01
    bad = sum(unmatched(x, pos) for x in luts) + sum(int(lab_unmatched(l, pos)) for l in {(p_[0], p_[1]) for p_ in pos.values()})
    if os.environ.get("C10LP_SP_CHECK") == "1":         # the tracked cost against a full recomputation (issue #11)
        print(f"strictplace seed {seed}: tracked cost {cost:.2f}, recomputed {cost_of(luts, pos):.2f}, steps run {it + 1} "
              f"of {steps}", file=sys.stderr)
    return {"pos": pos, "cost": round(cost, 2), "unreachable": bad, "weak": 0,
            "labs": len({(p_[0], p_[1]) for p_ in pos.values()}), "regions": regions, "rpath": rpath}


def _place_or_exit(*args):
    """place() in a pool worker: a SystemExit there (e.g. "no allowed LE in the box") killed the worker without a result
    and the parent waited forever (found 2026-12-12); return it instead, for the parent to raise."""
    try:
        return place(*args)
    except SystemExit as e:
        return {"exit": str(e)}


def main() -> int:
    a = sys.argv[1:]
    netlist, box = a[0], tuple(map(int, a[1].split(",")))
    seed = int(a[a.index("--seed") + 1]) if "--seed" in a else 1
    best = None
    ol = output_labs()
    # a few restarts, the best kept; run in parallel (issue #11: 29 s -> ~10 s), results taken in seed order so the choice
    # (first of equals wins) is the same as running them one after the other
    import multiprocessing as mp
    seeds = list(range(seed, seed + 4))
    with mp.get_context("fork").Pool(min(len(seeds), int(os.environ.get("C10LP_SP_JOBS", "4")))) as pool:
        results = pool.starmap(_place_or_exit, [(netlist, box, s_, ol) for s_ in seeds])
    for r in results:
        if "exit" in r:
            raise SystemExit(r["exit"])
    for r in results:
        if best is None or (r["unreachable"], r["cost"]) < (best["unreachable"], best["cost"]):
            best = r
    regions = best["regions"]
    chain = set(regions.get("_chain", []))
    for u, p_ in best["pos"].items():
        if u in chain:
            continue                                     # F1 (#98): a carry chain is placed by nextpnr as one cluster
        regions[u] = [list(p_)]                          # one LE: [x, y, LE]
    json.dump(regions, open(best["rpath"], "w"))
    print(f"strictplace: {len(best['pos'])} LUTs on LEs in {best['labs']} LABs; LUT inputs or LAB lines without a strict path "
          f"{best['unreachable']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
