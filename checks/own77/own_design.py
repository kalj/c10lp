#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Bit ownership per build (#77, the bitstream side).  Independent track: reads the exported table
(export_bits.py) and a builds file; imports nothing from the main flow.  It runs where the builds are; only its
findings file (counts, PIP names, bit positions) leaves that machine.

  own_design.py TABLE.jsonl.gz BUILDS.jsonl[.gz] --out findings.json

BUILDS: one JSON line per build:
  {"build": "name", "pips": ["u->v", ...], "set_bits": [[frame, index, plane], ...], "control": false}
  set_bits: the bits set in the build beyond the baseline (the same addressing as the table's bits).  For D1 the
  list must not be filtered by zone: a code bit outside the filter reads as missing (benny's first run: 2,889 of
  2,927 D1 instances).  If it is filtered, add "filtered": true to the build and D1 is skipped for it.

Per build, with ON = the build's PIPs and CODE(p) = the table's bits of p:
  D1 missing     a bit of CODE(p), p in ON, is not set                      (the table gives p a bit it does not have,
                                                                             or the PIP list is wrong)
  D2 unowned     a set bit is in no CODE(p), p in ON.  Split: the bit belongs in the table to a PIP that is off
                 ("off-owner"), to no PIP at all ("nobody"); and whether the build has PIPs without a code
                 (then some unowned bits are expected: "build has uncoded PIPs")
  D3 double      a set bit is in CODE(p) and CODE(q) for p, q in ON into different destinations

Over all builds:
  A1 candidate missing bit   for each bit x that is set and unowned in n >= MIN builds: I(x) = the PIPs that are on
                             in EVERY one of those builds (so x is never set without them).  Then
                               - I(x) holds a PIP with no code: x is put down to that PIP ("explained by an uncoded
                                 PIP": a candidate code for it, counted, listed per PIP) and is no candidate;
                               - else each coded p in I(x) with n / m >= RECALL (m = builds with p) is a candidate,
                                 reported with n, m and how many PIPs fit; only bits with at most MAXFIT fitting
                                 PIPs are listed (the rest are counted).
                             The shape of #102's flaws (a code lacking a far bit).  n < m is allowed on purpose:
                             the one known false probe pass had its missing bits in some uses of the PIP only.
                             Memory: one PIP set per bit, shrinking by intersection (v1 kept a counter per
                             (PIP, bit) pair: 60 GB on 500 builds, benny 2026-12-29).
  A2 shared-bit verdict      for each bit the table gives to PIPs of two destinations: in builds where exactly one
                             side is on, is the bit set?  "set with A only: n of m; with B only: n of m".
                             Settles own_static's S1 findings and the worklist of one-side-certified bits.
"""
from __future__ import annotations

import collections
import gzip
import json
import sys

MIN = 3            # builds a bit must be seen unowned in
RECALL = 0.3       # the share of the PIP's builds that must show the bit
MAXFIT = 3         # list a bit only if at most this many coded PIPs fit it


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
    inter = {}                                             # bit -> the PIPs on in every build where it is set and unowned
    set_in = collections.Counter()                         # bit: builds where it is set and unowned
    a2 = collections.defaultdict(lambda: collections.Counter())
    per_build = []
    for bd in builds:
        cnt["builds"] += 1
        if bd.get("control"):
            cnt["control builds"] += 1
        on = frozenset(norm(p) for p in bd["pips"])
        filt = bool(bd.get("filtered"))
        cnt["builds with filtered set bits (D1 skipped)"] += filt
        sb = {tuple(b) for b in bd["set_bits"]}
        nocode = [p for p in on if p not in code]
        owned = collections.defaultdict(set)
        for p in on:
            for x in code.get(p, ()):
                owned[x].add(p)
                if x not in sb and not filt:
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
                          "missing": 0 if filt else sum(1 for p in on for x in code.get(p, ()) if x not in sb),
                          "unowned": len(un)})
        for p in on:
            with_p[p] += 1
        for x in un:
            set_in[x] += 1
            inter[x] = (inter[x] & on) if x in inter else on       # first sight: the build's own set, not a copy
        for x, ps in shared.items():
            sides = collections.defaultdict(set)
            for p in ps:
                sides[p.split("->")[1]].add(p)
            on_sides = [d for d, pp in sides.items() if pp & on]
            if len(on_sides) == 1:
                a2[x][(on_sides[0], "set" if x in sb else "clear")] += 1
    cand = []
    uncoded_bits = collections.Counter()
    for x, n in set_in.items():
        if n < MIN:
            cnt["A1 unowned bits seen in fewer than MIN builds"] += 1
            continue
        fit = inter[x]
        unc = [p for p in fit if p not in code]
        if unc:
            cnt["A1 bits explained by an uncoded PIP"] += 1
            for p in unc:
                uncoded_bits[p] += 1
            continue
        good = [p for p in fit if n / with_p[p] >= RECALL]
        if not good:
            cnt["A1 bits with no PIP always present (or only common ones)"] += 1
            continue
        if len(good) > MAXFIT:
            cnt["A1 bits fitting more than MAXFIT PIPs (not listed)"] += 1
            continue
        for p in good:
            cand.append({"pip": p, "certified": cert.get(p, False), "bit": list(x), "builds": n,
                         "of builds with the pip": with_p[p], "also fits other PIPs": len(good) - 1,
                         "owned in the table by an off PIP": x in owners})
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
    cnt["A1 uncoded PIPs with candidate code bits"] = len(uncoded_bits)
    cnt["A1 on a certified PIP"] = sum(c["certified"] for c in cand)
    cnt["A2 shared bits seen with one side alone"] = len(verdicts)
    return {"counts": dict(cnt),
            "D1 missing": [{"pip": p, "certified": cert.get(p, False), "bit": list(x), "builds": n,
                            "of builds with the pip": with_p[p]} for (p, x), n in sorted(d1.items())],
            "D3 double": [{"bit": list(x), "builds": n, "pips": sorted(owners[x])} for x, n in sorted(d3.items())],
            "A1 uncoded PIPs (bits put down to them)": dict(uncoded_bits.most_common(2000)),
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
