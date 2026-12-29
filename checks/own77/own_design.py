#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Bit ownership per build (#77, the bitstream side).  Independent track: reads the exported table
(export_bits.py) and a builds file; imports nothing from the main flow.  It runs where the builds are; only its
findings file (counts, PIP names, bit positions) leaves that machine.

  own_design.py TABLE.jsonl.gz BUILDS.jsonl[.gz] --out findings.json

BUILDS: one JSON line per build:
  {"build": "name", "pips": ["u->v", ...], "set_bits": [[frame, index, plane], ...], "control": false}
  set_bits: the routing bits set in the build beyond the baseline (the same addressing as the table's bits).

Per build, with ON = the build's PIPs and CODE(p) = the table's bits of p:
  D1 missing     a bit of CODE(p), p in ON, is not set                      (the table gives p a bit it does not have,
                                                                             or the PIP list is wrong)
  D2 unowned     a set bit is in no CODE(p), p in ON.  Split: the bit belongs in the table to a PIP that is off
                 ("off-owner"), to no PIP at all ("nobody"); and whether the build has PIPs without a code
                 (then some unowned bits are expected: "build has uncoded PIPs")
  D3 double      a set bit is in CODE(p) and CODE(q) for p, q in ON into different destinations

Over all builds:
  A1 candidate missing bit   (p, b): b is set and unowned in n >= MIN builds that have p, and in no build without
                             p; reported as "n of m builds with p".  The shape of the 21 flaws of #102 (a code
                             lacking a far bit).  n < m is kept on purpose: the one known false probe pass had
                             its missing bits in some uses of the PIP only.
  A2 shared-bit verdict      for each bit the table gives to PIPs of two destinations: in builds where exactly one
                             side is on, is the bit set?  "set with A only: n of m; with B only: n of m".
                             Settles own_static's S1 findings and the worklist of one-side-certified bits.
"""
from __future__ import annotations

import collections
import gzip
import json
import sys

MIN = 3


def opn(p):
    return gzip.open(p, "rt") if p.endswith(".gz") else open(p)


def load_table(path):
    code, cert = {}, {}
    with opn(path) as f:
        for line in f:
            e = json.loads(line)
            cert[e["pip"]] = not e["status"].startswith("not")
            if e.get("bits"):
                code[e["pip"]] = frozenset(tuple(b) for b in e["bits"])
    return code, cert


def norm(p):
    u, _, v = p.partition("->")
    return f"{u.strip()}->{v.strip()}"


def run(code, cert, builds):
    """builds: iterable of dicts -> findings dict."""
    owners = collections.defaultdict(set)
    for p, b in code.items():
        for x in b:
            owners[x].add(p)
    shared = {x: ps for x, ps in owners.items() if len({p.split("->")[1] for p in ps}) > 1}
    cnt = collections.Counter()
    d1, d3 = collections.Counter(), collections.Counter()
    with_p = collections.Counter()                         # builds having p
    unowned_with = collections.Counter()                   # (p, bit): builds with p where bit is set and unowned
    set_in = collections.Counter()                         # bit: builds where it is set and unowned
    a2 = collections.defaultdict(lambda: collections.Counter())
    per_build = []
    for bd in builds:
        cnt["builds"] += 1
        if bd.get("control"):
            cnt["control builds"] += 1
        on = {norm(p) for p in bd["pips"]}
        sb = {tuple(b) for b in bd["set_bits"]}
        nocode = [p for p in on if p not in code]
        owned = collections.defaultdict(set)
        for p in on:
            for x in code.get(p, ()):
                owned[x].add(p)
                if x not in sb:
                    d1[(p, x)] += 1
        un = [x for x in sb if x not in owned]
        for x, ps in owned.items():
            if x in sb and len({p.split("->")[1] for p in ps}) > 1:
                d3[x] += 1
        off = sum(1 for x in un if x in owners)
        cnt["set bits"] += len(sb)
        cnt["D2 unowned bits"] += len(un)
        cnt["D2 unowned, owned in the table by a PIP that is off"] += off
        cnt["D2 unowned, in nobody's code"] += len(un) - off
        cnt["builds with a PIP that has no code"] += bool(nocode)
        cnt["builds with no unowned bit"] += not un
        per_build.append({"build": bd.get("build"), "pips": len(on), "uncoded pips": len(nocode), "set": len(sb),
                          "missing": sum(1 for p in on for x in code.get(p, ()) if x not in sb), "unowned": len(un)})
        for p in on:
            with_p[p] += 1
        for x in un:
            set_in[x] += 1
            for p in on:
                unowned_with[(p, x)] += 1
        for x, ps in shared.items():
            sides = collections.defaultdict(set)
            for p in ps:
                sides[p.split("->")[1]].add(p)
            on_sides = [d for d, pp in sides.items() if pp & on]
            if len(on_sides) == 1:
                a2[x][(on_sides[0], "set" if x in sb else "clear")] += 1
    cand = []
    for (p, x), n in unowned_with.items():
        if n >= MIN and set_in[x] == n:
            cand.append({"pip": p, "certified": cert.get(p, False), "bit": list(x), "builds": n,
                         "of builds with the pip": with_p[p]})
    # a bit that fits several PIPs equally (they always occur together) is reported once per PIP, flagged
    multi = collections.Counter(tuple(c["bit"]) for c in cand)
    for c in cand:
        c["also fits other PIPs"] = multi[tuple(c["bit"])] - 1
    verdicts = []
    for x, c in sorted(a2.items()):
        dests = sorted({d for d, _ in c})
        row = {"bit": list(x), "sides": []}
        for d in dests:
            ps = sorted(p for p in shared[x] if p.split("->")[1] == d)
            row["sides"].append({"destination": d, "pips": [{"pip": p, "certified": cert.get(p, False)} for p in ps],
                                 "alone, bit set": c[(d, "set")], "alone, bit clear": c[(d, "clear")]})
        verdicts.append(row)
    cnt["D1 missing (pip, bit) pairs"] = len(d1)
    cnt["D1 missing, certified PIP"] = sum(1 for (p, _) in d1 if cert.get(p))
    cnt["D3 bits set and doubly owned"] = len(d3)
    cnt["A1 candidate missing bits"] = len(cand)
    cnt["A1 on a certified PIP"] = sum(c["certified"] for c in cand)
    cnt["A2 shared bits seen with one side alone"] = len(verdicts)
    return {"counts": dict(cnt),
            "D1 missing": [{"pip": p, "certified": cert.get(p, False), "bit": list(x), "builds": n,
                            "of builds with the pip": with_p[p]} for (p, x), n in sorted(d1.items())],
            "D3 double": [{"bit": list(x), "builds": n, "pips": sorted(owners[x])} for x, n in sorted(d3.items())],
            "A1 candidates": sorted(cand, key=lambda c: (-c["certified"], c["also fits other PIPs"], -c["builds"], c["pip"])),
            "A2 shared-bit verdicts": verdicts, "per build": per_build}


def main() -> int:
    a = sys.argv[1:]
    if len(a) < 2:
        print(__doc__)
        return 2
    code, cert = load_table(a[0])
    with opn(a[1]) as f:
        r = run(code, cert, (json.loads(line) for line in f if line.strip()))
    for k, v in r["counts"].items():
        print(f"{k}: {v}")
    if "--out" in a:
        json.dump(r, open(a[a.index("--out") + 1], "w"), indent=0)
    return 0


if __name__ == "__main__":
    sys.exit(main())
