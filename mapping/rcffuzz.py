#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Goal D (D-R2): routing fuzzing, Project X-Ray style: builds whose nets are forced through switches the corpus
never (or rarely) used, as new specimens for the class-pooled solver (mapping/classsolve.py).

Per build: up to N target switches u -> v that aren't verified yet, spread over the die; for each, a route from an LE
buffer to u (at most 3 hops before), through u -> v, on to a LAB line (at most 3 hops after) and into a destination
LE on an input that line feeds; accepted switches preferred for the rest of the route, no wire shared between nets.
The design (xdev "fz:" job: source LUT -> destination LUT per net, at the chosen LEs) is compiled by Quartus, then
every net is forced onto its route in one fit (RCF, the destination port asked for).  Whatever Quartus routed -
forced routes it honoured, its own where it didn't - is a valid specimen: the build's bitstream and back-annotated
routes go to the fuzz corpus (out/fuzz_corpus/, the corpus format), which classsolve.py indexes with the corpus.

  rcffuzz.py run [--builds B] [--nets N] [--workers W] [--seed S]

C10LP_FUZZ_PINS=FILE (#65): mapping/iomux.py's output; nets may start at a pin (inputs A..D moved to it, up to four
per build), for switches out of wires only I/O blocks drive.
"""
from __future__ import annotations

import collections
import json
import re
import os
import random
import sys
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping", "nextpnr")]
OUT = os.path.join(HERE, "out")
FUZZ = os.environ.get("C10LP_FUZZ", os.path.join(OUT, "fuzz_corpus"))
ROOT = os.path.join(os.environ.get("CLAUDE_JOB_DIR", OUT), "tmp", "rcffuzz")
PHYS = {0: "DATAC", 1: "DATAD", 2: "DATAB", 3: "DATAA"}
VARY = os.environ.get("C10LP_FUZZ_VARY") == "1"           # vary the hops next to the target switch (#51)             # as muxenum / flow/asm.py
HOLE = lambda p: p and 1 <= p[1] <= 9 and 14 <= p[2] <= 20            # the LAB grid's hole and its border rows
# targets next to the hole too (2026-12-13): goal D solves those switches in "+hole" classes of their own, so fuzz
# builds there are useful now (C10LP_FUZZ_NO_HOLE=1: the old exclusion)
HOLE_OK = os.environ.get("C10LP_FUZZ_NO_HOLE") != "1"


_LABSET = None


def _labset() -> set:
    """The die's real LAB positions (basegen.labs(): rows 1..28 of the LAB columns, the LAB-less block left out)."""
    global _LABSET
    if _LABSET is None:
        import basegen
        _LABSET = {p for p, _f, _r in basegen.labs()}
    return _LABSET


class Planner:
    def __init__(self):
        import strictgap as SG
        self.SG = SG
        # every LAB of the die (the review's D7: X0-33 / Y0-26 left out X35, X39, X40, Y27, Y28, classes of their own)
        # u -> [(v, 0 accepted / 1 not)]; C10LP_PLAN_JOBS (default 8) LAB chunks in parallel, same result (#61)
        self.g = SG.graph(set(SG.labs), jobs=int(os.environ.get("C10LP_PLAN_JOBS", "8")))
        # C10LP_FUZZ_AVOID=FILE (mapping/existence.py's output, run without --only): hops Quartus refused in a forced
        # path and never routed are left out of the graph, so routes to edge targets don't fail on the way (r3-136:
        # 786,241 refusals, none at a target, only 3,205 of 13,436 targets reached)
        # #94: the PIPs Quartus is recorded refusing (lib/refused.py) are never planned (C10LP_FUZZ_REFUSED=1 keeps them,
        # for a deliberate re-test)
        if os.environ.get("C10LP_FUZZ_REFUSED") != "1":
            import refused as _refused
            rp = {tuple(h.split("->")) for h in _refused.pips()}
            self.g = {u: [(v, c) for v, c in vs if (u, v) not in rp] for u, vs in self.g.items()}
            print(f"planner: {len(rp)} PIPs Quartus is recorded refusing left out (#94)", flush=True)
        if os.environ.get("C10LP_FUZZ_AVOID"):
            bad = {tuple(h.split("->")) for h in json.load(open(os.environ["C10LP_FUZZ_AVOID"])).get("refused", {})}
            self.g = {u: [(v, c) for v, c in vs if (u, v) not in bad] for u, vs in self.g.items()}
            print(f"avoiding {len(bad)} refused hops", flush=True)
        # C10LP_FUZZ_LONG=FILE (#59, mapping/longseen.py): R24 / C16 hops Quartus has routed, as edges (cost by
        # certification), so forced paths can go through long wires; without it the graph has none (r3-158)
        if os.environ.get("C10LP_FUZZ_LONG"):
            g2 = collections.defaultdict(list, {u: list(vs) for u, vs in self.g.items()})
            n_ = 0
            for h in json.load(open(os.environ["C10LP_FUZZ_LONG"])):
                u, v = h.split("->")
                if not (SG.S.parse(u) and SG.S.parse(v)) or any(v == x for x, _c in g2.get(u, ())):
                    continue
                pv_ = SG.S.parse(v)
                if pv_[0] == "LOCAL_INTERCONNECT" and (pv_[1], pv_[2]) not in SG.labs:
                    continue                             # a line outside the LAB grid (row 0) feeds no LE (r3-162)
                g2[u].append((v, 0 if not SG.st.status(u, v).startswith("not") else 1))
                n_ += 1
            self.g = dict(g2)
            print(f"long wires: {n_} R24 / C16 hops added", flush=True)
        # C10LP_FUZZ_ROUTED=1 (D1 tail, 2026-12-18): every hop Quartus routed in the corpus index as an edge (cost 1): the
        # graph holds only switches the model prices, so a wire whose drivers aren't priced had no way in (5,421 of
        # r3-173's 5,620 existence targets; reach 19 -> 41 of 400 sampled with this)
        # C10LP_FUZZ_ROUTED_FILE=FILE (benny, border probes 2026-12-30): the same edges from a JSON list of "u->v" hops
        # (e.g. extracted once from the corpus .route.json files), without loading the corpus index (~17 GB) per process
        if os.environ.get("C10LP_FUZZ_ROUTED") == "1" or os.environ.get("C10LP_FUZZ_ROUTED_FILE"):
            g3 = collections.defaultdict(list, {u: list(vs) for u, vs in self.g.items()})
            have_ = {(u, v) for u, vs in g3.items() for v, _c in vs}
            if os.environ.get("C10LP_FUZZ_ROUTED_FILE"):
                hops_src = [[tuple(h.split("->")) for h in json.load(open(os.environ["C10LP_FUZZ_ROUTED_FILE"]))]]
            else:
                import classsolve as CS_
                hops_src = CS_.load_index()["hops"]
            for hs in hops_src:
                for a_, b_ in hs:
                    if (a_, b_) not in have_:
                        have_.add((a_, b_))
                        g3[a_].append((b_, 1))
            self.g = dict(g3)
        # C10LP_FUZZ_TRANSLATE=1 (#63, 2026-12-18): a target whose source wire has no known driver gets candidate drivers
        # translated from the same wire type and index elsewhere (every known edge's relative offset).  They are only
        # candidates (cost 1): a forced build honours them (the driver and the target exist) or refuses them.  On the 400
        # targets no route reached before: 263 reachable
        if os.environ.get("C10LP_FUZZ_TRANSLATE") == "1":
            import re as re_
            NODE_ = re_.compile(r"(\w+?)_X(\d+)_Y(\d+)_N0_I(\d+)$")
            rel_ = collections.defaultdict(set)
            for a_, vs_ in self.g.items():
                ma_ = NODE_.match(a_)
                if not ma_:
                    continue
                for b_, _c in vs_:
                    mb_ = NODE_.match(b_)
                    if mb_:
                        rel_[(mb_[1], int(mb_[4]))].add((ma_[1], int(ma_[4]), int(ma_[2]) - int(mb_[2]), int(ma_[3]) - int(mb_[3])))
            driven_ = {b_ for vs_ in self.g.values() for b_, _c in vs_}
            nodes_ = set(self.g) | driven_
            g4 = collections.defaultdict(list, {u_: list(vs_) for u_, vs_ in self.g.items()})
            n_ = 0
            for u_, vs_ in list(self.g.items()):
                for v_, _c in vs_:
                    for w_ in (u_,):
                        if w_ in driven_:
                            continue
                        mw_ = NODE_.match(w_)
                        if not mw_:
                            continue
                        x_, y_ = int(mw_[2]), int(mw_[3])
                        for t_, i_, dx_, dy_ in rel_.get((mw_[1], int(mw_[4])), ()):
                            a_ = f"{t_}_X{x_ + dx_}_Y{y_ + dy_}_N0_I{i_}"
                            if a_ in nodes_ and not any(x == w_ for x, _c2 in g4.get(a_, ())):
                                g4[a_].append((w_, 1))
                                n_ += 1
                    driven_.add(u_)                       # (each undriven source handled once)
            self.g = dict(g4)
            print(f"translated candidate drivers: {n_} edges", flush=True)
        # C10LP_FUZZ_PINS=FILE (#65, Karl 2026-12-19: edge switches probed Quartus-side): mapping/iomux.py's output; each
        # honoured IO_DATAIN -> wire becomes an edge, and a net may start at a pin (its I/O block): a forced route
        # pin -> I/O block -> ... -> u -> v -> a line of a source LUT's LAB, on input A..D moved to that pin
        self.pin_of_io = {}
        if os.environ.get("C10LP_FUZZ_PINS"):
            g5 = collections.defaultdict(list, {u: list(vs) for u, vs in self.g.items()})
            n_ = 0
            import xdev as X_
            taken_ = set(X_.VIDOR_PINS.values())          # the design's own pins can't take a moved input (r3-208)
            for r_ in json.load(open(os.environ["C10LP_FUZZ_PINS"])).values():
                if r_.get("honoured") and not r_.get("control") and r_["pin"] not in taken_:
                    self.pin_of_io.setdefault(r_["io"], r_["pin"])
                    if not any(x == r_["wire"] for x, _c in g5.get(r_["io"], ())):
                        g5[r_["io"]].append((r_["wire"], 0))
                        n_ += 1
            self.g = dict(g5)
            print(f"pin sources: {len(self.pin_of_io)} I/O blocks, {n_} edges into the fabric", flush=True)
        # C10LP_FUZZ_TARGET_EDGES=1 (#56, 2026-12-26): the C10LP_FUZZ_TARGETS switches themselves become edges (cost 1),
        # so a target the model doesn't price (the D1 tail's blocking keys: no code yet) can be planned; every target is a
        # switch Quartus is seen to use, and a forced build honours it or refuses it, as with any other probe
        if os.environ.get("C10LP_FUZZ_TARGET_EDGES") == "1" and os.environ.get("C10LP_FUZZ_TARGETS"):
            g5 = collections.defaultdict(list, {u: list(vs) for u, vs in self.g.items()})
            have5 = {(u, v) for u, vs in g5.items() for v, _c in vs}
            n5 = 0
            for h in json.load(open(os.environ["C10LP_FUZZ_TARGETS"])):
                u, v = h.split("->")
                if (u, v) not in have5:
                    g5[u].append((v, 1))
                    n5 += 1
            self.g = dict(g5)
            print(f"target edges: {n5} target switches added to the graph", flush=True)
        self.rg = collections.defaultdict(list)
        for u, vs in self.g.items():
            for v, c in vs:
                self.rg[v].append((u, c))
        dw = json.load(open(os.path.join(OUT, "limux_dw.json")))
        self.li = {k for k in (dw.get("codes", dw) if isinstance(dw, dict) else dw) if k.startswith("LI|")}
        self.targets = [(u, v) for u, vs in self.g.items() for v, c in vs
                        if c and (HOLE_OK or (not HOLE(SG.S.parse(u)) and not HOLE(SG.S.parse(v))))]
        # C10LP_FUZZ_TARGETS=FILE (a JSON list of "u->v"): fuzz exactly these switches instead (the existence campaign,
        # 2026-12-14: goal-D certified switches at positions where the hop was never routed; mapping/existtargets.py)
        if os.environ.get("C10LP_FUZZ_TARGETS"):
            want = {tuple(h.split("->")) for h in json.load(open(os.environ["C10LP_FUZZ_TARGETS"]))}
            have = {(u, v) for u, vs in self.g.items() for v, _c in vs}
            self.targets = sorted(want & have)
        # by class key (the solver pools per key: about 6 specimens per key, not per position, are needed)
        import classsolve as CS
        import muxanalyse as MA
        self.bykey = collections.defaultdict(list)
        for u, v in self.targets:
            k = CS.key_of(u, v, SG.st.anc, MA)
            if k:
                self.bykey[k].append((u, v))

    def _bfs(self, start, adj, goal, used, depth=3, rnd=None):
        """Shortest (accepted hops first) path from start to a node satisfying goal, at most depth hops, avoiding used;
        ties broken at random (rnd), so one key's specimens don't all share the same neighbouring hops (review D7: the
        deterministic search made correlated specimens, the companion confound of D3)."""
        if goal(start):                                  # a hop from an LE buffer: the path starts there (before,
            return [start]                               # start was never tested: LE-driver hops couldn't be planned)
        best = {start: (0, [start])}
        frontier = [start]
        found = None
        for _d in range(depth):
            nxt = []
            if rnd:
                rnd.shuffle(frontier)
            for n in frontier:
                cost, path = best[n]
                nb = list(adj.get(n, ()))
                if rnd:
                    rnd.shuffle(nb)
                for m, c in nb:
                    if m in used or m in path:
                        continue
                    if m not in best or best[m][0] > cost + c:
                        best[m] = (cost + c, path + [m])
                        nxt.append(m)
                        if goal(m) and (found is None or best[m][0] < best[found][0] or
                                        (rnd and best[m][0] == best[found][0] and rnd.random() < 0.5)):
                            found = m
            frontier = nxt
            if found is not None:
                return best[found][1]
        return None

    def _side(self, start, adj, goal, used, rnd):
        """A path from start to goal; with C10LP_FUZZ_VARY=1 (#51, Kepler) its first hop is drawn at random among all of
        start's neighbours, not only those on a shortest path, so the specimens of a switch with one or two positions
        reach it (and leave it) by different hops and a neighbour's cells can be told from its own."""
        if VARY and not goal(start):
            nb = [m for m, _c in adj.get(start, ()) if m not in used and m != start]
            rnd.shuffle(nb)
            for m in nb[:4]:
                rest = self._bfs(m, adj, goal, used | {start}, depth=2, rnd=rnd)
                if rest:
                    return [start] + rest
            return None
        return self._bfs(start, adj, goal, used, rnd=rnd)

    def pin_net(self, u, v, used, used_le, rnd, pins_used):
        """#65: a net from a pin (its I/O block) through u -> v to a local line that feeds a free input port of a new
        source LUT in that line's LAB: (path, pin, src LE, dst LE, port) or None."""
        S = self.SG.S
        back = self._side(u, self.rg, lambda n: n in self.pin_of_io and self.pin_of_io[n] not in pins_used, used, rnd)
        if not back:
            return None
        pre = back[::-1]                                  # IO_DATAIN ... u
        post = [v] if v.startswith("LOCAL_INTERCONNECT") else \
            self._side(v, self.g, lambda n: n.startswith("LOCAL_INTERCONNECT"), used | set(pre), rnd)
        if not post:
            return None
        path = pre + post
        if len(set(path)) != len(path) or any(n in used for n in path):
            return None
        pl = S.parse(path[-1])
        if (pl[1], pl[2]) not in self.SG.labs:
            return None
        for n in range(0, 26, 2):
            le = (pl[1], pl[2], n)
            if le in used_le:
                continue
            ports = [q for q in range(4) if f"LI|{pl[3]}|{q}|{(n // 2) % 2}" in self.li]
            if ports and (pl[1], pl[2]) in _labset():           # a real LAB (benny, 30 Dec: not the I/O row)
                dst = next(((pl[1], pl[2], m) for m in range(0, 26, 2) if (pl[1], pl[2], m) not in used_le | {le}), None)
                if dst:
                    return path, self.pin_of_io[path[0]], le, dst, ports
        return None

    def net(self, u, v, used, used_le, rnd):
        S = self.SG.S
        # the source must be an LE buffer of a usable slot (not 26 / 30, refused below): searching for any LE buffer
        # found one of those first and gave up on 90 of 400 D1 tail targets (#63)
        bad_slots = () if os.environ.get("C10LP_FUZZ_ALLSLOTS") == "1" else (26, 30)
        back = self._side(u, self.rg, lambda n: n.startswith("LE_BUFFER") and (lambda i: i - i % 2 not in bad_slots)(
            int(n.rsplit("_I", 1)[1])), used, rnd)
        if not back:
            return None
        pre = back[::-1]                                  # LE_BUFFER ... u
        if v.startswith("LOCAL_INTERCONNECT"):
            post = [v]
        else:
            fw = self._side(v, self.g, lambda n: n.startswith("LOCAL_INTERCONNECT"), used | set(pre), rnd)
            if not fw:
                return None
            post = fw
        path = pre + post
        if len(set(path)) != len(path) or any(n in used for n in path):
            return None
        pb, pl = S.parse(path[0]), S.parse(path[-1])
        # both ends must be real LABs (benny, 30 Dec: the I/O row has local lines but no LABs; a LUT placed at
        # LCCOMB_X6_Y0 made 162 builds of one probe batch fail in the fitter, 171016 "illegal location assignment")
        if (pl[1], pl[2]) not in _labset() or (pb[1], pb[2]) not in _labset():
            return None
        src_le = (pb[1], pb[2], pb[3] - pb[3] % 2)
        # slots 26 / 30 as sources: excluded since the fuzzer's first version (28da53f, no reason recorded);
        # C10LP_FUZZ_ALLSLOTS=1 (2026-12-20) tests them: 2,792 never-seen certified switches start there
        if src_le in used_le or src_le[2] in bad_slots:
            return None
        # the destination LE in the line's LAB, on an input the line feeds at that slot's parity
        opts = []
        for n in range(0, 26, 2):
            le = (pl[1], pl[2], n)
            if le in used_le or le == src_le:
                continue
            ports = [q for q in range(4) if f"LI|{pl[3]}|{q}|{(n // 2) % 2}" in self.li]
            if ports:
                opts.append((le, PHYS[ports[0]]))
        if not opts:
            return None
        dst_le, port = rnd.choice(opts)
        return path, src_le, dst_le, port

    def plan(self, nets, rnd, want=None):
        # one instance per class key, keys in random order (every build spreads over as many keys as possible)
        if want:
            pool = list(want)
        else:
            keys = list(self.bykey)
            rnd.shuffle(keys)
            pool = [rnd.choice(self.bykey[k]) for k in keys]
        rnd.shuffle(pool)
        used, used_le, out = set(), set(), []
        for u, v in pool:
            if len(out) >= nets:
                break
            r = self.net(u, v, used, used_le, rnd)
            if r:
                path, src_le, dst_le, port = r
                used |= set(path)
                used_le |= {src_le, dst_le}
                out.append((u, v, path, src_le, dst_le, port))
            elif self.pin_of_io and len(self.pins_free(out)) > 0:
                r = self.pin_net(u, v, used, used_le, rnd, {p_[6] for p_ in out if len(p_) > 6})
                if r:
                    path, pin, src_le, dst_le, ports = r
                    used |= set(path)
                    used_le |= {src_le, dst_le}
                    # (u, v, path, src, dst, port, pin, input): the forced net is input A..D (the first free one;
                    # Quartus permutes LUT inputs, so any physical port the line feeds will do), moved to the pin
                    out.append((u, v, path, src_le, dst_le, PHYS[ports[0]], pin, self.pins_free(out)[0]))
        return out

    @staticmethod
    def pins_free(out):
        return [c for c in "ABCD" if c not in {p_[7] for p_ in out if len(p_) > 7}]


def build(plan, seed):
    import rcfforce as F
    import xdev
    if not plan:
        # no target reachable from an LE through the planner's graph (r3-231: the 161 hole-edge suspects, whose source
        # wires have no driver in it): say so instead of failing in xdev on an empty net list
        return {"seed": seed, "error": "no plan: no target reachable"}
    mk = xdev.FZ_MASKS.index("6969")
    # a pin net's source LUT gets mask 6969 (all four inputs used, so the moved input reaches it: #65)
    spec = "-".join(f"{p_[3][0]}_{p_[3][1]}_{p_[3][2]}_{p_[4][0]}_{p_[4][1]}_{p_[4][2]}"
                    + (f"_{mk}_{'ABCD'.index(p_[7])}" if len(p_) > 7 else "") for p_ in plan)
    moved = [f"{p_[7]}-{p_[6]}" for p_ in plan if len(p_) > 7]
    job = xdev.Job("c10_016", f"fz:{seed}:{spec}", (10, 10, 0), "vidor+" + ",".join(moved) if moved else "vidor")
    try:
        pr = F.Project(job, ROOT)
    except (SystemExit, Exception) as e:                 # noqa: BLE001
        import traceback
        tb = traceback.extract_tb(e.__traceback__)[-1] if e.__traceback__ else None
        where = f" [{os.path.basename(tb.filename)}:{tb.lineno}]" if tb else ""
        return {"seed": seed, "error": f"base: {str(e)[:160]}{where}"}
    brs = F.branches(pr.base_rcf)
    probes, tags = [], []
    rec_path = {}                                        # probe index -> the path as written (pin nets: #65)
    for i, p_ in enumerate(plan):
        u, v, path, port = p_[0], p_[1], p_[2], p_[5]
        if len(p_) > 7:                                  # #65: input p_[7] on its pin, the branch into src i's LUT
            sig = f"{p_[7]}~input"
            # the RCF names a branch's destination by the LUT's output net (dest = ( s[i], DATAD )), not its instance
            br = [b for b in brs.get(sig, ()) if str(b[1][0]) == f"s[{i}]"]
            if len(br) != 1:
                continue
            # the forced route is the planned path without its IO_DATAIN node (branches() leaves the I/O block's RCF line
            # out, and force_batch keeps it in place where the base route has it).  "rcf error at hop K" counts the
            # written block's lines, so the recorded path (forced_path below) starts with IO_DATAIN exactly when the
            # base block does (iomux r3-208: hop 1 with the line, hop 0 without, both the I/O block -> wire hop)
            new_ = path[1:] if path[0].startswith("IO_DATAIN") else path
            m_ = re.search(rf"signal_name = {re.escape(sig)} {{\n\s*(\S+)", pr.base_rcf)
            has_io = bool(m_ and m_[1].startswith("IO_DATAIN"))
            probes.append((sig, br[0][0], new_, port))
            rec_path[len(probes) - 1] = ([path[0]] if has_io and path[0].startswith("IO_DATAIN") else []) + new_
            tags.append(f"{u}->{v}")
            continue
        sig = f"s[{i}]" if f"s[{i}]" in brs else None    # net i is s[i] (the RCF names cells by output net, d[i])
        if sig is None or len(brs[sig]) != 1:
            continue
        probes.append((sig, brs[sig][0][0], path, port))
        tags.append(f"{u}->{v}")
    if not probes:
        return {"seed": seed, "error": "no net matched"}
    try:
        fits, rbf = pr.force_batch(probes, want_rbf=True)
    except (SystemExit, Exception) as e:                 # noqa: BLE001  (r3-261: a corrupt .sof made quartus_cpf raise SystemExit)
        return {"seed": seed, "error": f"fit: {str(e)[:160]}"}
    if not rbf:
        return {"seed": seed, "error": "no bitstream"}
    routes = getattr(pr, "last_routes", None)
    if not routes:
        return {"seed": seed, "error": "no back-annotated routes"}
    name = job.name
    os.makedirs(FUZZ, exist_ok=True)
    open(os.path.join(FUZZ, name + ".rbf"), "wb").write(rbf)
    paths = {f"{sg}#{k}": [[n] for n in res] for sg, bl in routes.items() for k, (res, _dst) in enumerate(bl)}
    # "forced_msg": honoured / rerouted / "rcf error at hop K" (K = the resource's index in the forced path): an RCF error
    # pins a refusal to one hop, the existence oracle (the user's OK, 2026-12-14: pass / fail per hop and position)
    json.dump({"job": name, "paths": paths, "forced": dict(zip(tags, [bool(ok) for ok, _m in fits])),
               "forced_msg": dict(zip(tags, [m for _ok, m in fits])),
               "forced_path": dict(zip(tags, [rec_path.get(j, p_[2]) for j, p_ in enumerate(probes)]))},
              open(os.path.join(FUZZ, name + ".route.json"), "w"))
    return {"seed": seed, "nets": len(probes), "honoured": sum(bool(ok) for ok, _m in fits)}


def main() -> int:
    a = sys.argv[1:]
    if not a or a[0] != "run":
        raise SystemExit(__doc__)
    opt = lambda k, d: int(a[a.index(k) + 1]) if k in a else d
    builds, nets, workers, seed = opt("--builds", 4), opt("--nets", 60), opt("--workers", 4), opt("--seed", 1)
    P = Planner()
    print(f"{len(P.targets)} unverified switches{'' if HOLE_OK else ' (outside the hole)'} in {len(P.bykey)} class keys to fuzz", flush=True)
    plans = []
    for b in range(builds):
        rnd = random.Random(seed * 100003 + b)
        plans.append((P.plan(nets, rnd), seed * 100003 + b))
    print(f"planned {builds} builds, {sum(len(p) for p, _s in plans)} nets", flush=True)
    st = collections.Counter()
    with ThreadPoolExecutor(workers) as ex:
        for r in ex.map(lambda ps: build(*ps), plans):
            st["builds"] += 1
            if "error" in r:
                st["errors"] += 1
                print("  error:", r["error"], flush=True)
            else:
                st["nets"] += r["nets"]; st["honoured"] += r["honoured"]
            print(f"  {dict(st)}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
