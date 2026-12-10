#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Mux enumeration with the RCF oracle (goal C, milestone R2): measure LAB-line select muxes input by input.

Base design mprobe (lib/xdev.py): source LEs in LAB S, each driving a single-input LE alone in its own target LAB, so
a target LAB's line-select area holds exactly one selection.  A probe reroutes target i's net so that it enters the
target LAB through candidate input w -> line L: the route is a short prefix of hops known legal (Quartus's corpus
routes, out/corpus_hops.json) from the source LE's buffer to w, then w -> L.  One probe per target per fit (distinct
signals), so one fit answers up to 8 targets.

Per honoured probe the raw measurement is absolute, not a difference of two builds (the old oracle's XOR lost cells
the old and new routes shared, 115 of 117 corpus uses wrong): the target LAB's select area (frames -19..+15, rows
-66..+3 from its anchor) in the forced build, minus the all-zero baseline.  It still holds the target LE's own
input-mux cells for line L; analysis (--analyse) separates them and compares the codes with the corpus keys.
Candidates: every (wire kind, index, dx, dy) -> line seen in the corpus into a LAB line (out/corpus_hops.json),
translated to the target.  Raw data only, derived facts: out/muxenum.json.

  muxenum.py run SX,SY T1X,T1Y [T2X,T2Y ...] [--max N] [--workers W]
  muxenum.py analyse
"""
from __future__ import annotations

import collections
import json
import os
import re
import sys
import time

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # the repo root
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping", "hwtests")]
import basegen as B  # noqa: E402
import rcfforce as F  # noqa: E402
import routegraph as G  # noqa: E402
import xdev  # noqa: E402

OUT = os.path.join(HERE, "out")
RES = os.path.join(OUT, "muxenum.json")
ROOT = os.path.join(os.environ.get("CLAUDE_JOB_DIR", OUT), "tmp", "rcfmux")
NODE = re.compile(r"(\w+?)_X(\d+)_Y(\d+)_N0_I(\d+)$")
SEL_F, SEL_R = (-19, 15), (-66, 3)
_wf = os.environ.get("MUXENUM_WANT")
WANT = set(open(_wf).read().split()) if _wf and os.path.exists(_wf) else set()   # keys to measure first
BANDS = None                                             # each line's select rows (muxanalyse.line_bands), loaded once
TWOHOP = os.environ.get("MUXENUM_TWOHOP") == "1"         # sources two hops from the planned wire (plan())
COLLECT = os.environ.get("MUXENUM_COLLECT") == "1"       # a collector LE right of each target (xdev mprobe :c)                      # the line-select area relative to the LAB anchor


def save(res: dict) -> None:
    """out/muxenum.json, written atomically (the analysis reads it while a campaign runs)."""
    tmp = f"{RES}.{os.getpid()}.tmp"
    json.dump(res, open(tmp, "w"), separators=(",", ":"))
    os.replace(tmp, RES)


def parse(n):
    m = NODE.match(n)
    return (m[1], int(m[2]), int(m[3]), int(m[4])) if m else None


def legal_graph():
    """Hops Quartus used in its corpus routes (legal), as an adjacency map, and the relative inputs of LAB lines."""
    H = json.load(open(os.path.join(OUT, "corpus_hops.json")))
    adj = collections.defaultdict(set)
    rel = set()                                          # (wire kind, index, dx, dy, line)
    for h, e in H.items():
        u, v = h.split("->")
        if e["bad"]:
            continue
        adj[u].add(v)
        pu, pv = parse(u), parse(v)
        if pu and pv and pv[0] == "LOCAL_INTERCONNECT" and pu[0] in ("R4", "C4", "LE_BUFFER", "C16", "R24"):
            rel.add((pu[0], pu[3], pu[1] - pv[1], pu[2] - pv[2], pv[3]))
    return adj, rel


_NEXT = None


def next_hops(u: str):
    """Relative hop patterns of Quartus's corpus routes from a node of u's kind and index, translated to u."""
    global _NEXT
    if _NEXT is None:
        _NEXT = collections.defaultdict(set)
        for h, e in json.load(open(os.path.join(OUT, "corpus_hops.json"))).items():
            a, b = (parse(x) for x in h.split("->"))
            if a and b and not e["bad"] and b[0] in ("R4", "C4", "C16", "R24"):
                _NEXT[(a[0], a[3])].add((b[0], b[3], b[1] - a[1], b[2] - a[2]))
    pu = parse(u)
    return [f"{k}_X{pu[1] + dx}_Y{pu[2] + dy}_N0_I{i}" for k, i, dx, dy in _NEXT.get((pu[0], pu[3]), ())] if pu else []


def prefix(m, lg, srcs: list, w: str, avoid: set, depth: int = 3):
    """Shortest path from one of srcs to wire w: corpus hop patterns translated (next_hops), each legal here
    (legal_here) and priced by the switch model; at most `depth` hops, avoiding nodes in `avoid`."""
    prev, frontier = {s_: None for s_ in srcs}, list(srcs)
    for _ in range(depth):
        nxt = []
        for u in frontier:
            for v in next_hops(u):
                if v in prev or v in avoid or not legal_here(lg, u, v) or not m.bits(u, v):
                    continue
                prev[v] = u
                if v == w:
                    path = [v]
                    while prev[path[-1]] is not None:
                        path.append(prev[path[-1]])
                    return path[::-1]
                nxt.append(v)
        frontier = nxt
    return None


# MUXENUM_FORCE: a file of exact hops ("WIRE->LINE") to probe although Quartus was never seen using them (pin B's
# route wires onto LAB control lines, 2026-12-10): legal_here admits them, plan() offers their wires to their targets,
# and Quartus's RCF fit decides (a refused hop isn't honoured and gives no code)
_ff = os.environ.get("MUXENUM_FORCE")
FORCE = {l.strip() for l in open(_ff) if "->" in l} if _ff else set()


def legal_here(lg: dict, u: str, v: str) -> bool:
    """The hop's legality key (mapping/legality.py) was seen legal and never refused (or it's a forced hop)."""
    if f"{u}->{v}" in FORCE:
        return True
    import legality as LG
    kp, _a, _b = LG.kindpair(u, v)
    e = lg.get(kp)
    if not e:
        return False
    k = LG.keyof(e["key"], u, v)
    return k in set(e["legal"]) and k not in set(e["refused"])


DRV_F, DRV_R = (-22, 26), (-153, 3)                    # a LAB's driver area (R4 / C4 drivers from its LE buffers)


def area(buf: bytes, zero: bytes, tx: int, ty: int, anc: dict, fr=SEL_F, rr=SEL_R) -> list:
    """Cells set in buf and clear in the zero baseline, in LAB (tx, ty)'s select area (or the given frame / row
    ranges, relative to its anchor)."""
    f0, l0 = anc[(tx, ty)]
    out = []
    for df in range(fr[0], fr[1] + 1):
        for dr in range(rr[0], rr[1] + 1):
            c = G.cell_of(f0 + df, l0 + dr)
            if c is None:
                continue
            f, i, p = c
            o = 32 + f * 255 + i
            if buf[o] >> p & 1 and not zero[o] >> p & 1:
                out.append([df, dr])
    return out


def run(sx: int, sy: int, targets: list, maxp: int, workers: int) -> int:
    import switchmodel as S
    m = S.Model()
    _adj, rel = legal_graph()
    lg = json.load(open(os.path.join(OUT, "legality.json")))
    anc = {(x, y): (f0, l0) for (x, y), f0, l0 in B.labs()}
    zero = open(os.path.join(OUT, "lo_quartus_0000.rbf"), "rb").read()
    spec = "-".join(f"{x}_{y}" for x, y in targets)
    job = xdev.Job("c10_016", f"mprobe:{spec}", (sx, sy, 0), "vidor")
    res = json.load(open(RES)) if os.path.exists(RES) else {}
    done = res.setdefault(job.name, {"targets": targets, "probes": {}})["probes"]
    pr = F.Project(job, ROOT)
    nets = F.nets(pr.base_rcf)
    paths = {s: [F.node_name(r) for r in p] for s, p in nets.items()}
    used = {n for p in paths.values() for n in p}
    sig = {}                                             # target -> (signal, old path)
    for s, p in paths.items():
        if p and p[-1].startswith("LOCAL_INTERCONNECT"):
            pv = parse(p[-1])
            if (pv[1], pv[2]) in {tuple(t) for t in targets} and p[0].startswith("LE_BUFFER_X%d_Y%d_" % (sx, sy)):
                sig[(pv[1], pv[2])] = (s, p)
    # the base itself: each target's select area with its own route's selection
    base = {f"{x},{y}": area(pr.ident_rbf, zero, x, y, anc) for (x, y) in sig}
    res[job.name]["base"] = {k: {"path": sig[tuple(map(int, k.split(",")))][1], "cells": v} for k, v in base.items()}
    # candidates per target: every corpus-seen input (wire kind, index, dx, dy) -> line, translated
    todo = collections.defaultdict(list)
    for (tx, ty), (s, old) in sig.items():
        avoid = {n for n in used if not n.startswith(("LE_BUFFER", "IO_", "C16", "R24"))} - set(old)
        for kind, idx, dx, dy, line in sorted(rel):
            w = f"{kind}_X{tx + dx}_Y{ty + dy}_N0_I{idx}"
            L = f"LOCAL_INTERCONNECT_X{tx}_Y{ty}_N0_I{line}"
            key = f"{w}->{L}"
            if key in done or L in used:
                continue
            if kind == "LE_BUFFER":
                continue                                 # neighbour / own-LAB sources need a source there (later)
            if not legal_here(lg, w, L):
                continue                                 # not legal at this position class (or never seen)
            b0 = int(old[0].rsplit("_I", 1)[1])
            pre = prefix(m, lg, [old[0].rsplit("_I", 1)[0] + f"_I{b0 - b0 % 2 + j}" for j in (0, 1)], w, avoid)
            if pre:
                todo[(tx, ty)].append((key, (s, old, pre + [L])))
        todo[(tx, ty)] = todo[(tx, ty)][:maxp]
    n = max((len(v) for v in todo.values()), default=0)
    print(f"{job.name}: {len(sig)} targets, {sum(len(v) for v in todo.values())} probes in {n} fits", flush=True)
    clones = [F._clone(pr, k) for k in range(workers)]
    rounds = [[todo[t][r] for t in todo if r < len(todo[t])] for r in range(n)]

    def work(k):
        out = []
        for rd in rounds[k::workers]:
            try:
                fits, rbf = clones[k].force_batch([pb for _key, pb in rd], want_rbf=True)
            except Exception as e_:                      # noqa: BLE001  (a corrupt Quartus file: r3-002 set 10)
                fits, rbf = [(False, f'fit failed: {str(e_)[:80]}')] * len(rd), None
            for (key, pb), (ok, msg) in zip(rd, fits):
                tx, ty = parse(pb[2][-1])[1:3]
                out.append((key, pb, ok, msg, area(rbf, zero, tx, ty, anc) if ok and rbf else None))
        return out
    import concurrent.futures as cf
    t0 = time.time()
    with cf.ThreadPoolExecutor(workers) as ex:
        rows = [r for part in ex.map(work, range(workers)) for r in part]
    for row in rows:
        key, pb, ok, msg = row[:4]
        done[key] = {"honoured": bool(ok), "msg": (msg or "")[:120], "path": pb[2],
                     "cells": row[4]}
    save(res)
    print(f"{len(rows)} probes, {sum(1 for r in rows if r[2])} honoured, {time.time() - t0:.0f} s", flush=True)
    return 0


def plan(targets: list, tree: tuple, lg: dict, anc: dict, done: set, used_src: dict | None = None):
    """Per target: candidate wires w (corpus inputs of its LAB lines, translated; some line legal here), each with a
    source buffer that drives w directly (a corpus driver pattern LE_BUFFER b -> w, legal at that source position).
    Returns {target: [(w, source LAB, buffer index)]}."""
    H = json.load(open(os.path.join(OUT, "corpus_hops.json")))
    drv = collections.defaultdict(set)                   # (wire kind, index) -> {(buffer, dx, dy)}
    for h, e in H.items():
        a, b = (parse(x) for x in h.split("->"))
        if a and b and not e["bad"] and a[0] == "LE_BUFFER" and b[0] in ("R4", "C4"):
            drv[(b[0], b[3])].add((a[3], b[1] - a[1], b[2] - a[2]))
    _adj, rel = legal_graph()
    # two-hop placement (MUXENUM_TWOHOP=1): the source drives an intermediate wire x that feeds w (a corpus hop
    # pattern x -> w), so it reaches far more wires than w's own: anchors and background references for keys whose
    # base route is otherwise the wanted hop itself
    pred = collections.defaultdict(set)                  # (w kind, index) -> {(x kind, x index, dx, dy)}
    if TWOHOP:
        for h, e in H.items():
            a, b = (parse(x) for x in h.split("->"))
            if a and b and not e["bad"] and a[0] in ("R4", "C4") and b[0] in ("R4", "C4"):
                pred[(b[0], b[3])].add((a[0], a[3], a[1] - b[1], a[2] - b[2]))
    out = {}
    tset = {tuple(t) for t in targets} | {tuple(tree)}
    for tx, ty in targets:
        ws = {}
        # forced hops into this target first (their wires needn't be corpus inputs of its lines)
        forced = []
        for h in sorted(FORCE):
            w_, L_ = h.split("->")
            pw_, pL_ = parse(w_), parse(L_)
            if pw_ and pL_ and (pL_[1], pL_[2]) == (tx, ty):
                forced.append((pw_[0], pw_[3], pw_[1] - tx, pw_[2] - ty, pL_[3]))
        # a forced wire: a source driving it directly first (two-hop mode alone left most of them without a source)
        for kind, idx, dx, dy, line in forced:
            w = f"{kind}_X{tx + dx}_Y{ty + dy}_N0_I{idx}"
            pw = parse(w)
            # (a source placement this wire hasn't been measured from first: the repeat is an independent measurement)
            for b, ddx, ddy in sorted(drv.get((kind, idx), ()),
                                      key=lambda o_: (pw[1] - o_[1], pw[2] - o_[2]) in (used_src or {}).get(w, set())):
                sx, sy = pw[1] - ddx, pw[2] - ddy
                if ((sx, sy) in anc and (sx, sy) not in tset and (sx, sy) not in ((tx - 1, ty), (tx + 1, ty))
                        and (sx, sy) not in {(t2[0] + 1, t2[1]) for t2 in tset}
                        and legal_here(lg, f"LE_BUFFER_X{sx}_Y{sy}_N0_I{b}", w)):
                    ws[w] = (sx, sy, b)
                    break
        for kind, idx, dx, dy, line in forced + sorted(rel - set(forced)):
            if kind not in ("R4", "C4"):
                continue
            w = f"{kind}_X{tx + dx}_Y{ty + dy}_N0_I{idx}"
            if w in ws or not legal_here(lg, w, f"LOCAL_INTERCONNECT_X{tx}_Y{ty}_N0_I{line}"):
                continue
            pw = parse(w)
            if TWOHOP:
                for xk, xi, xdx, xdy in sorted(pred.get((kind, idx), ())):
                    x = f"{xk}_X{pw[1] + xdx}_Y{pw[2] + xdy}_N0_I{xi}"
                    px = parse(x)
                    if not px or not legal_here(lg, x, w):
                        continue
                    for b, ddx, ddy in sorted(drv.get((xk, xi), ())):
                        sx, sy = px[1] - ddx, px[2] - ddy
                        if ((sx, sy) in anc and (sx, sy) not in tset and (sx, sy) not in ((tx - 1, ty), (tx + 1, ty))
                                and legal_here(lg, f"LE_BUFFER_X{sx}_Y{sy}_N0_I{b}", x)):
                            ws[w] = (sx, sy, b)
                            break
                    if w in ws:
                        break
                continue
            # a source placement this wire hasn't been measured from (the repeat must come from another one)
            for b, ddx, ddy in sorted(drv.get((kind, idx), ()),
                                      key=lambda o_: (pw[1] - o_[1], pw[2] - o_[2]) in (used_src or {}).get(w, set())):
                sx, sy = pw[1] - ddx, pw[2] - ddy           # (an unused placement first; the same one is fine too)
                if ((sx, sy) in anc and (sx, sy) not in tset and (sx, sy) not in ((tx - 1, ty), (tx + 1, ty))
                        and (sx, sy) not in {(t2[0] + 1, t2[1]) for t2 in tset}    # not a collector's LAB either
                        and legal_here(lg, f"LE_BUFFER_X{sx}_Y{sy}_N0_I{b}", w)):
                    # not beside the target in its row: that LAB's driver cells fall in the target's select frames
                    ws[w] = (sx, sy, b)
                    break
        fw = {h.split("->")[0]: h for h in FORCE if h.split("->")[1].startswith(f"LOCAL_INTERCONNECT_X{tx}_Y{ty}_N0_")}
        # a wire with some tap done is skipped, a forced wire only when its forced hop is done (it is a common wire
        # with many accepted taps: the forced ones were never planned otherwise)
        lst = [(w, *v) for w, v in ws.items()
               if ((fw[w] not in done) if w in fw else not any(k.startswith(w + "->") for k in done))]
        # wanted keys first (MUXENUM_WANT: a file of "relkey|class" lines, e.g. a design's unmeasured line selects)
        if WANT:
            import muxanalyse as MA
            wk = {k_.rsplit("|", 2)[0] for k_ in WANT if k_.endswith("|" + MA.pclass(tx, ty))}
            lst.sort(key=lambda c: "|".join(MA.relkey(c[0], f"LOCAL_INTERCONNECT_X{tx}_Y{ty}_N0_I0").split("|")[:4])
                     not in wk)
        out[(tx, ty)] = lst
    return out


def run2(targets: list, tree: tuple, workers: int, maxbases: int) -> int:
    """Each base: up to 8 (target, wire) pairs, each source LE driving its wire directly; probes: up to 12 (wire,
    line) per target, the planned wire's legal lines and other wires the source reaches in <= 2 legal hops."""
    import switchmodel as S
    m = S.Model()
    lg = json.load(open(os.path.join(OUT, "legality.json")))
    anc = {(x, y): (f0, l0) for (x, y), f0, l0 in B.labs()}
    zero = open(os.path.join(OUT, "lo_quartus_0000.rbf"), "rb").read()
    res = json.load(open(RES)) if os.path.exists(RES) else {}
    # (wire, line) measured until honoured twice, in different bases (the strict table's acceptance rule)
    # done: accepted in the strict table (muxanalyse.py), or tried 4 times (some never get a background)
    acc_ = json.load(open(os.path.join(OUT, "measured_sel.json"))) if os.path.exists(
        os.path.join(OUT, "measured_sel.json")) else {}
    tries = collections.Counter(k for e in res.values() for k in e.get("probes", {}))
    done = set(acc_) | {k for k, n in tries.items() if n >= 4}
    used_src = collections.defaultdict(set)              # wire -> source LABs it was measured from
    for e in res.values():
        for en in e.get("entries", []):
            used_src[en[5]].add((en[0], en[1]))
    cand = plan(targets, tree, lg, anc, done, used_src)
    print({t: len(v) for t, v in cand.items()}, flush=True)
    bases = []
    for k in range(max((len(v) for v in cand.values()), default=0)):
        ent, slots = [], collections.defaultdict(set)
        for t in targets:
            if k < len(cand[tuple(t)]):
                w, sx, sy, b = cand[tuple(t)][k]
                n = b - b % 2
                if n in slots[(sx, sy)]:
                    continue                             # slot taken in this base (rare): a later base
                slots[(sx, sy)].add(n)
                ent.append((sx, sy, n, t[0], t[1], w, b))
        if ent:
            bases.append(ent)
    bases = bases[:maxbases]
    print(f"{len(bases)} bases, up to {sum(len(e) for e in bases)} wires x 38 lines", flush=True)

    def work(ent):
        spec = "-".join(f"{sx}_{sy}_{n}_{tx}_{ty}" for sx, sy, n, tx, ty, _w, _b in ent)
        # MUXENUM_REP=1 (a repeat pass): the other slot for each base, so a repeat of the same plan is another build
        # (another job name: the first pass's records aren't overwritten) and both slots get measured
        dslot = 14 * ((bases.index(ent) + int(os.environ.get("MUXENUM_REP", "0"))) % 2)   # target LE N0 / N14: its own cells move, the
        job = xdev.Job("c10_016", f"mprobe:{spec}:{dslot}" + (":c" if COLLECT else ""),   # selects don't
                       (tree[0], tree[1], 0), "vidor")
        try:
            pr = F.Project(job, ROOT)
        except (SystemExit, Exception) as e_:            # noqa: BLE001
            return job.name, {"error": str(e_)[:200]}
        paths = {s: [F.node_name(r) for r in p] for s, p in F.nets(pr.base_rcf).items()}
        sig = {}
        for s, p in paths.items():
            if p and p[0].startswith("LE_BUFFER") and p[-1].startswith("LOCAL_INTERCONNECT"):
                pv = parse(p[-1])
                for e in ent:
                    if (pv[1], pv[2]) == (e[3], e[4]) and p[0].startswith(f"LE_BUFFER_X{e[0]}_Y{e[1]}_"):
                        sig[e] = (s, p)
        rec = {"entries": [list(e) for e in ent], "base": {}, "probes": {}}
        for e, (s, p) in sig.items():
            rec["base"][f"{e[3]},{e[4]}"] = {"path": p, "cells": area(pr.ident_rbf, zero, e[3], e[4], anc),
                                            "src_cells": area(pr.ident_rbf, zero, e[0], e[1], anc, DRV_F, DRV_R)}
        rec["dslot"] = dslot
        import muxanalyse as MA
        global BANDS
        if BANDS is None:
            BANDS = MA.line_bands(m, anc)
        # the target's destination port (physical) stays what the base chose; a line that can't reach it is refused
        # whether or not wire -> line exists (C4_X6_Y8 I8 -> line 4 refused into port D, honoured into B in cnt_sclr):
        # only lines the die-wide LUT input mux table (out/limux_dw.json) connects to that port
        dw = json.load(open(os.path.join(OUT, "limux_dw.json")))
        dwk = {k for k in (dw.get("codes", dw) if isinstance(dw, dict) else dw) if k.startswith("LI|")}
        phys = {"DATAC": 0, "DATAD": 1, "DATAB": 2, "DATAA": 3}      # as flow/asm.py PHYS
        dport = {}
        for s_, bl in F.branches(pr.base_rcf).items():
            for _p, dst in bl:
                dport[s_] = dst[2] if len(dst) > 2 else None
        par = (dslot // 2) % 2

        def reaches(sig_, ln):
            pp = phys.get(dport.get(sig_) or "")
            return pp is None or f"LI|{ln}|{pp}|{par}" in dwk

        # anchor fit: each target through a hop already accepted in the strict table (reachable from its source); its
        # area minus that hop's measured code is the base's exact background for every probe of the target
        acc = json.load(open(os.path.join(OUT, "measured_sel.json"))) if os.path.exists(
            os.path.join(OUT, "measured_sel.json")) else {}
        clsacc = json.load(open(os.path.join(OUT, "measured_class.json"))) if os.path.exists(
            os.path.join(OUT, "measured_class.json")) else {}
        import muxanalyse as MA
        anc_probes = []
        for e, (s_, p_) in sig.items():
            buf = f"LE_BUFFER_X{e[0]}_Y{e[1]}_N0_I{e[6]}"
            # anchors: hops accepted at this very position, then codes accepted for the target's class, translated
            here = [h for h in acc if h.split("->")[1].startswith(f"LOCAL_INTERCONNECT_X{e[3]}_Y{e[4]}_N0_")]
            pc = MA.pclass(e[3], e[4])
            for k_ in clsacc:
                kind, idx, dx, dy, ln, c_ = k_.split("|")
                if c_ == pc and kind in ("R4", "C4"):
                    here.append(f"{kind}_X{e[3] + int(dx)}_Y{e[4] + int(dy)}_N0_I{idx}->"
                                f"LOCAL_INTERCONNECT_X{e[3]}_Y{e[4]}_N0_I{ln}")
            for h in here:
                w_a, L_a = h.split("->")
                if not reaches(s_, int(L_a.rsplit("_I", 1)[1])):
                    continue                             # the anchor's line must reach the destination port too
                pre = [buf, w_a] if w_a in {x for x, _b in m.fanout(buf)} or w_a == e[5] else prefix(
                    m, lg, [buf], w_a, {x for pth in paths.values() for x in pth} - set(p_), depth=2)
                if pre:
                    anc_probes.append((h, (s_, p_, pre + [L_a]), e))
                    break
        if anc_probes:
            try:
                fits, rbf = pr.force_batch([pb for _h, pb, _e in anc_probes], want_rbf=True)
            except Exception as e_:                      # noqa: BLE001  (a corrupt Quartus file: r3-002 set 10)
                fits, rbf = [(False, f'fit failed: {str(e_)[:80]}')] * len(anc_probes), None
            rec["anchor"] = {f"{e[3]},{e[4]}": {"hop": h, "cells": area(rbf, zero, e[3], e[4], anc)}
                             for (h, _pb, e), (ok, _msg) in zip(anc_probes, fits) if ok and rbf}
        # per target: its planned wire and every other candidate wire reachable from the same source buffer in <= 2
        # legal hops, each with its legal lines (several lines per target and base: the base's background is then
        # the cells common to all of them, with nothing of a selection left in it)
        used = {x for pth in paths.values() for x in pth}
        lines = {}
        base_ln = {e: int(sp[1][-1].rsplit("_I", 1)[1]) for e, sp in sig.items()}
        for e in sig:
            buf = f"LE_BUFFER_X{e[0]}_Y{e[1]}_N0_I{e[6]}"
            opts = []
            for w2, *_rest in [(e[5],)] + [(c[0],) for c in cand[(e[3], e[4])] if c[0] != e[5]]:
                pre = ([buf, w2] if w2 == e[5] and not TWOHOP else
                       prefix(m, lg, [buf], w2, used - set(sig[e][1]), depth=3))
                if not pre:
                    continue
                for ln in range(38):
                    L = f"LOCAL_INTERCONNECT_X{e[3]}_Y{e[4]}_N0_I{ln}"
                    if legal_here(lg, w2, L) and f"{w2}->{L}" not in done and reaches(sig[e][0], ln):
                        opts.append((w2, L, pre + [L], None))
                    elif f"{w2}->{L}" in FORCE and f"{w2}->{L}" not in done:
                        # a forced tap whose line can't feed the port the base chose: ask for a port it feeds at this
                        # slot's parity (the RCF dest's route_port; the fit decides, the LE's own input-mux cells move
                        # with the slot as for any probe)
                        pn = {0: "DATAC", 1: "DATAD", 2: "DATAB", 3: "DATAA"}
                        alt = [q for q in range(4) if f"LI|{ln}|{q}|{par}" in dwk]
                        if alt:
                            opts.append((w2, L, pre + [L], pn[alt[0]]))
                # first: lines 5+ select rows from the base route's own line (the base build is then the probe's
                # background reference; 60% of earlier probes repeated the base's line and could never be resolved),
                # wanted keys first among those
                pc_ = MA.pclass(e[3], e[4])
                opts.sort(key=lambda o_: (not MA.bands_apart(BANDS, base_ln[e], int(o_[1].rsplit("_I", 1)[1])),
                                          f"{MA.relkey(o_[0], o_[1])}|{pc_}" not in WANT))
                if len(opts) >= 16:
                    break
            # every option counts: muxanalyse.py takes the background from the base's own route on a distant line or
            # from the anchor fit (the old ">= 3 lines" rule left most targets without probes: r3-001 set 1, 0 probes)
            # a reference: if no option's line is 5+ select rows from the first option's, add any reachable (wire,
            # line) that is, so the analysis can resolve the base's background (muxanalyse.bands_apart)
            if opts and not any(MA.bands_apart(BANDS, int(opts[0][1].rsplit("_I", 1)[1]), int(o_[1].rsplit("_I", 1)[1]))
                                for o_ in opts[1:]):
                l0_ = int(opts[0][1].rsplit("_I", 1)[1])
                for w3, *_r in [(c[0],) for c in cand[(e[3], e[4])]][:80]:
                    pre3 = prefix(m, lg, [buf], w3, used - set(sig[e][1]), depth=3)
                    if not pre3:
                        continue
                    ref = next((ln for ln in range(38) if MA.bands_apart(BANDS, l0_, ln) and reaches(sig[e][0], ln)
                                and legal_here(lg, w3, f"LOCAL_INTERCONNECT_X{e[3]}_Y{e[4]}_N0_I{ln}")), None)
                    if ref is not None:
                        L3 = f"LOCAL_INTERCONNECT_X{e[3]}_Y{e[4]}_N0_I{ref}"
                        opts.insert(1, (w3, L3, pre3 + [L3], None))
                        break
            lines[e] = opts
        for k in range(max((len(v) for v in lines.values()), default=0)):
            rd = []
            for e, (s, p) in sig.items():
                if k >= len(lines[e]):
                    continue
                w2, L, newp, rp = lines[e][k]
                rd.append((f"{w2}->{L}", (s, p, newp) + ((rp,) if rp else ())))
            try:
                fits, rbf = pr.force_batch([pb for _k, pb in rd], want_rbf=True)
            except Exception as e_:                      # noqa: BLE001  (a corrupt Quartus file: r3-002 set 10)
                fits, rbf = [(False, f'fit failed: {str(e_)[:80]}')] * len(rd), None
            for (key, pb), (ok, msg) in zip(rd, fits):
                tx, ty = parse(pb[2][-1])[1:3]
                sx_, sy_ = parse(pb[2][0])[1:3]          # the source LAB: its driver area holds this probe's driver
                rec["probes"][key] = {"honoured": bool(ok), "msg": (msg or "")[:120], "path": pb[2],
                                      "cells": area(rbf, zero, tx, ty, anc) if ok and rbf else None,
                                      "src_cells": area(rbf, zero, sx_, sy_, anc, DRV_F, DRV_R) if ok and rbf else None}
        return job.name, rec

    import concurrent.futures as cf
    t0 = time.time()
    with cf.ThreadPoolExecutor(workers) as ex:
        for name, rec in ex.map(staggered(work, workers), bases):
            res[name] = rec
            save(res)
            pr_ = rec.get("probes", {})
            print(f"{name[:60]}: {len(pr_)} probes, {sum(v['honoured'] for v in pr_.values())} honoured, "
                  f"{time.time() - t0:.0f} s", flush=True)
    return 0


def next_targets(n: int = 8, want: int = 3) -> list:
    """Goal C per class: the next n target LABs, from the position classes (muxanalyse.pclass) with the fewest
    measured positions so far, spread over the die (interior LABs, X 3..38, Y 3..26, not special columns or rows)."""
    import muxanalyse as MA
    anc = {(x, y) for (x, y), _f, _l in B.labs()}
    res = json.load(open(RES)) if os.path.exists(RES) else {}
    have = collections.defaultdict(set)
    for e in res.values():
        for en in e.get("entries", []):
            have[MA.pclass(en[3], en[4])].add((en[3], en[4]))
    pool = collections.defaultdict(list)
    for (x, y) in sorted(anc):
        if 3 <= x <= 38 and 3 <= y <= 26 and x not in MA.SPECIAL_X and y not in MA.SPECIAL_Y:
            pool[MA.pclass(x, y)].append((x, y))
    out = []
    for c in sorted(pool, key=lambda c_: (len(have[c_]), c_)):
        if len(have[c]) >= want:
            continue
        # the candidate farthest from this class's measured positions (spread over the die)
        # not near another target of this run (a LAB's own LE cells and drivers reach into its neighbours' areas)
        cands = [p_ for p_ in pool[c] if p_ not in have[c] and (12, 12) != p_
                 and all(abs(p_[0] - q[0]) >= 2 or abs(p_[1] - q[1]) >= 2 for q in out)]
        if not cands:
            continue
        # farthest from this class's measured positions; ties: spread from the die centre outwards
        best = max(cands, key=lambda p_: (min([abs(p_[0] - q[0]) + abs(p_[1] - q[1]) for q in have[c]] or [99]),
                                          -abs(p_[0] - 20) - abs(p_[1] - 14)))
        out.append(best)
        if len(out) >= n:
            break
    return out


_TAP_OK = None


def route_from(m, lg, w: str, target: tuple, avoid_lab: tuple, depth: int = 4, lines=None):
    """A legal path from wire w to any line of LAB `target` (corpus hop patterns, legal here, priced), avoiding wires
    that start in the source LAB's driver area (column avoid_lab[0] +-1, rows avoid_lab[1] - 3 .. + 1)."""
    tx, ty = target
    prev, frontier = {w: None}, [w]
    fallback = None
    # the tap into the target LAB: first one Quartus itself routed at this very position (corpus, never refused);
    # a tap allowed only by the legality table is the fallback (60% of driver probes were refused at that tap:
    # e.g. C4_X7_Y8_I12 -> X7Y8 line 0, 2026-12-06)
    global _TAP_OK
    if _TAP_OK is None:
        _TAP_OK = {h for h, e in json.load(open(os.path.join(OUT, "corpus_hops.json"))).items()
                   if e.get("ok", 0) > 0 and not e.get("bad", 0) and "->LOCAL_INTERCONNECT_" in h}
    for _ in range(depth):
        nxt = []
        for u in frontier:
            pu = parse(u)
            # onto a line of the target LAB from here?
            for ln in (range(38) if lines is None else sorted(lines)):
                L = f"LOCAL_INTERCONNECT_X{tx}_Y{ty}_N0_I{ln}"
                if legal_here(lg, u, L) and m.bits(u, L):
                    path = [L, u]
                    while prev[path[-1]] is not None:
                        path.append(prev[path[-1]])
                    if f"{u}->{L}" in _TAP_OK:
                        return path[::-1]
                    fallback = fallback or path[::-1]
            for v in next_hops(u):
                pv = parse(v)
                if pv is None:
                    continue                             # off the die (a pattern translated past the edge)
                if (v in prev or (abs(pv[1] - avoid_lab[0]) <= 1 and -3 <= pv[2] - avoid_lab[1] <= 1)
                        or not legal_here(lg, u, v) or not m.bits(u, v)):
                    continue
                prev[v] = u
                nxt.append(v)
        frontier = nxt
    return fallback


# targets considered per driver slot, nearest first, in each direction (row / column): the 4 / 6 nearest left 95 of
# 114 sampled wanted drivers of the measured area unplanned although a farther target routes (r3-068: 16 of 32
# commands planned nothing, 2026-12-10)
NTG = int(os.environ.get("MUXENUM_NTG", "16"))


def run_drv(sources: list, tree: tuple, workers: int, maxbases: int) -> int:
    """Driver campaign (R3): each base has up to 8 source LABs, each far from every target and other source; a probe
    varies only the first hop (buffer -> R4 / C4 wire), the rest of its route reaches a distant target over legal
    hops avoiding the source's driver area.  Recorded: src_cells (the source's driver area) per probe."""
    import switchmodel as S
    m = S.Model()
    lg = json.load(open(os.path.join(OUT, "legality.json")))
    anc = {(x, y): (f0, l0) for (x, y), f0, l0 in B.labs()}
    zero = open(os.path.join(OUT, "lo_quartus_0000.rbf"), "rb").read()
    res = json.load(open(RES)) if os.path.exists(RES) else {}
    import glob as _glob
    _hon = collections.Counter(k for f_ in [RES] + _glob.glob(os.path.join(OUT, "muxenum_*.json")) if os.path.exists(f_)
                               for e in (res if f_ == RES else json.load(open(f_))).values()
                               for k, v in e.get("probes", {}).items() if v.get("honoured"))   # (every machine's files)
    # (source, slot, target) combinations already used for a base: a repeat measurement takes another target, so it is
    # another base (same plan = same job name: the repeat overwrote the first record, r3-054's note, 2026-12-07)
    _used_tg = {tuple(en[:5]) for f_ in [RES] + _glob.glob(os.path.join(OUT, "muxenum_*.json")) if os.path.exists(f_)
                for e in (res if f_ == RES else json.load(open(f_))).values() if e.get("mode") == "drivers"
                for en in e.get("entries", [])}
    # MUXENUM_REPEAT=N: a driver counts as done after N honoured measurements (the exact-position rule needs 2)
    done = {k for k, n in _hon.items() if n >= int(os.environ.get("MUXENUM_REPEAT", "1"))}
    labs = sorted(anc)
    # per source: its drivers (buffer b -> wire w, legal here) not yet measured, and a distant target for each base
    drv = collections.defaultdict(set)
    for h, e in json.load(open(os.path.join(OUT, "corpus_hops.json"))).items():
        a, b = (parse(x) for x in h.split("->"))
        if a and b and not e["bad"] and a[0] == "LE_BUFFER" and b[0] in ("R4", "C4"):
            drv[a[3]].add((b[0], b[3], b[1] - a[1], b[2] - a[2]))
    sources = [t for t in sources if tuple(t) in anc]   # LABs only (the grid has holes: X1-X9, Y15-Y19)
    import muxanalyse as MA
    import lutpos
    per_src, ref_src, chosen = {}, {}, {}
    _p = os.path.join(OUT, "measured_drv_class.json")
    DRV_ACC = json.load(open(_p)) if os.path.exists(_p) else {}
    for sx, sy in sources:
        opts, refs = [], []
        for bi in range(32):
            buf = f"LE_BUFFER_X{sx}_Y{sy}_N0_I{bi}"
            for k, i, dx, dy in sorted(drv[bi]):
                w = f"{k}_X{sx + dx}_Y{sy + dy}_N0_I{i}"
                if not (legal_here(lg, buf, w) and m.bits(buf, w)):
                    continue
                # MUXENUM_WANT with driver keys ("buf|kind|idx|dx|dy|class", e.g. a design's unmeasured drivers):
                # only those, plus references below
                if WANT and f"{bi}|{k}|{i}|{dx}|{dy}|{MA.pclass(sx, sy)}" not in WANT:
                    refs.append((bi, w))
                    continue
                if f"{buf}->{w}" not in {d.split("|")[0] for d in done}:
                    opts.append((bi, w))
        per_src[(sx, sy)] = opts
        ref_src[(sx, sy)] = refs if WANT else []
    print({s_: len(v) for s_, v in per_src.items()}, flush=True)
    # one base per group of up to 8 buffers' worth: each source gets one LE slot (its buffer pair) per base
    bases = []
    # per source a queue of (LE slot, its drivers still to cover): a base takes the next item and one target; drivers
    # that don't route on to that target but reach another candidate go back into the queue for a later base with
    # another target (one target per slot dropped wanted drivers silently: BUF_X5_Y13_I0 -> C4_X5_Y9_I12 never
    # probed while its slot's R4 driver took the row target, 2026-12-06)
    todo = {s_: [(bi_, [o for o in opts_ if o[0] - o[0] % 2 == bi_]) for bi_ in sorted({o[0] - o[0] % 2 for o in opts_})]
            for s_, opts_ in per_src.items()}
    for k in range(64):
        ent = []
        for (sx, sy), _opts_all in per_src.items():
            if todo[(sx, sy)]:
                bi, opts = todo[(sx, sy)].pop(0)
                # a target 4+ columns away in the same row band, or (C4 drivers) 3+ rows away near the column, not
                # near any source or other target; of the nearest candidates the one most of this LE slot's drivers
                # route on to (the same-row target alone left most C4 drivers without a route: 2026-12-03)
                ok_ = lambda t: (all(abs(t[0] - s2[0]) >= 3 or abs(t[1] - s2[1]) >= 4 for s2 in sources)
                                 and all(abs(t[0] - e2[3]) >= 2 or abs(t[1] - e2[4]) >= 2 for e2 in ent) and t != tuple(tree))
                row = sorted((t for t in labs if abs(t[0] - sx) >= 4 and abs(t[1] - sy) <= 3 and ok_(t)),
                             key=lambda t: (abs(t[0] - sx), abs(t[1] - sy)))[:NTG]
                col = sorted((t for t in labs if abs(t[0] - sx) <= 2 and 3 <= abs(t[1] - sy) <= 6 and ok_(t)),
                             key=lambda t: (abs(t[1] - sy), abs(t[0] - sx)))[:NTG]
                if not row + col:
                    continue
                mine = [w for b_, w in opts if b_ - b_ % 2 == bi]
                fresh_ = [t for t in row + col if (sx, sy, bi - bi % 2, t[0], t[1]) not in _used_tg] or row + col
                tx, ty = max(fresh_, key=lambda t: sum(bool(route_from(m, lg, w, t, (sx, sy))) for w in mine))
                sel = [(b_, w) for b_, w in opts if b_ - b_ % 2 == bi and route_from(m, lg, w, (tx, ty), (sx, sy))]
                left = [(b_, w) for b_, w in opts if (b_, w) not in sel
                        and any(route_from(m, lg, w, t, (sx, sy)) for t in row + col if t != (tx, ty))]
                if left:
                    todo[(sx, sy)].append((bi, left))
                if not sel:
                    continue
                if ref_src[(sx, sy)]:
                    # drvanalyse separates a driver's code from the background with another first hop of the same
                    # LE slot in the same base whose model rows are 5+ away: up to 2 such references, routable to
                    # this target (without them most targeted measurements had none: 2026-12-03)
                    rows = lambda b_, w: {i_ + lutpos.PLANE_START[p_] for _f, i_, p_ in m.bits(f"LE_BUFFER_X{sx}_Y{sy}_N0_I{b_}", w)}
                    # or an anchor: a driver of the slot whose code is accepted (drvanalyse: its background exactly)
                    rw = [rows(b_, w) for b_, w in sel]
                    dk_ = lambda b_, w: (f"{b_}|{parse(w)[0]}|{parse(w)[3]}|{parse(w)[1] - sx}|{parse(w)[2] - sy}|"
                                         f"{MA.pclass(sx, sy)}")
                    for b_, w in sorted(ref_src[(sx, sy)], key=lambda r_: dk_(*r_) not in DRV_ACC):
                        if b_ - b_ % 2 == bi and (dk_(b_, w) in DRV_ACC or all(
                                min(abs(a - c) for a in rows(b_, w) for c in r_) >= 3 for r_ in rw)) \
                                and route_from(m, lg, w, (tx, ty), (sx, sy)):
                            sel.append((b_, w))
                            if len(sel) - len(rw) == 2:
                                break
                chosen[(sx, sy, bi - bi % 2, tx, ty)] = sel
                ent.append((sx, sy, bi - bi % 2, tx, ty, bi))
        if ent:
            bases.append(ent)
    bases = bases[:maxbases]
    print(f"{len(bases)} driver bases", flush=True)

    if os.environ.get("MUXENUM_DRYRUN") == "1":
        # planning only (no Quartus): per entry, its slot's drivers and how many route on to the base's target
        tot = rt = 0
        for ent in bases:
            for en in ent:
                sel = [(bi, w) for bi, w in chosen.get((en[0], en[1], en[2], en[3], en[4]), []) if bi - bi % 2 == en[2]]
                ok = [w for bi, w in sel if route_from(m, lg, w, (en[3], en[4]), (en[0], en[1]))]
                tot += len(sel); rt += len(ok)
                print(f"  src X{en[0]}Y{en[1]} slot {en[2]} -> target X{en[3]}Y{en[4]}: {len(ok)} of {len(sel)} drivers route on", flush=True)
        print(f"dry run: {rt} of {tot} planned drivers route on to their base's target", flush=True)
        return 0

    def work(ent):
        spec = "-".join(f"{sx}_{sy}_{n}_{tx}_{ty}" for sx, sy, n, tx, ty, _b in ent)
        job = xdev.Job("c10_016", f"mprobe:{spec}:0", (tree[0], tree[1], 0), "vidor")
        try:
            pr = F.Project(job, ROOT)
        except (SystemExit, Exception) as e_:            # noqa: BLE001
            return job.name, {"error": str(e_)[:200]}
        paths = {s: [F.node_name(r) for r in p] for s, p in F.nets(pr.base_rcf).items()}
        sig = {}
        for s, p in paths.items():
            if p and p[0].startswith("LE_BUFFER") and p[-1].startswith("LOCAL_INTERCONNECT"):
                for en in ent:
                    if p[0].startswith(f"LE_BUFFER_X{en[0]}_Y{en[1]}_"):
                        sig[en] = (s, p)
        rec = {"entries": [list(en) for en in ent], "mode": "drivers", "base": {}, "probes": {}}
        for en, (s, p) in sig.items():
            rec["base"][f"{en[0]},{en[1]}"] = {"path": p,
                                               "src_cells": area(pr.ident_rbf, zero, en[0], en[1], anc, DRV_F, DRV_R)}
        # the target LE's destination port (physical) stays what the base chose: only lines the die-wide LUT input
        # mux table connects to it (as run2; without this 60% of driver probes were refused at the tap, 2026-12-06)
        dw = json.load(open(os.path.join(OUT, "limux_dw.json")))
        dwk = {k_ for k_ in (dw.get("codes", dw) if isinstance(dw, dict) else dw) if k_.startswith("LI|")}
        phys = {"DATAC": 0, "DATAD": 1, "DATAB": 2, "DATAA": 3}
        dport = {}
        for s_, bl in F.branches(pr.base_rcf).items():
            for _p, dst in bl:
                dport[s_] = dst[2] if len(dst) > 2 else None
        opts = {}
        for en, (s, p) in sig.items():
            pp = phys.get(dport.get(s) or "")
            ok_lines = None if pp is None else {ln for ln in range(38) if f"LI|{ln}|{pp}|0" in dwk}
            lst = []
            for bi, w in chosen.get((en[0], en[1], en[2], en[3], en[4]), []):
                if bi - bi % 2 != en[2]:
                    continue                             # this base's LE slot: its two buffers
                buf = f"LE_BUFFER_X{en[0]}_Y{en[1]}_N0_I{bi}"
                rest = route_from(m, lg, w, (en[3], en[4]), (en[0], en[1]), lines=ok_lines)
                if rest:
                    lst.append((f"{buf}->{w}", [buf] + rest))
            opts[en] = lst
        for k in range(max((len(v) for v in opts.values()), default=0)):
            rd = [(opts[en][k][0], (s, p, opts[en][k][1])) for en, (s, p) in sig.items() if k < len(opts[en])]
            try:
                fits, rbf = pr.force_batch([pb for _k, pb in rd], want_rbf=True)
            except Exception as e_:                      # noqa: BLE001  (a corrupt Quartus file: r3-002 set 10)
                fits, rbf = [(False, f'fit failed: {str(e_)[:80]}')] * len(rd), None
            for (key, pb), (ok, msg) in zip(rd, fits):
                sx_, sy_ = parse(pb[2][0])[1:3]
                rec["probes"][key] = {"honoured": bool(ok), "msg": (msg or "")[:120], "path": pb[2],
                                      "src_cells": area(rbf, zero, sx_, sy_, anc, DRV_F, DRV_R) if ok and rbf else None}
        return job.name, rec

    import concurrent.futures as cf
    t0 = time.time()
    with cf.ThreadPoolExecutor(workers) as ex:
        for name, rec in ex.map(staggered(work, workers), bases):
            res[name] = rec
            save(res)
            pr_ = rec.get("probes", {})
            print(f"{name[:60]}: {len(pr_)} probes, {sum(v['honoured'] for v in pr_.values())} honoured, "
                  f"{time.time() - t0:.0f} s", flush=True)
    return 0


def staggered(fn, workers: int):
    """fn for a thread pool whose first `workers` calls start MUXENUM_STAGGER seconds apart (default 0): a run's
    Quartus fits otherwise all start at once (the second machine reset twice ~15 s after such a load step)."""
    import threading
    gap = float(os.environ.get("MUXENUM_STAGGER", "0"))
    lock, n = threading.Lock(), [0]

    def wrap(x):
        with lock:
            k = n[0]
            n[0] += 1
        if gap and k < workers:
            time.sleep(k * gap)
        return fn(x)
    return wrap


def run_nb(targets: list, tree: tuple, workers: int, maxbases: int) -> int:
    """Neighbour links (R3): LE buffer in the LAB beside the target -> a line of the target (no wire in between).
    Per base and target: a source LE in the left or right neighbour LAB (alternating), probes = its two buffers x the
    lines legal for them (out/legality.json); the target LE alternates N0 / N14 by base, as in run2."""
    import switchmodel as S
    m = S.Model()
    lg = json.load(open(os.path.join(OUT, "legality.json")))
    anc = {(x, y): (f0, l0) for (x, y), f0, l0 in B.labs()}
    zero = open(os.path.join(OUT, "lo_quartus_0000.rbf"), "rb").read()
    res = json.load(open(RES)) if os.path.exists(RES) else {}
    # (per target LE slot: a hop measured with N0 only is measured again with N14)
    done = {(k, e.get("dslot", 0)) for e in res.values() for k, v in e.get("probes", {}).items() if v.get("honoured")}
    # MUXENUM_NB_COMBOS (a JSON file {class: [[side, slot], ...]}): only the source sides / LE slots from which an
    # accepted line select of the target's class is reachable (the anchor fit, below: an exact background; neighbour
    # sources reach only 1-2 lines of the target, so without it no probe has a reference). The same per class.
    import muxanalyse as MA
    _cf = os.environ.get("MUXENUM_NB_COMBOS")
    combos = {c: {tuple(x) for x in v} for c, v in json.load(open(_cf)).items()} if _cf else None
    bases = []
    for k in range(32):                                  # k: side (k % 2) and LE slot (k // 2) of the source
        side, slot = (-1, 1)[k % 2], 2 * (k // 2)
        ent = []
        for tx, ty in targets:
            sx = tx + side
            if combos is not None and (side, slot) not in combos.get(MA.pclass(tx, ty), ()):
                continue
            if (sx, ty) in anc and all(abs(sx - t[0]) >= 2 or t[1] != ty for t in targets if t != (tx, ty)):
                ent.append((sx, ty, slot, tx, ty, slot))
        if ent:
            bases.append(ent)
    # the target LE slot (N0 / N14) by source slot; with anchored combos only (few source slots per class) each base
    # twice, once per target slot, so a key is measured with both (the both-slots condition of muxanalyse.py)
    bases = [(ent, 14 * ((ent[0][2] // 2) % 2)) for ent in bases]
    if combos is not None:
        bases = [(ent, ds) for ent, ds0 in bases for ds in (ds0, 14 - ds0)]
    bases = bases[:maxbases]
    print(f"{len(bases)} neighbour bases", flush=True)

    def work(b_):
        ent, dslot = b_
        spec = "-".join(f"{sx}_{sy}_{n}_{tx}_{ty}" for sx, sy, n, tx, ty, _b in ent)
        job = xdev.Job("c10_016", f"mprobe:{spec}:{dslot}", (tree[0], tree[1], 0), "vidor")
        try:
            pr = F.Project(job, ROOT)
        except (SystemExit, Exception) as e_:            # noqa: BLE001
            return job.name, {"error": str(e_)[:200]}
        paths = {s: [F.node_name(r) for r in p] for s, p in F.nets(pr.base_rcf).items()}
        sig = {}
        for s, p in paths.items():
            if p and p[0].startswith("LE_BUFFER") and p[-1].startswith("LOCAL_INTERCONNECT"):
                pv = parse(p[-1])
                for en in ent:
                    if (pv[1], pv[2]) == (en[3], en[4]) and p[0].startswith(f"LE_BUFFER_X{en[0]}_Y{en[1]}_"):
                        sig[en] = (s, p)
        rec = {"entries": [list(en[:5]) + ["", en[5]] for en in ent], "mode": "neighbour", "dslot": dslot,
               "base": {}, "probes": {}}
        for en, (s, p) in sig.items():
            rec["base"][f"{en[3]},{en[4]}"] = {"path": p, "cells": area(pr.ident_rbf, zero, en[3], en[4], anc)}
        # anchor fit (as run2): each target through a line select accepted for its class, reached from the neighbour
        # source over legal hops; its area minus that code is the exact background of the target's probes
        import muxanalyse as MA
        clsacc = json.load(open(os.path.join(OUT, "measured_class.json"))) if os.path.exists(
            os.path.join(OUT, "measured_class.json")) else {}
        used_ = {x for pth in paths.values() for x in pth}
        anc_probes = []
        for en, (s, p) in sig.items():
            pc = MA.pclass(en[3], en[4])
            for k_ in clsacc:
                kind, idx, dx, dy, ln, c_ = k_.split("|")
                if c_ != pc or kind not in ("R4", "C4"):
                    continue
                w_a = f"{kind}_X{en[3] + int(dx)}_Y{en[4] + int(dy)}_N0_I{idx}"
                L_a = f"LOCAL_INTERCONNECT_X{en[3]}_Y{en[4]}_N0_I{ln}"
                pre = prefix(m, lg, [f"LE_BUFFER_X{en[0]}_Y{en[1]}_N0_I{en[2] + j}" for j in (0, 1)], w_a,
                             used_ - set(p), depth=2)
                if pre:
                    anc_probes.append((f"{w_a}->{L_a}", (s, p, pre + [L_a]), en))
                    break
        if anc_probes:
            try:
                fits, rbf = pr.force_batch([pb for _h, pb, _e in anc_probes], want_rbf=True)
            except Exception:                            # noqa: BLE001
                fits, rbf = [(False, "")] * len(anc_probes), None
            rec["anchor"] = {f"{en[3]},{en[4]}": {"hop": h, "cells": area(rbf, zero, en[3], en[4], anc)}
                             for (h, _pb, en), (ok, _msg) in zip(anc_probes, fits) if ok and rbf}
        opts = {}
        for en in sig:
            lst = []
            for bi in (en[2], en[2] + 1):
                buf = f"LE_BUFFER_X{en[0]}_Y{en[1]}_N0_I{bi}"
                for ln in range(38):
                    L = f"LOCAL_INTERCONNECT_X{en[3]}_Y{en[4]}_N0_I{ln}"
                    if (f"{buf}->{L}", dslot) not in done and legal_here(lg, buf, L):
                        lst.append((f"{buf}->{L}", [buf, L]))
            opts[en] = lst
        for k in range(max((len(v) for v in opts.values()), default=0)):
            rd = [(opts[en][k][0], (s, p, opts[en][k][1])) for en, (s, p) in sig.items() if k < len(opts[en])]
            try:
                fits, rbf = pr.force_batch([pb for _k, pb in rd], want_rbf=True)
            except Exception as e_:                      # noqa: BLE001
                fits, rbf = [(False, f"fit failed: {str(e_)[:80]}")] * len(rd), None
            for (key, pb), (ok, msg) in zip(rd, fits):
                tx, ty = parse(pb[2][-1])[1:3]
                rec["probes"][key] = {"honoured": bool(ok), "msg": (msg or "")[:120], "path": pb[2],
                                      "cells": area(rbf, zero, tx, ty, anc) if ok and rbf else None}
        return job.name, rec

    import concurrent.futures as cf
    t0 = time.time()
    with cf.ThreadPoolExecutor(workers) as ex:
        for name, rec in ex.map(staggered(work, workers), bases):
            res[name] = rec
            save(res)
            pr_ = rec.get("probes", {})
            print(f"{name[:60]}: {len(pr_)} probes, {sum(v['honoured'] for v in pr_.values())} honoured, "
                  f"{time.time() - t0:.0f} s", flush=True)
    return 0


def corner_windows(w1: str, w2: str) -> list:
    """The candidate driver windows of a turn w1 -> w2 (mapping/corner.py keys): (LAB, frame range) where its cells
    sit; rows: that LAB's own (-69..3)."""
    import corner as CO
    return [(lab, (min(fr), max(fr))) for _k, _key, lab, fr in CO.keys(w1, w2)]


def run_corner(sources: list, tree: tuple, workers: int, maxbases: int) -> int:
    """Corners (R3): R4 -> C4, C4 -> R4, C4 -> C4 turns.  Sources far apart (driver_groups); a probe: the source's
    buffer -> a first wire w1 (a driver) -> the turn onto w2 -> a continuation to a distant target.  Recorded per probe:
    the turn's candidate driver windows (corner_windows) in the probe build and in the base build."""
    import switchmodel as S
    m = S.Model()
    lg = json.load(open(os.path.join(OUT, "legality.json")))
    anc = {(x, y): (f0, l0) for (x, y), f0, l0 in B.labs()}
    zero = open(os.path.join(OUT, "lo_quartus_0000.rbf"), "rb").read()
    res = json.load(open(RES)) if os.path.exists(RES) else {}
    done = {k for e in res.values() for k, v in e.get("probes", {}).items() if v.get("honoured")}
    sources = [t for t in sources if tuple(t) in anc]
    labs = sorted(anc)

    def turns(buf):
        out = []
        for w1 in next_hops(buf):
            if not w1.startswith(("R4_", "C4_")) or not legal_here(lg, buf, w1) or not m.bits(buf, w1):
                continue
            for w2 in next_hops(w1):
                kinds = (w1.split("_")[0], w2.split("_")[0])
                if kinds not in (("R4", "C4"), ("C4", "R4"), ("C4", "C4")):
                    continue
                if f"{w1}->{w2}" in done or not legal_here(lg, w1, w2) or not m.bits(w1, w2):
                    continue
                if not [w for w in corner_windows(w1, w2) if w[0] in anc]:
                    continue
                out.append((w1, w2))
        return out

    bases = []
    for k in range(16):                                  # one LE slot (buffer pair) of every source per base
        ent = []
        for sx, sy in sources:
            cands = [t for t in labs if abs(t[0] - sx) >= 5 and abs(t[1] - sy) <= 4
                     and all(abs(t[0] - s2[0]) >= 3 or abs(t[1] - s2[1]) >= 5 for s2 in sources)
                     and all(abs(t[0] - e2[3]) >= 2 or abs(t[1] - e2[4]) >= 2 for e2 in ent) and t != tuple(tree)]
            if cands:
                tx, ty = min(cands, key=lambda t: (abs(t[0] - sx), abs(t[1] - sy)))
                ent.append((sx, sy, 2 * k, tx, ty, 2 * k))
        if ent:
            bases.append(ent)
    bases = bases[:maxbases]
    print(f"{len(bases)} corner bases", flush=True)

    def win_cells(buf, lab, fr):
        f0, l0 = anc[lab]
        return area(buf, zero, lab[0], lab[1], anc, fr, (-69, 3))

    def work(ent):
        spec = "-".join(f"{sx}_{sy}_{n}_{tx}_{ty}" for sx, sy, n, tx, ty, _b in ent)
        job = xdev.Job("c10_016", f"mprobe:{spec}:0", (tree[0], tree[1], 0), "vidor")
        try:
            pr = F.Project(job, ROOT)
        except (SystemExit, Exception) as e_:            # noqa: BLE001
            return job.name, {"error": str(e_)[:200]}
        paths = {s: [F.node_name(r) for r in p] for s, p in F.nets(pr.base_rcf).items()}
        sig = {}
        for s, p in paths.items():
            if p and p[0].startswith("LE_BUFFER") and p[-1].startswith("LOCAL_INTERCONNECT"):
                for en in ent:
                    if p[0].startswith(f"LE_BUFFER_X{en[0]}_Y{en[1]}_"):
                        sig[en] = (s, p)
        rec = {"entries": [list(en) for en in ent], "mode": "corners", "probes": {}}
        opts = {}
        for en in sig:
            lst = []
            for bi in (en[2], en[2] + 1):
                buf = f"LE_BUFFER_X{en[0]}_Y{en[1]}_N0_I{bi}"
                for w1, w2 in turns(buf):
                    rest = route_from(m, lg, w2, (en[3], en[4]), (en[0], en[1]), depth=3)
                    if rest:
                        lst.append((f"{w1}->{w2}", [buf, w1] + rest))
                    if len(lst) >= 24:
                        break
            opts[en] = lst
        for k in range(max((len(v) for v in opts.values()), default=0)):
            rd = [(opts[en][k][0], (s, p, opts[en][k][1])) for en, (s, p) in sig.items() if k < len(opts[en])]
            try:
                fits, rbf = pr.force_batch([pb for _k, pb in rd], want_rbf=True)
            except Exception as e_:                      # noqa: BLE001
                fits, rbf = [(False, f"fit failed: {str(e_)[:80]}")] * len(rd), None
            for (key, pb), (ok, msg) in zip(rd, fits):
                w1, w2 = key.split("->")
                wins = [w for w in corner_windows(w1, w2) if w[0] in anc]
                rec["probes"][key] = {"honoured": bool(ok), "msg": (msg or "")[:120], "path": pb[2],
                                      "windows": [[list(lab), list(fr),
                                                   win_cells(rbf, lab, fr) if ok and rbf else None,
                                                   win_cells(pr.ident_rbf, lab, fr)] for lab, fr in wins]}
        return job.name, rec

    import concurrent.futures as cf
    t0 = time.time()
    with cf.ThreadPoolExecutor(workers) as ex:
        for name, rec in ex.map(staggered(work, workers), bases):
            res[name] = rec
            save(res)
            pr_ = rec.get("probes", {})
            print(f"{name[:60]}: {len(pr_)} probes, {sum(v['honoured'] for v in pr_.values())} honoured, "
                  f"{time.time() - t0:.0f} s", flush=True)
    return 0


def driver_groups(want: int = 3, per: int = 8, seed: int = 7, classes=None) -> list:
    """Driver campaign sources: for every position class (or those in `classes`), `want` source LABs, in groups of
    `per` that are 4+ columns or 4+ rows apart (each source's driver area reaches the two LABs below), with a tree LAB
    far from all of them."""
    import muxanalyse as MA
    anc = {(x, y) for (x, y), _f, _l in B.labs()}
    pool = collections.defaultdict(list)
    for (x, y) in sorted(anc):
        if 3 <= x <= 38 and 5 <= y <= 26 and x not in MA.SPECIAL_X and y not in MA.SPECIAL_Y:
            pool[MA.pclass(x, y)].append((x, y))
    import random
    rnd = random.Random(seed)
    picks = []
    for c in sorted(pool):
        if classes is not None and c not in classes:
            continue
        rnd.shuffle(pool[c])
        picks += pool[c][:want]
    groups = []
    while picks:
        g = []
        for p_ in list(picks):
            if all(abs(p_[0] - q[0]) >= 4 or abs(p_[1] - q[1]) >= 4 for q in g):
                g.append(p_)
                picks.remove(p_)
                if len(g) == per:
                    break
        cands = [t for t in anc if 3 <= t[0] <= 38 and 3 <= t[1] <= 26]
        tree = max(cands, key=lambda t: min(abs(t[0] - q[0]) + abs(t[1] - q[1]) for q in g))
        groups.append((tree, g))
    return groups


def main() -> int:
    a = sys.argv[1:]
    if not a:
        raise SystemExit(__doc__)
    maxp = int(a[a.index("--max") + 1]) if "--max" in a else 1000
    workers = int(a[a.index("--workers") + 1]) if "--workers" in a else 5
    a = [x for i, x in enumerate(a) if not x.startswith("--") and (i == 0 or not a[i - 1].startswith("--"))]
    if a[0] == "corners":                               # corners TREEX,TREEY S1X,S1Y ... [--bases N]
        mb = int(sys.argv[sys.argv.index("--bases") + 1]) if "--bases" in sys.argv else 16
        return run_corner([tuple(map(int, t.split(","))) for t in a[2:]], tuple(map(int, a[1].split(","))), workers, mb)
    if a[0] == "neighbours":                            # neighbours TREEX,TREEY T1X,T1Y ... [--bases N]
        mb = int(sys.argv[sys.argv.index("--bases") + 1]) if "--bases" in sys.argv else 32
        return run_nb([tuple(map(int, t.split(","))) for t in a[2:]], tuple(map(int, a[1].split(","))), workers, mb)
    if a[0] == "drivers":                               # drivers TREEX,TREEY S1X,S1Y ... [--bases N]
        mb = int(sys.argv[sys.argv.index("--bases") + 1]) if "--bases" in sys.argv else 64
        return run_drv([tuple(map(int, t.split(","))) for t in a[2:]], tuple(map(int, a[1].split(","))), workers, mb)
    if a[0] == "campaign":                              # campaign [--rounds R]: next targets by class, run, analyse
        rounds = int(sys.argv[sys.argv.index("--rounds") + 1]) if "--rounds" in sys.argv else 3
        mb = int(sys.argv[sys.argv.index("--bases") + 1]) if "--bases" in sys.argv else 200
        tg = next_targets()
        print("targets:", tg, flush=True)
        for _r in range(rounds):
            run2(tg, (12, 12), workers, mb)
            subprocess_run = __import__("subprocess").run
            subprocess_run([sys.executable, os.path.join(HERE, "mapping", "muxanalyse.py")])
        return 0
    if a[0] == "run2":                                  # run2 TREEX,TREEY T1X,T1Y ... [--bases N]
        mb = int(sys.argv[sys.argv.index("--bases") + 1]) if "--bases" in sys.argv else 10 ** 6
        return run2([tuple(map(int, t.split(","))) for t in a[2:]], tuple(map(int, a[1].split(","))), workers, mb)
    if a[0] == "run":
        sx, sy = map(int, a[1].split(","))
        return run(sx, sy, [tuple(map(int, t.split(","))) for t in a[2:]], maxp, workers)
    raise SystemExit(__doc__)


if __name__ == "__main__":
    sys.exit(main())
