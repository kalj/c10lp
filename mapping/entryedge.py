#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""#74 / #84, the edge C4 entry (C10LP_ENTRY74, off by default; needs Karl's decision): switches out of and into the
C4 wires that are cut short at the die's edges and the hole (start rows 0, 1, 15, 20, 26 to 28), each measured at its own position from the corpus and passed by sweep + dual on builds the measurement
didn't see.  From benny's candidate files (results/c4y0-li-hops, results/c4y0-drivers/width_key, results/edge-c4: entry_candidates.json.gz):

  entryedge.py CANDIDATES.json[.gz] [...] [--leave-out FINDINGS.json ...] [--one-cell SCAN.json.gz ...]   -> out/entry74_codes.json, out/entry74_keys.json

A hop is taken only if its verdict is "in", it has >= 10 measuring uses and >= 10 held-out uses with every cell set in
all of them (Kepler, #74 comment 8237927009), it isn't named in a findings file (every hop in it stays out), a dual of 0, the sweep says pass, and the model has no code for it (the entry adds, it never overrides).  Anything
else stops the build of the entry or is counted as left out.  A hop whose model code the measurement confirms
is in the keys file only, and only if a measurement at its position was all it lacked.  The certifier has a tier of its own for them
(keys file: "heldout"; "measured in the corpus, held out"), with every other gate in force."""
import collections
import gzip
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping", "nextpnr")]
OUT = os.path.join(HERE, "out")
_C4 = re.compile(r"C4_X\d+_Y(\d+)_N0_I(\d+)$")
_END = re.compile(r"(?:R4|C4|LE_BUFFER|LOCAL_INTERCONNECT)_X\d+_Y\d+_N0_I\d+$")


def edge_switch(h: str) -> bool:
    """A switch between known kinds of wire with an edge C4 on one side: start row 0, 1, 26 to 28, or 15 / 20 (the hole)."""
    ends = h.split("->")
    if len(ends) != 2 or not all(map(_END.match, ends)) or ends[0].startswith("LOCAL"):
        return False
    return any((m := _C4.match(e)) and int(m[1]) in (0, 1, 15, 20, 26, 27, 28) for e in ends)


# a hop the model has a code for, refused only for want of a measurement at its own position: this is one
WANTS_MEASUREMENT = ("not measured", "not: next to the LAB grid's hole (class codes don't apply)")
HAS_CODE = "the model has a code already"


def confirms(h: str, e: dict, model, status) -> str | None:
    """A hop with a model code that passed every other rule (HAS_CODE): None if the measurement equals the model's code
    and is all that was missing, else why it isn't taken.  Holds and refusals of any other kind stay in force."""
    u, v = h.split("->")
    if sorted(map(tuple, model.bits(u, v))) != sorted(map(tuple, e["class code"])):
        return "the model's code differs"
    st = status(u, v)
    return None if st in WANTS_MEASUREMENT else "certified already" if not st.startswith("not") else "stays: " + st[:60]


def findings(path: str) -> set:
    """The hops a findings file (Kepler's) names to be left out: every section but those called "look at"; a section lists
    hops, or classes with their "hops"."""
    out = set()
    for name, part in json.load(open(path)).items():
        if name.startswith("look at") or not isinstance(part, (dict, list)):
            continue
        for x in part:
            v = part[x] if isinstance(part, dict) else None
            if isinstance(v, dict) and "->" not in x:
                out |= set(v.get("hops", ()))
            else:
                h = x if isinstance(x, str) else x.get("hop", "") if isinstance(x, dict) else x[0]
                out |= {h} if "->" in h else set()
    if not out:
        raise SystemExit(f"no hop found in {path}")
    return out


def one_cell(h: str, e: dict, scan: dict) -> str | None:
    """A one-cell code into a C4 from an R4 or C4 is taken only if a scan without the undriven subtraction found no other
    cell set in every use (Kepler, #74 comment 8239173943: the subtraction would remove a cell shared with another mux)."""
    if len(e.get("class code") or ()) != 1 or not h.startswith(("R4_", "C4_")) or "->C4_" not in h:
        return None
    if h not in scan:
        return "one cell: not scanned for a lost one"
    return "one cell: another is set in every use" if scan[h]["set in every use"] else None


def why_not(h: str, e: dict, model, kind=edge_switch) -> str | None:
    """None if the hop is taken, else the reason it isn't (kind: which switches the entry is for)."""
    if e.get("verdict") != "in":
        return "verdict: " + str(e.get("reason", "out"))[:60]
    if not kind(h):
        return "not an edge C4 switch"
    c = e.get("class code")
    if not c or any(len(x) != 3 for x in c) or len({tuple(x) for x in c}) != len(c):
        return "no code"
    # the driver file names the two halves of the corpus: measured on half A, checked on half B
    measured, held = e.get("probe uses", e.get("half-A uses", 0)), e.get("corpus uses", e.get("half-B uses", 0))
    if measured < 10 or held < 10:
        return "thin: fewer than 10 uses"
    far = [v for k, v in e.items() if k.startswith("far cells")]
    if not far or any(far):                              # one list, or one per half of the corpus
        return "far cells" if any(far) else "no far-cell search"
    if e.get("uses with all cells set") != held or e.get("sweep") != "pass":
        return "sweep"
    if e.get("dual max k/K") != 0:
        return "dual"
    u, v = h.split("->")
    if model.bits(u, v):
        return HAS_CODE
    return None


def off_block(codes: dict) -> dict:
    """{source: reason} for the inputs of one mux ({source: [(frame, bit, plane)]}) whose code can't be trusted by position.
    All inputs of an R4 / C4 / local-line mux sit in one block, 4 frames by 2 rows (every such mux of the released table does).
    A cell elsewhere belongs to a neighbour that was there in every use: C4_X17_Y1_I54 -> C4_X17_Y0_I27, 30 uses, sweep and
    dual clean, was a false certificate (rd270156, 31 Dec).  With fewer than two other inputs there's no block to compare with."""
    import lutpos as LP
    pos = {u: {(f, i + LP.PLANE_START[p]) for f, i, p in c} for u, c in codes.items() if c}
    box = lambda cs: tuple(g(x[k] for x in cs) for k in (0, 1) for g in (min, max))  # noqa: E731
    fits = lambda b: b[1] - b[0] <= 3 and b[3] - b[2] <= 1  # noqa: E731
    if len(pos) < 3:
        return dict.fromkeys(pos, "too few inputs to know the mux block")
    if fits(box(set().union(*pos.values()))):
        return {}
    rest = {u: set().union(*(c for w, c in pos.items() if w != u)) for u in pos}
    bad = {u for u in pos if fits(box(rest[u]))}
    if len(bad) != 1:                                    # not one stray code: none of them is trusted
        bad = set(pos)
    return dict.fromkeys(bad, "a cell outside the mux block")


def main() -> int:
    os.environ["C10LP_GOALD"], os.environ["C10LP_ENTRY74"] = "1", "0"
    import certify as C
    import entrybase
    import switchmodel as S
    m, take, left = S.Model(), {}, collections.Counter()
    strict = C.Strict(m)
    a, stay_out, confirmed = sys.argv[1:], set(), set()
    while "--leave-out" in a:
        i = a.index("--leave-out")
        stay_out |= findings(a[i + 1])
        del a[i:i + 2]
    scan = {}
    while "--one-cell" in a:
        i = a.index("--one-cell")
        scan.update(json.load(gzip.open(a[i + 1], "rt"))["hops"])
        del a[i:i + 2]
    for p in a:
        for h, e in json.load(gzip.open(p, "rt") if p.endswith(".gz") else open(p))["hops"].items():
            r = "named in a findings file" if h in stay_out and e.get("verdict") == "in" else why_not(h, e, m)
            has = r == HAS_CODE
            if r is None:
                r = one_cell(h, e, scan)
            if has:
                r = confirms(h, e, m, strict.status)
            if r:
                left[r] += 1
            elif h in take and take[h]["cells"] != sorted(map(list, e["class code"])):
                raise SystemExit(f"entryedge: two codes for {h}")
            else:
                take[h] = {"cells": sorted(map(list, e["class code"])), "held-out uses": e.get("corpus uses", e.get("half-B uses"))}
                confirmed |= {h} if has else set()
    released, mux = json.load(open(os.path.join(OUT, "strict_switches_goald.json"))), collections.defaultdict(dict)
    into = {h.split("->")[1] for h in take}
    for h in released:
        if "->" in h and h.split("->")[1] in into:
            mux[h.split("->")[1]][h.split("->")[0]] = m.bits(*h.split("->"))
    for h, t in take.items():
        mux[h.split("->")[1]][h.split("->")[0]] = t["cells"]
    for v, codes in mux.items():
        for u, r in off_block(codes).items():
            if take.pop(f"{u}->{v}", None):
                confirmed.discard(f"{u}->{v}")
                left[r] += 1
    if not take:
        raise SystemExit("entryedge: no hop taken")
    about = "edge C4 entry (#74, C10LP_ENTRY74, off by default): mapping/entryedge.py"
    json.dump({"_about": about, **{h: t["cells"] for h, t in sorted(take.items()) if h not in confirmed}}, open(os.path.join(OUT, "entry74_codes.json"), "w"), indent=0)
    json.dump({"_about": about, "keys": {}, "heldout": dict(sorted(take.items()))}, open(os.path.join(OUT, "entry74_keys.json"), "w"), indent=0)
    entrybase.write("entry74", released, take)
    print(f"{len(take)} hops taken, {len(confirmed)} of them with the model's own code confirmed; left out: {dict(left.most_common())}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
