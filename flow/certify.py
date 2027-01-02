#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Certify or refuse a routed design without Quartus: is every hop priced from strong evidence?

Every hop of our route (out/ypnr_TOP.rcf) is priced by lib/switchmodel.py, which records the source and the table key
(Model.why, Model.whykey).  A hop is backed by:
  key       its table key was used in Quartus's corpus builds (out/corpus_keys.json, mapping/corpusledger.py) at >= 3
            positions, >= 5 times, at least once with no other hop sharing its cells, and never contradicted;
  hop       an absolute entry (an exact per-position solve, a correction) confirmed alone at this very position;
  verified  the ledger (out/verified_hops.json): this hop with these cells, alone, in a design exact against Quartus;
and never contradicted at this position in the corpus (out/corpus_hops.json); and, except for the die-wide rules, its
switch is legal here: its legality key (mapping/legality.py) seen legal in Quartus's routes, never refused.  Not graded here: the clock tree, LAB
control (die-wide rules), the pin path library's hops (Quartus's own corpus routes).  Hops into or out of an M9K or
a multiplier are weak for now (their taps aren't scored yet).
A design is certified when no hop is weak.  The claim to test: a certified design is exact against Quartus's forced
build.  Exit 0 if certified.

  certify.py TOP            (after nextpnr/npnr_io.py; reads out/ypnr_TOP.rcf)
  certify.py --record TOP   (after an exact Quartus cross-check of TOP: add its hops to the ledger)
  certify.py --strict TOP   (goal C: every hop a proven rule or a switch measured at this position)
"""
from __future__ import annotations

import collections
import os
import re
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # the repo root
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping")]
import rcfforce as F  # noqa: E402
import switchmodel as S  # noqa: E402

# key-level evidence from Quartus's corpus (mapping/corpusledger.py, 12,611 builds): a hop is backed when its table key
# was used at >= KEY_POS distinct positions, >= KEY_USES times, at least once with no other hop sharing its cells, and
# never contradicted; and this hop itself was never contradicted in the corpus
KEY_USES, KEY_POS = 5, 3
OTHER = {("GLOBAL_CLK_H", "GLOBAL_CLK_V"), ("GLOBAL_CLK_V", "SCLK_TO_ROWCLK_BUF"), ("SCLK_TO_ROWCLK_BUF", "LAB_CLK"),
         ("LAB_CLK", "BLK_CLK_BUF"), ("LOCAL_INTERCONNECT", "LAB_CONTROL_MUX")}
BLOCKS = ("DSP_BUFFER", "M4K_BUFFER", "BLOCK_INPUT_MUX", "DSP_", "M9K")
_EV = {}


def evidence():
    if not _EV:
        import json
        for k, f in (("hops", "corpus_hops_min.json"), ("keys", "corpus_keys.json")):
            p = os.path.join(HERE, "out", f)             # hops: the contradicted ones and confirmed absolute entries
            _EV[k] = json.load(open(p)) if os.path.exists(p) else {}
    return _EV


DKEYS = os.path.join(HERE, "out", "design_keys.json")


def key_evidence(name: str) -> dict:
    """A table key's evidence: Quartus's corpus (out/corpus_keys.json) plus the stress-test designs cross-checked by
    Quartus (out/design_keys.json: alone uses in exact designs, contradictions in differing ones)."""
    import json
    ev = evidence()
    if "dkeys" not in ev:
        ev["dkeys"] = json.load(open(DKEYS)) if os.path.exists(DKEYS) else {}
    c, d = ev["keys"].get(name) or {}, ev["dkeys"].get(name) or {}
    return {"ok": c.get("ok", 0) + len(d.get("pos", [])), "bad": c.get("bad", 0) + d.get("bad", 0),
            "pos": c.get("pos", 0) + len(d.get("pos", [])), "ok_alone": c.get("ok_alone", 0) + len(d.get("pos", []))}


def record_keys(top: str, wrong: list | None = None) -> None:
    """After a Quartus cross-check of TOP: exact (wrong None) -> each key used alone gains this position; differing ->
    the keys of the hops the cross-check corrected (wrong: node pairs) are contradicted."""
    import json
    c = json.load(open(os.path.join(HERE, "out", f"certify_{top}.json")))
    d = json.load(open(DKEYS)) if os.path.exists(DKEYS) else {}
    if wrong is None:
        cells = {h: [tuple(x) for x in cl] for h, cl in c["cells"].items() if cl}
        use = collections.Counter(x for cl in cells.values() for x in set(cl))
        for h, cl in cells.items():
            k = c.get("keys", {}).get(h)
            if k and all(use[x] == 1 for x in cl):
                e = d.setdefault(k, {"pos": [], "bad": 0, "bad_in": []})
                if h not in e["pos"]:
                    e["pos"].append(h)
    else:
        for h in wrong:
            k = c.get("keys", {}).get(h)
            if k:
                e = d.setdefault(k, {"pos": [], "bad": 0, "bad_in": []})
                e["bad"] += 1
                e["bad_in"].append(f"{top}: {h}")
    json.dump(d, open(DKEYS, "w"), separators=(",", ":"))


RULES = ("r4r4", "r4drv", "lfb")                     # die-wide rules: legality is part of the rule (0 contradictions)


def keytag(tag) -> str:
    """The source name a key's evidence is pooled under: without the instance count, and without "+shift" (the column
    frame shift before the clock spine is its own rule, 0 contradictions in the corpus since 2026-12-01)."""
    return re.sub(r"[0-9]+$", "", str(tag).replace("+shift", ""))


def legal(u: str, v: str) -> bool:
    """The switch exists here: its legality key (mapping/legality.py, out/legality.json) was seen legal in Quartus's
    routes and never refused (rd1824: a key-backed C4 -> C4 hop Quartus refused)."""
    import json
    ev = evidence()
    if "legal" not in ev:
        p = os.path.join(HERE, "out", "legality.json")
        ev["legal"] = {k: (e["key"], set(e["legal"]), set(e["refused"]))
                       for k, e in (json.load(open(p)).items() if os.path.exists(p) else [])}
    import legality as LG
    kp, _a, _b = LG.kindpair(u, v)
    if kp not in ev["legal"]:
        return True                                  # kinds outside the routing fabric (pads, clock, LE inputs)
    name, ok, bad = ev["legal"][kp]
    k = LG.keyof(name, u, v)
    return k in ok and k not in bad


def backed(u: str, v: str, tag, key) -> str | None:
    """Why the hop is backed by the corpus ("key", "hop"), or None."""
    if tag is None:
        return None
    if str(tag).replace("+shift", "") not in RULES and not legal(u, v):
        return None
    ev = evidence()
    h = ev["hops"].get(f"{u}->{v}")
    if h and h["bad"]:
        return None                                  # contradicted at this very position
    k = key_evidence(f"{keytag(tag)}#{key}")
    if not k["bad"] and k["ok"] >= KEY_USES and k["pos"] >= KEY_POS and k["ok_alone"] >= 1:
        return "key"
    if h and h["ok_alone"] >= 1 and str(tag).startswith(("solve", "fix")):
        return "hop"                                 # an absolute entry, confirmed alone at this position
    return None


def kind(n: str) -> str:
    return re.sub(r"_X\d+.*", "", n)


LEDGER = os.path.join(HERE, "out", "verified_hops.json")


def verified(led: dict, u: str, v: str, cells) -> bool:
    e = led.get(f"{u}->{v}")
    return bool(e and cells is not None and sorted(map(list, cells)) == e["cells"]
                and e.get("alone") and not e.get("conflict"))
    # "alone" required (in some exact design no other hop shared a cell with it): two designs aren't enough; rd1608's
    # R4 -> C4 turn was verified in 3 designs, each with the C4's continuation setting 2 of its cells, and wrong alone


def record(top: str, path: str = LEDGER) -> int:
    """After a design came out exact against Quartus's forced build: add its priced hops to the ledger."""
    import json
    c = json.load(open(os.path.join(HERE, "out", f"certify_{top}.json")))
    led = json.load(open(path)) if os.path.exists(path) else {}
    cells = {h: [tuple(x) for x in cl] for h, cl in c["cells"].items() if cl}
    use = collections.Counter(x for cl in cells.values() for x in set(cl))
    n = 0
    for h, cl in cells.items():
        alone = all(use[x] == 1 for x in cl)
        e = led.get(h)
        if e and e["cells"] != sorted(map(list, cl)):
            e["conflict"] = True                     # other cells verified before: keep the first, mark it
            continue
        e = led.setdefault(h, {"cells": sorted(map(list, cl)), "designs": []})
        if top not in e["designs"]:
            e["designs"].append(top)
            n += 1
        e["alone"] = e.get("alone", False) or alone
    json.dump(led, open(path, "w"), separators=(",", ":"))
    return n


def grade(top: str, m: S.Model | None = None) -> dict:
    """{"certified": bool, "weak": [(u, v, tag)], "tags": Counter, "hops": {(u, v): tag}, "cells": {(u, v): bits}}"""
    import json
    m = m or S.Model()
    led = json.load(open(LEDGER)) if os.path.exists(LEDGER) else {}
    lib = json.load(open(os.path.join(HERE, "out", "iopaths.json")))
    libhops = {(a, b) for k in ("input", "output") for p in lib[k].values() for a, b in zip(p, p[1:])}
    rcf = open(os.path.join(HERE, "out", f"ypnr_{top}.rcf")).read()
    hops = {}
    for _s, bl in F.branches(rcf).items():
        for p, _d in bl:
            for u, v in zip(p, p[1:]):
                hops[(u, v)] = None
    weak, tags, cells, keys = [], collections.Counter(), {}, {}
    for (u, v) in hops:
        if (u, v) in libhops:
            hops[(u, v)] = "iolib"
            tags["iolib"] += 1
            continue
        io = re.search(r"_X(\d+)_Y(\d+)_", v)
        if (kind(u), kind(v)) in OTHER or (kind(v) == "BLOCK_INPUT_MUX" and io
                                            and (int(io[2]) in (0, 29) or int(io[1]) in (0, 41))):
            # the output pin's block input (an I/O block): the pin path library, Quartus's own corpus routes
            hops[(u, v)] = "other"
            tags["other"] += 1
            continue
        try:
            b = m.bits(u, v)
        except Exception:                                # noqa: BLE001  (a node outside the model)
            b = None
        tag = m.why.get((u, v)) if b is not None else None
        why = backed(u, v, tag, m.whykey.get((u, v))) if b is not None else None
        if any(x.startswith(BLOCKS) for x in (u, v)):
            tag, why = f"block:{tag}", None
        cells[(u, v)] = b
        keys[(u, v)] = f"{keytag(m.why.get((u, v)))}#{m.whykey.get((u, v))}" if b else None
        if why:
            tag = f"{why}:{tag}"
        elif verified(led, u, v, b):
            tag = f"verified:{tag}"
        hops[(u, v)] = tag
        tags[re.sub(r"\d+$", "", str(tag))] += 1
        if not str(tag).startswith(("key:", "hop:", "verified:")):
            weak.append((u, v, tag))
    return {"certified": not weak, "weak": weak, "tags": tags, "hops": hops, "cells": cells, "keys": keys}


# Kepler on #80 (2026-12-26): C10LP_FUZZ_TARGET_EDGES adds seen-used, unpriced PIPs to the fuzz planner's graph; it is
# for aimed fuzz builds only and must never be set where a bitstream is certified or validated
if os.environ.get("C10LP_FUZZ_TARGET_EDGES") == "1":
    raise SystemExit("certify: C10LP_FUZZ_TARGET_EDGES=1 is set (fuzz planning only); unset it before certifying")
# #93 (Karl, 2026-12-27, option (a); Kepler's condition): the developer flow (make design DEV_UNCERTIFIED=1: the
# uncertified model, hard blocks for goal F) never yields a certificate, even by accident
if os.environ.get("C10LP_DEV_UNCERTIFIED") == "1":
    raise SystemExit("certify: C10LP_DEV_UNCERTIFIED=1 is set (the developer flow); its files are never certified")


class Strict:
    """Goal C (criterion C1), per hop: a proven rule (r4r4, r4drv, lfb: die-wide, 0 contradictions; the clock tree,
    LAB control and the pin path library are graded by the caller) or a switch measured at this very position
    (out/measured_sel.json) or for its position class (line selects / neighbour links: the target LAB's class;
    drivers: the source LAB's; corners: their driver LAB's), whose measured cells are exactly the assembler's.
    Used by strict() for a routed design and by the strict chip database (nextpnr/c10lp_arch_gen.py, C10LP_STRICT)."""

    _OBSERVED = None

    @staticmethod
    def observed() -> set:
        """The hops Quartus is seen to use (every committed existence file), loaded once."""
        if Strict._OBSERVED is None:
            import glob
            import gzip
            import json
            obs = set()
            for f in glob.glob(os.path.join(HERE, "docs", "goal_d", "existence*.json*")):
                obs |= set(json.load(gzip.open(f) if f.endswith(".gz") else open(f)).get("exists", []))
            Strict._OBSERVED = obs
        return Strict._OBSERVED

    _VALIDATED = None

    @staticmethod
    def entry_positions() -> dict:
        """{key: [target positions]} outside the entries' own, where a switch of that key has evidence of its own (docs/goal_d/existence_entrypos.json.gz)."""
        import gzip
        import json
        return json.load(gzip.open(os.path.join(HERE, "docs", "goal_d", "existence_entrypos.json.gz")))["positions"]

    @staticmethod
    def validated() -> set:
        """The hops used in Quartus-identical certified designs (docs/goal_d/existence_validation.json.gz), loaded once."""
        if Strict._VALIDATED is None:
            import gzip
            import json
            p = os.path.join(HERE, "docs", "goal_d", "existence_validation.json.gz")
            Strict._VALIDATED = set(json.load(gzip.open(p)).get("exists", [])) if os.path.exists(p) else set()
        return Strict._VALIDATED

    _ASSOC = None

    @staticmethod
    def assoc_held_set() -> set:
        """The exact hops held (out/assoc_hold.json "held"), goal D only, loaded once per setting.  A static method
        since #107 step 2: the walk cache (lib/stwalk.py) diffs this set between two table states."""
        import json
        env_ = (os.environ.get("C10LP_GOALD"), os.environ.get("C10LP_RIM_RULE"))
        if Strict._ASSOC is not None and Strict._ASSOC[0] == env_:
            return Strict._ASSOC[1]
        if env_[0] != "1":
            Strict._ASSOC = (env_, set())
            return Strict._ASSOC[1]
        p = os.path.join(HERE, "out", "assoc_hold.json")
        if not os.path.exists(p):
            raise SystemExit("out/assoc_hold.json is missing: strict certification refuses to run without it")
        d = json.load(open(p)) or {}
        held = set(d.get("held", {}))
        # #102: a hold made only for lack of evidence (the rim deferral, decision A) lifts once the switch is
        # validated (used in a design bit-identical to Quartus: the evidence it waited for); holds from a probe's
        # verdict stay
        # (Karl, 2026-12-29 evening, #74 / #77: a corpus sweep pass counts as that evidence too, and the single-probe-
        # pass re-hold of 5300c2f is such a hold)
        why0_ = d.get("_held_r3276", {})
        val_ = Strict.validated() | Strict.corpus_swept()
        held -= {h for h, w in why0_.items() if h in val_ and isinstance(w, str)
                 and (w.startswith("#102 rim deferral") or "decision A (Karl 2026-12-29)" in w
                      or "released 28 Dec on ONE probe pass" in w)}
        if env_[1] == "0":
            # evidence runs (#102): the holds made for lack of evidence (the rim deferral, decision A) lift with the
            # rule; holds from a probe's verdict stay (their reason names the probe)
            held -= {h for h, w in why0_.items() if isinstance(w, str)
                     and (w.startswith("#102 rim deferral") or "decision A (Karl 2026-12-29)" in w)}
        Strict._ASSOC = (env_, held)
        return held

    _MUX = None

    @staticmethod
    def mux_out_set() -> set:
        """#60 static rule: codes with a cell outside their mux block (out/mux_outliers.json), goal D only."""
        import json
        if os.environ.get("C10LP_GOALD") != "1":
            return set()
        if Strict._MUX is None:
            p = os.path.join(HERE, "out", "mux_outliers.json")
            if not os.path.exists(p):
                raise SystemExit("out/mux_outliers.json is missing: strict certification refuses to run without it")
            Strict._MUX = set((json.load(open(p)) or {}).get("outliers", {}))
        return Strict._MUX

    @staticmethod
    def hop_sets() -> dict | None:
        """#107 step 2: every membership list status() consults BY THE EXACT HOP it is asked about (f"{u}->{v}" in the
        set, and nothing else of the list), by name.  A change in these lists alone can change the status of the listed
        hops only, so the walk cache re-walks only the LABs that asked about a changed hop.  Whatever else the
        certifier reads (class keys, the existence gate by key, codes) is in tablefp.fingerprint(hops=False), and a
        change there rebuilds everything.  Keep in step with tablefp.HOP_KEYS when a list is added.  Goal D only."""
        if os.environ.get("C10LP_GOALD") != "1":
            return None
        return {"assoc_held": Strict.assoc_held_set(), "mux_out": Strict.mux_out_set(), "observed": Strict.observed(),
                "validated": Strict.validated(), "exact": Strict.exact_exists(),
                "position_confirmed": Strict.position_confirmed(), "corpus_swept": Strict.corpus_swept()}

    def _irregular(self, status: str, u: str, v: str) -> str:
        """#72 (Karl, 2026-12-20: P1): goal C's rule tier and the class-measurement tier carry codes measured elsewhere; at
        the hole's surroundings (X1-X10 Y13-Y21) and the bottom row they certified 73 switches Quartus refuses.  Goal D
        accepts them only for a hop Quartus is seen to use (any committed existence file: routed, honoured in a forced
        route, or used in an identical certified design), die-wide since 2026-12-21 (Kepler on #72: the mechanism isn't
        geographic; it removed 2,620 switches, all with source wires no known switch drives).  C10LP_GUARD_ALL=0: the
        two regions only."""
        if os.environ.get("C10LP_GOALD") != "1":
            return status
        ends = [re.search(r"_X(\d+)_Y(\d+)_", w + "_") for w in (u, v)]
        xy = [(int(m_[1]), int(m_[2])) for m_ in ends if m_]
        if os.environ.get("C10LP_GUARD_ALL", "1") != "1" and \
                not any((1 <= x <= 10 and 13 <= y <= 21) or y == 0 for x, y in xy):
            return status
        if f"{u}->{v}" in Strict.observed():
            return status
        return "not: interior code at an irregular position, never seen used there (#72)"

    def __init__(self, m: S.Model):
        import json
        sys.path.insert(0, os.path.join(HERE, "mapping"))
        import basegen as B
        import lutpos
        self.m, self.lutpos = m, lutpos

        def load(f):
            p = os.path.join(HERE, "out", f)
            if not os.path.exists(p) and f in ("hopfix.json", "measured_class_hold.json", "d1_excluded.json", "assoc_hold.json") + (
                    ("mux_outliers.json",) if os.environ.get("C10LP_GOALD") == "1" else ()):
                # these restrict what counts: missing, they'd fail open (review T4), so refuse to run
                raise SystemExit(f"out/{f} is missing: strict certification refuses to run without it")
            return json.load(open(p)) if os.path.exists(p) else {}
        self.meas, self.cls, self.dcls = load("measured_sel.json"), load("measured_class.json"), load("measured_drv_class.json")
        self.ccls = load("measured_corner_class.json")
        self.dhere = load("measured_drv_here.json")          # drivers measured twice identically at their position
        # the R4 / C4 indices an LE drives per start column in Quartus's corpus (mapping/lewire.py; 2026-12-13)
        self.lewire = load("le_wire_index.json")
        self.cpool = load("measured_corner_pooled.json")     # corners pooled over the regular classes (cornanalyse)
        self.iop = load("measured_iopath.json")              # long-wire hops by correlation (mapping/iomatch.py)
        # goal D: codes solved from the corpus per position class (mapping/classsolve.py): only with C10LP_GOALD=1
        # until goal D's acceptance test is validated (external review 2026-12-11, T1: loaded unconditionally they
        # changed strict mode away from the database goal C was validated on)
        # (only the keys that passed the acceptance test, mapping/holdout.py: held-out builds and known errors)
        self.csol = load("measured_classsolve_accepted.json") if os.environ.get("C10LP_GOALD") == "1" else {}
        # goal D, the user's decisions of 2026-12-14 (docs/DECISIONS.md): row-pooled class keys (a second table, consulted
        # only where the per-row table has no key) and codes measured directly at their position by forced builds
        # (mapping/outforce.py, measurehop.py: >= 4 honoured builds, the same cells in each)
        self.csol_pool = load("measured_classsolve_accepted_pooled.json") if os.environ.get("C10LP_GOALD") == "1" else {}
        self.direct = load("measured_goald_direct.json") if os.environ.get("C10LP_GOALD") == "1" else {}
        # goal D, the existence gate (2026-12-14, after #46): with out/goald_exists.json present (hops shown to exist at
        # their position: routed by Quartus in a corpus build or honoured when forced; mapping/existence.py), a solved
        # class code certifies only a switch in that set.  Absent file: no gate (until the campaign's data is in)
        _ex = load("goald_exists.json") if os.environ.get("C10LP_GOALD") == "1" else {}
        # {"by_key": {solved key: [[x, y], ...]}}: the positions (v's LAB) where that key's switch is shown to exist
        self.exists = {k: {tuple(p_) for p_ in ps} for k, ps in _ex.get("by_key", {}).items()} if isinstance(_ex, dict) else {}
        if os.environ.get("C10LP_GOALD") == "1" and os.environ.get("C10LP_GOALD_LONG", "1") == "1":
            # #59 step 4 (opt-in): the accepted, far-end-checked long-wire keys, existing where Quartus routed them
            _lk = load("longcodes_goald_keys.json").get("keys", {})
            for k_, e_ in _lk.items():
                self.csol.setdefault(k_, e_)
                if self.exists is not None:
                    self.exists.setdefault(k_, set()).update(tuple(p_) for p_ in e_.get("die_positions_routed", ()))
        self.heldout = {}
        # #74 (Kepler): the edge entry's switches already used in an identical design; C10LP_ENTRY74_SEEN=1 certifies only those
        self.edge, self.edge_seen = frozenset(), frozenset()
        self.edge_only_seen = os.environ.get("C10LP_ENTRY74_SEEN") == "1"
        # #106 (Kepler): the same for the M9K entry
        self.m9k_seen = frozenset(load("entry106_seen.json")["seen"]) if "entry106" in S.entries() else frozenset()
        import tablefp
        if tablefp.ram_on() and os.path.exists(os.path.join(HERE, "out", "entry106ram_seen.json")):
            self.m9k_seen |= frozenset(load("entry106ram_seen.json")["seen"])
        self.ram_held = tablefp.ram_held()
        if "entry74" in S.entries():
            self.edge, self.edge_seen = frozenset(load("entry74_keys.json")["heldout"]), frozenset(load("entry74_seen.json")["seen"])
        _own = Strict.entry_positions() if S.entries() else {}
        for _nm in S.entries():
            # #71 / #78 entries: the entered mux keys, with the positions where Quartus is seen to use them
            _ek = load(f"{_nm}_keys.json").get("keys", {}) if load(f"{_nm}_keys.json") else {}
            # an entry of switches measured at their own position in the corpus and checked on builds held out (#74)
            self.heldout.update((load(f"{_nm}_keys.json") or {}).get("heldout", {}))
            for k_, e_ in _ek.items():
                if _nm in ("entry56", "entry71", "entry78") and k_ not in self.csol and self.exists is not None:
                    # #56 (1 Jan 2027): a key only the entries have counts at their own positions, not wherever Quartus is seen to use the
                    # switch: in entry56, 27 switches cut for lack of evidence and 297 that never were in the entry came back that way.
                    # Of entry71 / entry78, 403 released ones were certified so; all turned out to have evidence of their own, and are listed
                    self.exists[k_] = {tuple(p_) for p_ in _own.get(k_, ())}
                self.csol.setdefault(k_, e_)
                if self.exists is not None:
                    self.exists.setdefault(k_, set()).update(tuple(p_) for p_ in e_.get("die_positions_routed", ()))
        # hops Quartus refused in a cross-check (hopfix.json "refused"): no other source may certify them (review T2:
        # three had a correlation code that won)
        _hf = load("hopfix.json")
        self.refused = {h for h, e in _hf.items() if isinstance(e, dict) and e.get("refused")}
        # #54 (2026-12-16): switches Quartus refused in >= 2 forced routes (an RCF error at that hop) and no build ever
        # routed: not present at that position; never certified, in any mode (394 were certified by goal-C rules,
        # 375 of them along the LAB grid's hole)
        self.absent = set((load("d1_excluded.json") or {}).get("excluded", []))
        # #60 (2026-12-16): hops whose code may lack a cell far from it (the chip-wide association check), held until
        # measured directly
        # goal D only (Karl, 2026-12-16: goal C is done and stays as released; a confirmed finding that touches it gets
        # its own issue)
        self.assoc_held = set(Strict.assoc_held_set())   # a copy (one definition, shared with the walk cache's diff: #107)
        self.assoc_reason = (load("assoc_hold.json") or {}).get("held", {}) if os.environ.get("C10LP_GOALD") == "1" else {}
        # and whole class keys (a class measured at some rows and applied at others lacked a cell 278 rows away:
        # rd99532, 2026-12-16)
        self.class_held = set((load("assoc_hold.json") or {}).get("held_class_keys", {})) if os.environ.get("C10LP_GOALD") == "1" else set()
        self._held_check = os.environ.get("C10LP_GOALD") == "1"   # checked once the goal-C tables are loaded (#66)
        # #60 static rule (Karl, 2026-12-17): codes with a cell > 3 rows outside their target mux's block (the shape of
        # all three real far-cell failures), from mapping/muxcheck.py; goal D only
        self.mux_out = set(Strict.mux_out_set())
        # class codes held out of strict use (out/measured_class_hold.json: e.g. a measurement that disagrees with
        # the switch model, until checked directly)
        for k in load("measured_class_hold.json"):
            self.cls.pop(k, None)
            self.dcls.pop(k, None)                       # driver class codes too (issue #7; the key formats differ)
        # #63 (Kepler, 2026-12-19; goal D only): older measurements re-measured wrong where they disagree with an
        # accepted goal-D class code (out/superseded_goald.json, mapping/supersede.py, with the evidence per entry);
        # retired, not overridden: the normal comparison runs against what is left
        if os.environ.get("C10LP_GOALD") == "1":
            _tab = {"measured_class.json": self.cls, "measured_drv_class.json": self.dcls,
                    "measured_corner_class.json": self.ccls, "measured_corner_pooled.json": self.cpool,
                    "measured_sel.json": self.meas, "measured_drv_here.json": self.dhere,
                    "measured_iopath.json": self.iop}
            for f_, ks_ in (load("superseded_goald.json") or {}).get("tables", {}).items():
                for k_ in ks_:
                    _tab[f_].pop(k_, None)
        self.anc = {(x, y): (f0, l0) for (x, y), f0, l0 in B.labs()}
        if self._held_check:
            # #66 (Kepler): a held key that matches nothing (neither a goal-C class key nor an accepted goal-D key) is a
            # typo or a key-format drift, and such a hold holds nothing: refuse to run, as for a missing mandatory file
            known = set(self.csol) | set(self.csol_pool) | set(self.cls) | set(self.dcls) | set(self.ccls)
            bad = sorted(k for k in self.class_held if k not in known)
            if bad:
                raise SystemExit(f"out/assoc_hold.json: held_class_keys match no class key (format drift or a typo): {bad[:5]}")

    def _r4r4_contradicted(self, u: str, v: str) -> bool:
        if not hasattr(self, "_r4bad"):
            import json as _j
            p = os.path.join(HERE, "out", "hopfix.json")
            fx = _j.load(open(p)) if os.path.exists(p) else {}
            self._r4bad = set()
            for h in fx:
                mm = re.match(r"R4_X(\d+)_Y\d+_N0_I(\d+)->R4_X(\d+)_Y\d+_N0_I(\d+)$", h)
                if mm:
                    self._r4bad.add((int(mm[2]), int(mm[4]), int(mm[3]) - int(mm[1])))
        mu = re.match(r"R4_X(\d+)_Y\d+_N0_I(\d+)$", u)
        mv = re.match(r"R4_X(\d+)_Y\d+_N0_I(\d+)$", v)
        k = (int(mu[2]), int(mv[2]), int(mv[1]) - int(mu[1])) if mu and mv else None
        # a key corrected consistently (switchmodel.r4r4_corrections: same second cell at >= 3 cross-checked positions,
        # no refusal) is a rule again, with the corrected code
        return bool(k and k in self._r4bad and k not in self.m.r4r4_corrections())

    def rel(self, cells, lab):
        a = self.anc.get(lab)
        if a is None:                                    # a wire starting where there is no LAB (goal D's N classes)
            import classsolve as _CS
            a = _CS.vanchor(lab[0], lab[1], self.anc)
        f0, l0 = a
        return sorted([f - f0, i + self.lutpos.PLANE_START[p_] - l0] for f, i, p_ in cells)

    def class_key(self, u: str, v: str, pu=None, pv=None):
        """(key, LAB, table) of a hop's goal-C class code (line selects / neighbour links: measured_class.json, the
        target LAB; drivers: measured_drv_class.json, the source LAB; corners: the corner table), or Nones."""
        import muxanalyse as MA
        pu = S.parse(u) if pu is None else pu
        pv = S.parse(v) if pv is None else pv
        key, lab, table = None, None, None
        if pv and pv[0] == "LOCAL_INTERCONNECT" and pu and (pu[0] in ("R4", "C4") or (
                pu[0] == "LE_BUFFER" and abs(pu[1] - pv[1]) == 1 and pu[2] == pv[2])):
            lab, table = (pv[1], pv[2]), self.cls
            key = f"{MA.relkey(u, v)}|{MA.pclass(*lab)}"
        elif pu and pu[0] == "LE_BUFFER" and pv and pv[0] in ("R4", "C4"):
            lab, table = (pu[1], pu[2]), self.dcls
            key = f"{pu[3]}|{pv[0]}|{pv[3]}|{pv[1] - pu[1]}|{pv[2] - pu[2]}|{MA.pclass(*lab)}"
        if key is None and pu and pv and (pu[0], pv[0]) in (("R4", "C4"), ("C4", "R4"), ("C4", "C4")):
            import cornanalyse as CA
            cn = CA.canon(u, v, self.anc)
            if cn:
                key, lab = cn
                table = self.ccls
        return key, lab, table

    # #102 (DECISIONS 2026-12-29): a code carried from its class is not certified at the rim without validation
    # evidence there, whatever tier carries it (Kepler: a rule, not only the list of 85,426 deferred that morning, so it
    # covers entries and later solves too)
    _CLASS_CARRIED = ("solved for its class", "measured for its class", "measured (pooled corner)")
    _POS_CONFIRMED = None

    _SWEPT = None

    @staticmethod
    def corpus_swept() -> set:
        """Certified PIPs whose every code bit is set in every Quartus corpus use, with >= 3 uses (out/corpus_swept.json;
        benny's whole-corpus sweep, #77 / #102; Karl 2026-12-29): evidence at the position for the rim rule and for the
        holds made for lack of evidence. With the dual (Kepler, 2026-12-30): every code bit is also clear where the
        PIP's destination is undriven (0 of 93,010 above 1%; results/own77/dual), so the code isn't made of bits that are
        set anyway. It says nothing about a missing far bit (#74)."""
        if Strict._SWEPT is None:
            import json
            p = os.path.join(HERE, "out", "corpus_swept.json")
            Strict._SWEPT = set(json.load(open(p)).get("swept", {})) if os.path.exists(p) else set()
        return Strict._SWEPT

    @staticmethod
    def position_confirmed() -> set:
        """Switches a probe confirmed at their own position (out/position_confirmed.json, #102): evidence like validation."""
        if Strict._POS_CONFIRMED is None:
            import json
            p = os.path.join(HERE, "out", "position_confirmed.json")
            Strict._POS_CONFIRMED = set(json.load(open(p)).get("confirmed", [])) if os.path.exists(p) else set()
        return Strict._POS_CONFIRMED

    @staticmethod
    def _rim_rule_tier(u: str, r: str) -> bool:
        """The tiers the rim rule covers: the class-carried ones, and (Kepler on #102, 29 Dec: 4 of the 21 flaws) the rule
        tier for R4 -> R4 and LE buffer -> R4, a code carried to its position just the same."""
        if r.startswith(Strict._CLASS_CARRIED):
            return True
        return r.startswith("rule") and (u.startswith("R4_") or u.startswith("LE_BUFFER_")) and "->" not in u

    _EXACT = None
    _T84 = None                                          # #84 trial table (C10LP_ENTRY84T=1), loaded on first use

    @staticmethod
    def exact_exists() -> set | None:
        """Exact hops Quartus is shown to have (#77, Kepler's blocking point of 30 Dec): routed in any build record or
        honoured when forced (out/exists_hops.json.gz), plus every committed existence file and the identical-build
        evidence. A missing hop list refuses everything in goal D (fail closed; Kepler on #77: absent must not mean
        'the old gate'). A forced-and-honoured hop always appears among the routed ones in the route records."""
        if Strict._EXACT is None:
            import gzip
            import json
            p = os.path.join(HERE, "out", "exists_hops.json.gz")
            if not os.path.exists(p):
                Strict._EXACT = set()
            else:
                d = json.load(gzip.open(p, "rt"))
                Strict._EXACT = (set(d.get("routed", ())) | set(d.get("honoured", ())) | Strict.observed()
                                 | Strict.validated())
        return Strict._EXACT

    def status(self, u: str, v: str, cells=None, tag=None) -> str:
        r = self._status(u, v, cells, tag)
        # #77 (30 Dec): the existence gate checked (key, position), so a pooled key let through hops Quartus was never
        # seen to have (31 of them forced and never honoured). In goal D a certified hop must itself be shown to exist.
        if os.environ.get("C10LP_GOALD") == "1" and not r.startswith("not"):
            ex_ = Strict.exact_exists()
            if f"{u}->{v}" not in ex_:
                return "not: this exact hop is not shown to exist (never routed or honoured by Quartus; #77)"
        # (C10LP_RIM_RULE=0: off, for evidence runs only: validation designs may use rim switches, and a design
        # bit-identical to Quartus validates the ones it uses; recorded in the settings and the table fingerprint)
        if os.environ.get("C10LP_GOALD") == "1" and os.environ.get("C10LP_RIM_RULE") != "0" \
                and self._rim_rule_tier(u, r) and (not r.startswith("rule") or v.startswith("R4_")):
            import rim as _rim
            h_ = f"{u}->{v}"
            if _rim.at_rim(u, v) and h_ not in Strict.validated() and h_ not in Strict.position_confirmed() \
                    and h_ not in Strict.corpus_swept():
                return "not: rim deferral: a class-carried code at the rim without validation evidence (#102)"
        return self._trial(u, v, cells, r)

    TRIAL = "TRIAL #84: the trial table's measured feature bits, NOT CERTIFIED (trial builds only)"

    def _trial(self, u: str, v: str, cells, r: str) -> str:
        """#84 trial table (research/84-trial293 only, C10LP_ENTRY84T=1): a PIP of the trial table, by its full name, that no other
        tier certifies passes with the TRIAL verdict (never "certified"; design.py then renames the file .refused and says so), if
        the cells the assembler writes for it are the table's.  Off: r unchanged."""
        if not r.startswith("not") or "entry84t" not in S.entries():
            return r
        if Strict._T84 is None:
            import json as _j
            import lutpos as _lp
            import routegraph as _rg
            # in the model's one spelling (issue #13, routegraph.cell_of): the table spells 3 bits as byte 0 (the frame marker), the
            # same cell as byte 252 of the plane above, which is the bit set in the corpus builds routing those PIPs (2 Jan, t293-run/spell3.py)
            Strict._T84 = {k: sorted(tuple(_rg.cell_of(f, i + _lp.PLANE_START[pl]) or (f, i, pl)) for f, i, pl in e)
                           for k, e in _j.load(open(os.path.join(HERE, "out", "entry84t_codes.json"))).items() if not k.startswith("_")}
        h_ = f"{u}->{v}"
        if h_ not in Strict._T84:
            return r
        c_ = self.m.bits(u, v) if cells is None else cells
        return Strict.TRIAL if c_ and sorted(map(tuple, c_)) == Strict._T84[h_] else r

    def _status(self, u: str, v: str, cells=None, tag=None) -> str:
        """"rule", "measured here", "measured for its class", or a reason it isn't (starting with "not")."""
        if self.edge_only_seen and f"{u}->{v}" in self.edge and f"{u}->{v}" not in self.edge_seen:
            return "not: not yet used in an identical design (C10LP_ENTRY74_SEEN=1)"        # whatever other evidence it has
        if f"{u}->{v}" in self.ram_held:
            return "not: a RAM switch no identical design has used, with no released input on its wire to compare (#106)"
        import muxanalyse as MA
        if cells is None:
            cells = self.m.bits(u, v)
            tag = self.m.why.get((u, v))
        t0 = str(tag).split(":")[-1].replace("+shift", "")
        if (os.environ.get("C10LP_GOALD") == "1" and u.startswith(("R24_", "C16_")) and v.startswith(("R24_", "C16_"))
                and f"{u}->{v}" not in Strict.validated()):
            # #80 (Kepler, 2026-12-26): some long-fed R24s set an extra cell (frame +3) by a rule not yet known, and 16
            # model codes lack it; a long-wire -> R24 / C16 hop is certified only where a Quartus-identical certified
            # design used it (170 of 280 on 2026-12-26), until the rule is known
            return "not: long wire -> R24 / C16, not yet validated (#80: the extra R24 cell's rule is unknown)"
        if f"{u}->{v}" in self.assoc_held:
            # a hold with a written reason says so (#74's next-to-block hold is not #60's association check)
            why_ = self.assoc_reason.get(f"{u}->{v}")
            return (f"not: held ({why_[:60]}...)" if isinstance(why_, str) and why_.startswith("#74")
                    else "not: held by the chip-wide association check (assoc_hold.json, #60)")
        if self.class_held:
            # a held class key (goal-D format: classsolve's key_of) stops every tier, not only the solved codes: the
            # class-measurement tier compared its own goal-C key and still certified R4_X15_Y10_I33 -> C4_X14_Y6_I20
            # under a held R4|33|1|4|C4|20 key (#69 Part B, 2026-12-22)
            import classsolve as _CSH
            _kh = _CSH.key_of(u, v, self.anc, MA)
            if _kh and "|".join(map(str, _kh)) in self.class_held:
                return "not: class key held by the chip-wide association check (assoc_hold.json, #60)"
        if f"{u}->{v}" in self.mux_out:
            return "not: code outside its mux block (mux_outliers.json, #60)"
        if f"{u}->{v}" in self.absent:
            return "not: Quartus refuses it in forced routes and never routes it (d1_excluded.json, #54)"
        if f"{u}->{v}" in self.refused:
            return "not: refused by Quartus in a cross-check (hopfix.json)"
        sk = u.split("_X")[0]
        if sk in ("LE_BUFFER", "R4", "C4") and v.startswith(("R4_", "C4_")) and f"{u}->{v}" not in self.meas \
                and f"{u}->{v}" not in self.dhere:
            # a hop onto a wire index this source kind never drives at that start column, or start row, in the corpus:
            # the wire numbering differs at the die's edges (R4s starting at X0 are I68-I135; the driver rule offered
            # I17-I33 and Quartus refused one, rd81076; the same for r4r4 rules and C4 class codes at the edges,
            # issue #40), so neither a rule nor a class / solved code applies there
            mw = re.match(r"(R4|C4)_X(\d+)_Y(\d+)_N0_I(\d+)$", v)
            # (Kepler on #78, 2026-12-24: a 'never' entry is lifted only together with existence evidence at that
            # position: a hop Quartus is seen to use here passes, in goal D; the table alone never loosens the guard)
            if mw and (int(mw[4]) not in self.lewire.get("col", {}).get(f"{sk}|{mw[1]}|{int(mw[2])}", ())
                       or int(mw[4]) not in self.lewire.get("row", {}).get(f"{sk}|{mw[1]}|{int(mw[3])}", ())) \
                    and not (os.environ.get("C10LP_GOALD") == "1" and f"{u}->{v}" in Strict.observed()):
                return "not: this source kind never drives this wire index here in the corpus (edge numbering)"
        guarded = False                                  # an r4r4 hop the rule doesn't cover: no class code either
        sp_col = False                                   # ... at the spine columns: only a solved code of its own class
        if t0 == "r4r4" and self._r4r4_contradicted(u, v):
            # an r4r4 key with any Quartus correction anywhere (hopfix.json: cells or a refusal) is no proven rule
            # (I11 -> I10 / I9, +4: 7 corrections each, all with a second cell the rule lacks; the rule was still
            # used elsewhere: rd17007 and rd38148, 2026-12-08)
            guarded = True
        elif t0 == "r4r4" and re.match(r"R4_X(11|12|13|14|28|29|30|31)_Y", v):
            # the R4 -> R4 rule isn't proven where the target starts at the clock spine or the column on either side
            # (X11-X14, X28-X31): rd5591 (2026-12-04): R4_X8_Y9_I11 -> R4_X12_Y9_I10 lacked one of Quartus's cells;
            # rd17007 (2026-12-06): R4_X27_Y18_I11 -> R4_X31_Y18_I10 lacked (1631, 232, 3), in X30's frames.  A goal-D
            # solved code of the "+sp" class (learnt at these columns only) still applies (2026-12-13)
            sp_col = True
        elif t0 in RULES:
            return self._irregular("rule", u, v)
        if not cells:
            return "not priced"
        if f"{u}->{v}" in self.iop:                       # a long-wire hop, measured here by correlation
            ok = sorted((f, i + self.lutpos.PLANE_START[p_]) for f, i, p_ in cells) == \
                sorted(map(tuple, self.iop[f"{u}->{v}"]["cells"]))
            return "measured here (correlation)" if ok else "not: cells differ from the correlation code"
        if f"{u}->{v}" in self.meas:
            ok = sorted(map(list, cells)) == sorted(self.meas[f"{u}->{v}"]["cells"])
            return "measured here" if ok else "not: cells differ from the measurement"
        pu, pv = S.parse(u), S.parse(v)
        if f"{u}->{v}" in self.dhere and pu and (pu[1], pu[2]) in self.anc:
            ok = self.rel(cells, (pu[1], pu[2])) == sorted(self.dhere[f"{u}->{v}"]["code"])
            return "measured here (driver)" if ok else "not: cells differ from the driver measurement"
        # the hole in the LAB grid (X1-X9, Y15-Y19) isn't a position class: a wire reaching into or along it has its
        # own structure there (2026-12-04: a class-accepted R4 -> C4 turn onto C4_X6_Y19 was refused by Quartus in
        # six validation designs), so class codes don't apply to hops with an end within a row of it
        # (goal D: a solved code of the "+hole" class, learnt next to the hole only, still applies below; 2026-12-13)
        hole = any(p_ and 1 <= p_[1] <= 9 and 14 <= p_[2] <= 20 for p_ in (pu, pv))
        key, lab, table = (None, None, None) if hole or sp_col else self.class_key(u, v, pu, pv)
        if key and key in self.class_held:
            return "not: class key held by the chip-wide association check (assoc_hold.json, #60)"
        if key and key in table and lab in self.anc:
            ok = self.rel(cells, lab) == sorted(table[key]["code"])
            return self._irregular("measured for its class", u, v) if ok else "not: cells differ from the class measurement"
        if key and table is self.ccls and lab in self.anc:
            import cornanalyse as CA
            base, cl = key.rsplit("|", 1)
            if CA.regular(cl) and base in self.cpool and cl in self.cpool[base].get("exists_in", ()):
                # a corner pooled over the regular classes, in a class where it exists (Quartus routed it there)
                ok = self.rel(cells, lab) == sorted(self.cpool[base]["code"])
                return "measured (pooled corner)" if ok else "not: cells differ from the pooled corner"
        # goal D (docs/DECISIONS.md, 2026-12-11): a code solved from the corpus for its class (mapping/classsolve.py)
        # that passed the acceptance test (mapping/holdout.py: builds the solver never saw, and Quartus's recorded
        # corrections), used only where it also equals the switch model's cells at this position.  The two aren't
        # independent (the model was learnt from the same corpus; review D1 / D2); the held-out test is the check.
        # Contradictions above (a differing measurement here or for the class) come first.
        if self.direct and pu and pv and f"{u}->{v}" in self.direct:
            d_ = self.direct[f"{u}->{v}"]
            model = self.m.bits(u, v)
            if model and d_.get("builds", 0) >= 4 and sorted(map(tuple, model)) == sorted(map(tuple, d_["cells"])):
                return "measured directly (goal D)"
            return "not: the direct measurement differs from the model's cells"
        # #74 edge C4 entry (Kepler, 2026-12-31: a tier of its own, not "measured directly", which means forced builds):
        # the code measured at this position from ordinary Quartus builds, every cell set in all of >= 10 uses and never
        # set with the destination undriven, in the half of the corpus the measurement didn't see
        if f"{u}->{v}" in self.heldout:
            d_ = self.heldout[f"{u}->{v}"]
            if d_.get("held-out uses", 0) >= 10 and sorted(map(tuple, cells)) == sorted(map(tuple, d_["cells"])):
                if f"{u}->{v}" not in self.edge:         # #106's M9K entry
                    if f"{u}->{v}" in self.m9k_seen:
                        return "measured in the corpus, held out; used in an identical design (goal D)"
                    return "measured in the corpus, held out; sweep, dual; not yet used in an identical design (goal D)"
                if f"{u}->{v}" in self.edge_seen:
                    return "measured in the corpus, held out; used in an identical design (goal D)"
                return ("measured in the corpus, held out; sweep, dual, rate, block, companion; not yet used in an identical "
                        "design (goal D)")
            return "not: the held-out corpus measurement differs from the model's cells"
        # #55 (Kepler's three conditions, Karl's planning 2026-12-18; goal D only): a guarded r4r4 switch may certify
        # through an accepted class code, with every gate below; without one it stays refused (tests/test_r4r4guard.py)
        if (self.csol or self.csol_pool) and (not guarded or os.environ.get("C10LP_GOALD") == "1") and pu and pv:
            import classsolve as _CS                     # the solver's own key (one definition: classes, spine)
            _k = _CS.key_of(u, v, self.anc, MA)          # (also for a wire starting where there is no LAB: N classes)
            e = self.csol.get("|".join(map(str, _k))) if _k else None
            pooled = False
            if e is None and self.csol_pool:             # no per-row key: the row-pooled one (never overrides a per-row key)
                _old = _CS.ROWPOOL
                _CS.ROWPOOL = True
                try:
                    _kp = _CS.key_of(u, v, self.anc, MA)
                finally:
                    _CS.ROWPOOL = _old
                e = self.csol_pool.get("|".join(map(str, _kp))) if _kp else None
                pooled = e is not None
            if e and "|".join(map(str, _kp if pooled else _k)) in self.class_held:
                # assoc_hold.json's held_class_keys are goal-D keys (classsolve's key_of); the check further up compares
                # the goal-C key only, so without this a held key still certified through its solved code (2026-12-19)
                return "not: class key held by the chip-wide association check (assoc_hold.json, #60)"
            if e:
                model = self.m.bits(u, v)
                f0, l0 = _CS.vanchor(pv[1], pv[2], self.anc)
                rel = sorted([f - f0, i + self.lutpos.PLANE_START[p_] - l0] for f, i, p_ in cells)
                if self.exists and (pv[1], pv[2]) not in self.exists.get("|".join(map(str, _kp if pooled else _k)), ()):
                    return "not: not shown to exist at this position (existence gate)"
                if model and sorted(map(tuple, model)) == sorted(map(tuple, cells)) and rel == sorted(map(list, e["code"])):
                    return ("solved for its class (row-pooled key, corpus, equal to the model)" if pooled
                            else "solved for its class (corpus, equal to the model)")
                return "not: the class solution differs from these cells"
        if hole:
            return "not: next to the LAB grid's hole (class codes don't apply)"
        return "not measured"


def strict(top: str, m: S.Model | None = None) -> dict:
    """Goal C (criterion C1): every hop of the routed design accepted by Strict (or graded "other" / "iolib" by grade():
    the clock tree, LAB control, the pin path library).  Everything else is unmeasured: the design is refused."""
    m = m or S.Model()
    st = Strict(m)
    g = grade(top, m)
    out, hops = collections.Counter(), {}
    missing = []
    for (u, v), tag in g["hops"].items():
        # the pin path library ("iolib") proves a path exists (Quartus routed it), not the bits of its hops: those are
        # checked like any hop (2026-12-03: pins "certified" with a pin path whose R24 -> R4 model code was wrong,
        # 5 cells extra and 1 missing against Quartus's build of the same routing)
        if tag == "other":
            out["rule"] += 1
            continue
        if tag == "iolib":                               # its bits and evidence tag as the assembler prices it
            cells_, tag = m.bits(u, v), m.why.get((u, v))
        else:
            cells_ = g["cells"].get((u, v))
        r = st.status(u, v, cells_, tag)
        out["unmeasured" if r == "not measured" else r] += 1
        hops[u, v] = r
        if r.startswith("not"):
            missing.append((u, v, tag if r == "not measured" else r))
    # a LUT input tied to a constant (a register fed by a constant: a pass-through LUT on 1'b1 / 1'b0): its encoding
    # isn't measured (rd45093, 2026-12-09: Quartus encodes that LUT differently), so such a design isn't certified
    sp = os.path.join(HERE, "out", f"npnr_{top}_side.json")
    if os.path.exists(sp):
        import json as _j
        for inst, d in _j.load(open(sp)).get("design", {}).items():
            for port, src in (d.get("inputs") or {}).items():
                if isinstance(src, str) and src.startswith(("1'b", "1\'b")):
                    missing.append((f"{inst}.{port}", src, "LUT input tied to a constant (encoding not measured)"))
    missing += we_hold(top, g["hops"])
    return {"certified": not missing, "counts": out, "missing": missing, "carried": carried(hops, Strict.validated() | st.m9k_seen, own_probe())}


def we_hold(top: str, hops, netlist: str | None = None) -> list:
    """#106 (Kepler, 1 Jan 2027): a RAM's write enable driven by a register over a route so short that Quartus would replace it ("internal hold time
    guarantees").  Its timing model shows no failure there, so nothing else would tell.  Such a route passes over one wire only if Quartus kept exactly
    that one (out/m9kram_we_routes.json), and never without a wire; over two or more it does (500 in finished builds, none replaced; the fastest 0.321 ns).
    So do the 24 nearest two-wire routes our tables allow, forced alone (0.400 to 0.475 ns).  Condition: register and block on the one global clock.
    A LUT before the write enable: no case (610 paths, the smallest slack 0.407 ns); a pin is treated as a register.  Each route is matched with the RAM
    the netlist puts at its block: without one, or without its write enable, the route is refused (a check that finds nothing to look at must not
    pass), and so is a route into any other control input of a block.  Returns entries for strict()'s `missing`."""
    import json as _j
    import re as _re
    ends, bad = [], []
    for u, v in hops:
        m = _re.fullmatch(r"M\w*_CONTROL_INPUT_(X\d+)_(Y\d+)_N\d+_I(\d+)", v)
        if m and m[3] == "11":
            ends.append((u, v, m[1] + m[2]))
        elif m or "_CONTROL_INPUT_" in v:
            bad.append((u, v, "not: a memory block's control input other than the write enable's (#106)"))
    if not ends:
        return bad
    p = netlist or os.path.join(HERE, "out", f"npnr_{top}.json")
    if not os.path.exists(p):
        return bad + [(u, v, "not: the write enable's driver isn't known (no netlist)") for u, v, _ in ends]
    cells = next(iter(_j.load(open(p))["modules"].values()))["cells"].values()
    drv = {b: c["type"] for c in cells for q, bs in c["connections"].items() if c["port_directions"].get(q) == "output" for b in bs}
    we = {}                                                  # block -> the write enable's driver, of the RAMs in the netlist
    for c in cells:
        pos, bits = c.get("attributes", {}).get("BEL", "").partition("/")[0], c["connections"].get("WE", ())
        if c["type"] == "M9K_RAM" and pos and len(bits) == 1 and isinstance(bits[0], int):
            we[pos] = "two RAMs" if pos in we else drv.get(bits[0], "a pin")
    kept = _j.load(open(os.path.join(HERE, "out", "m9kram_we_routes.json")))["kept"]
    up = {v: u for u, v in hops}
    for line, ctl, pos in ends:
        if pos not in we or we[pos] == "two RAMs":
            bad.append((line, ctl, "not: the netlist shows no single RAM with a write enable at this block (hold time, #106)"))
            continue
        if we[pos] == "LUT4":
            continue
        path = [line]
        while path[0] in up and not path[0].startswith("LE_BUFFER") and len(path) < 50:
            path.insert(0, up[path[0]])
        if not path[0].startswith("LE_BUFFER") or len(path) < 3 or len(path) == 3 and "->".join(path) not in kept:
            bad.append((path[-2] if len(path) > 1 else line, line, "not: too fast a route to a RAM's write enable, or one not measured (hold time, #106)"))
    return bad


def own_probe() -> set:
    """Switches a probe confirmed at their own position: out/position_confirmed.json, and docs/goal_d/probed_own.json.gz (#56), which only this note reads."""
    import gzip
    import json as _j
    p = os.path.join(HERE, "docs", "goal_d", "probed_own.json.gz")
    return set(Strict.position_confirmed()) | (set(_j.load(gzip.open(p))["confirmed"]) if os.path.exists(p) else set())


def carried(hops: dict, identical, probed) -> list:
    """Of a certified design's switches {(u, v): status}, those without evidence at their own position (Kepler, #56 and #106, 1 Jan 2027): used in no
    design identical to Quartus's build, confirmed by no probe there, and not measured there either: the code comes from a rule, or from the same
    kind of switch elsewhere.  Plus a memory block's switches that no identical design has used, whatever their measurement."""
    return sorted(f"{u}->{v}" for (u, v), r in hops.items() if f"{u}->{v}" not in identical and f"{u}->{v}" not in probed and not r.startswith("not")
                  and (r.startswith(("rule", "solved for its class", "measured for its class", "measured (pooled corner)")) or "not yet used in an identical design" in r and "sweep, dual;" in r))


def carried_note(names: list, show: int = 12) -> str:
    if not names:
        return "evidence: every switch was used in a design identical to Quartus's build, or measured at its own position"
    return (f"NOTE: {len(names)} switches have no evidence at their own position (a rule, or a code measured elsewhere), or belong to a memory block and "
            f"no identical design has used them: {', '.join(names[:show])}" + (f" ... and {len(names) - show} more" if len(names) > show else ""))


CLEAR_FANOUT_WARN = 2      # registers on one async clear (issue #38: Quartus promoted such a clear to a global network
                           # in 36 of 39 designs with 2-4, in none of 9 with 1; docs/DECISIONS.md 2026-12-13)


def clear_warnings(top: str, path: str | None = None) -> list:
    """Async clears that reach several registers over ordinary routing (issue #38, the user's decision: warn, don't
    refuse).  Their release isn't timed: the flow's timing has no recovery / removal check, so registers may leave reset
    in different clock cycles if the clear is released near a clock edge.  Clock enables and sync clears are
    synchronous: setup / hold covers them, no warning.
    Assumption (Kepler on #38): the flow never puts an async clear on a global network, so every clear with >= 2
    registers is on ordinary routing; if global routing for clears is added, check the routed net here instead.
    A CLRN tied to a constant (nextpnr writes "0" / "1" / "x" strings) is no net and is skipped."""
    import json as _j
    p = path or os.path.join(HERE, "out", f"npnr_{top}.json")
    if not os.path.exists(p):
        return [f"NOTE: async-clear check skipped: {os.path.relpath(p, HERE)} not found"]
    mod = next(iter(_j.load(open(p))["modules"].values()))
    names = {}
    for nm, n in mod.get("netnames", {}).items():
        for b_ in n.get("bits", []):
            names.setdefault(b_, nm)
    fan = collections.Counter()
    for c in mod["cells"].values():
        if c["type"] == "DFF" and c["connections"].get("CLRN") and isinstance(c["connections"]["CLRN"][0], int):
            fan[c["connections"]["CLRN"][0]] += 1
    return [f"WARNING: async clear {names.get(b_, b_)} drives {n} registers over ordinary routing (no global network); "
            f"the certificate doesn't cover the clear's release timing (no recovery / removal check): registers may leave "
            f"reset in different clock cycles if the clear is released near a clock edge"
            for b_, n in sorted(fan.items(), key=lambda t: -t[1]) if n >= CLEAR_FANOUT_WARN]


_H_NOCODE = "no measured or solved code yet; Coverage (#84)"
_H_REFUSED = "Quartus refuses this PIP here: no certified route can use it"
_H_LONG = "long wire into R24 / C16: waits for #80's validation"
_H_EXIST = "not seen used by Quartus at this position: a probe showing it exists"
_H_HOLE = "next to the LAB grid's hole: a measurement at this position"
_H_HELD = "held: a measurement disagrees or is pending (see the reason's issue)"
_H_RIM = ("at the die's rim, deferred (#102): evidence at this position (a validated design using it, a probe pass, or a "
          "corpus sweep pass with >= 3 uses)")
# #93 (Kepler): the hint for each reason certify gives, by its exact text (the f-string reasons by their fixed prefix);
# tests/test_unblock_hint.py fails on a reason in this file with no entry, so a new reason can't land on a wrong hint
UNBLOCK = {
    "not: rim deferral: a class-carried code at the rim without validation evidence (#102)": _H_RIM,
    "not measured": _H_NOCODE,
    "not: not yet used in an identical design (C10LP_ENTRY74_SEEN=1)": "certified without C10LP_ENTRY74_SEEN=1, which allows only the edge switches used in a design identical to Quartus's",
    "not priced": _H_NOCODE,
    "not: a memory block's control input other than the write enable's (#106)": "not supported yet: a RAM may use only its write enable; drop the clock enable, clear or byte enables",
    "not: the netlist shows no single RAM with a write enable at this block (hold time, #106)": "certify with the design's own routed netlist: the block can't be matched with one RAM of it",
    "not: too fast a route to a RAM's write enable, or one not measured (hold time, #106)": "place the write enable's register further away or through a LUT; "
    "or the route forced in a Quartus build and kept there (out/m9kram_we_routes.json)",
    "not: the write enable's driver isn't known (no netlist)": "the design's own out/npnr_<top>.json next to the routes (build it with flow/design.py)",
    "not: a RAM switch no identical design has used, with no released input on its wire to compare (#106)": "certified once a design identical to Quartus's has used it (validation: C10LP_RAM_UNSEEN=1)",
    "not: Quartus refuses it in forced routes and never routes it (d1_excluded.json, #54)": _H_REFUSED,
    "not: refused by Quartus in a cross-check (hopfix.json)": _H_REFUSED,
    "not: long wire -> R24 / C16, not yet validated (#80: the extra R24 cell's rule is unknown)": _H_LONG,
    "not: not shown to exist at this position (existence gate)": _H_EXIST,
    "not: this exact hop is not shown to exist (never routed or honoured by Quartus; #77)": _H_EXIST,
    "not: interior code at an irregular position, never seen used there (#72)": _H_EXIST,
    "not: this source kind never drives this wire index here in the corpus (edge numbering)": _H_EXIST,
    "not: next to the LAB grid's hole (class codes don't apply)": _H_HOLE,
    "not: class key held by the chip-wide association check (assoc_hold.json, #60)": _H_HELD,
    "not: held by the chip-wide association check (assoc_hold.json, #60)": _H_HELD,
    "not: code outside its mux block (mux_outliers.json, #60)": _H_HELD,
    "not: the class solution differs from these cells": _H_HELD,
    "not: the direct measurement differs from the model's cells": _H_HELD,
    "not: the held-out corpus measurement differs from the model's cells": _H_HELD,
}
UNBLOCK_PREFIX = (("not: cells differ from", _H_HELD), ("not: held (", _H_HELD))


def unblock_hint(reason: str) -> str:
    """#93: what would make a missing hop certifiable, from certify's own reason (UNBLOCK, by exact text)."""
    if not reason.startswith("not"):
        return f"no measured or solved code yet (the model's source: {reason}); Coverage (#84)"
    if reason in UNBLOCK:
        return UNBLOCK[reason]
    for pre, h in UNBLOCK_PREFIX:
        if reason.startswith(pre):
            return h
    return f"(no hint for this reason yet: {reason})"

def main() -> int:
    if len(sys.argv) == 3 and sys.argv[1] == "--strict":
        r = strict(sys.argv[2])
        print(f"hops: {dict(r['counts'])}")
        for u, v, t in r["missing"][:20]:
            print(f"  not measured: {u} -> {v} ({t}); unblock: {unblock_hint(t)}")
        if len(r["missing"]) > 20:
            print(f"  ... and {len(r['missing']) - 20} more")
        if r["certified"]:
            print(carried_note(r["carried"]))
            for w in clear_warnings(sys.argv[2]):
                print(w)                                 # (a NOTE when the netlist is missing; design.py shows both)
        if r["certified"] and os.environ.get("C10LP_RIM_RULE") == "0":
            # #102: an evidence run's certificate (the rim rule off) isn't a load certificate
            print("NOTE: an evidence run (C10LP_RIM_RULE=0): not loadable without a same-run Quartus comparison")
        print("STRICT: certified by construction" if r["certified"] else
              f"STRICT: refused, {len(r['missing'])} hops neither rule nor measured here")
        return 0 if r["certified"] else 1
    if len(sys.argv) == 3 and sys.argv[1] == "--conflicts":
        # Kepler on #74 (2026-12-26): in the standard flow, a routed PIP whose model code a stored measurement
        # contradicts is written anyway; say so (lock's one-cell failure, the neighbour key 24|-1|12, read as nothing)
        m = S.Model()
        st, g = Strict(m), grade(sys.argv[2], m)
        n = 0
        for (u, v), tag in g["hops"].items():
            if tag in ("other", "iolib"):
                continue
            r = st.status(u, v, g["cells"].get((u, v)), tag)
            if r.startswith("not: cells differ from"):
                n += 1
                print(f"WARNING: {u} -> {v}: written with a code certify refuses ({r[5:]}); the bitstream may be wrong here")
        return 0
    if len(sys.argv) == 3 and sys.argv[1] == "--record":
        print(f"{record(sys.argv[2])} hops recorded as verified by {sys.argv[2]}")
        record_keys(sys.argv[2])
        return 0
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    g = grade(sys.argv[1])
    import json
    json.dump({"certified": g["certified"], "hops": {f"{u}->{v}": t for (u, v), t in g["hops"].items()},
               "cells": {f"{u}->{v}": b for (u, v), b in g["cells"].items()},
               "keys": {f"{u}->{v}": k for (u, v), k in g["keys"].items()}},
              open(os.path.join(HERE, "out", f"certify_{sys.argv[1]}.json"), "w"))
    print(f"hops: {dict(g['tags'])}")
    for u, v, t in g["weak"][:20]:
        print(f"  weak: {u} -> {v} ({t})")
    print("certified: every hop from strong evidence" if g["certified"] else
          f"NOT certified: {len(g['weak'])} weak hops (run the Quartus cross-check, or don't rely on this file)")
    return 0 if g["certified"] else 1


if __name__ == "__main__":
    sys.exit(main())
