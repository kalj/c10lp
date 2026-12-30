#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Bit ownership per build (#77, the bitstream side).  Independent track: reads the exported table
(export_bits.py) and a builds file; imports nothing from the main flow.  It runs where the builds are; only its
findings file (counts, PIP names, bit positions) leaves that machine.

  own_design.py TABLE.jsonl.gz BUILDS.jsonl[.gz] --out findings.json [--baseline BITS.json]
  own_design.py TABLE.jsonl.gz BUILDS.jsonl[.gz] --judge findings.json --out judged.json      (replication, see below)

--baseline: the bits set in the empty design, as a JSON list.  A code bit that is in the baseline counts as set for
D1 (the builds' set_bits are "beyond the baseline", so such a bit is never in them: 5 of 5 certified D1 pairs in
benny's second run), and the PIPs whose code holds a baseline bit are counted (S5).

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
  A1d destination candidate  for the bits A1 leaves with "no PIP always present": the destinations driven in every
                             build where the bit is set and unowned.  A mux bit shared by siblings falls out of A1
                             the first time a sibling drives the destination (benny's seeded miss: 267 builds with
                             the PIP, 1 with an uncoded sibling); here it is reported per destination with the PIPs
                             seen into it, coded or not.
  Calibration                table lines may carry "validated": true (identical-build evidence).  A candidate on such
                             a PIP is false by construction (our file equalled Quartus's in a design using it), so
                             the validated share among candidates, against the share among all eligible certified
                             PIPs (used in >= MIN builds), measures what the list is worth: equal shares = noise.
  Judge (--judge)            replication of A1 candidates on ANY set of builds, the whole corpus for choice.  Per
                             candidate (PIP u->v, bit): H = builds with the PIP, h of them with the bit set (raw,
                             whoever owns it); K = builds where nothing drives v, k with the bit set; S = builds
                             where another source drives v, s with the bit set.  With H >= 12, K >= 6 and k = 0:
                             "replicated" when the bit is set in at least as many uses as the PIP's least-set code bit
                             (the bits are raw, so a bit of the PIP is there whenever its code bits are), "associated" when 0.9 <= h / H below that (it travels with something that
                             usually accompanies the PIP: a lead for attribution, never a flaw; the R24 bit of the
                             first corpus run, 19,384 of 21,385).  Controls are builds with v undriven, so a mux bit
                             shared with siblings is not refuted by them: s shows it.  Needs unfiltered bits.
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
UNC_MIN = 10       # an uncoded PIP's candidate bits are listed only if it is in this many builds (rare PIPs share everything)
REP_H, REP_K, REP_SHARE = 12, 6, 0.9      # the judge's thresholds (as lib/farrule.py's replicate(), #74)
# (no fixed tolerance for "every use": the candidate is compared with the PIP's own code bits in the same builds.
#  0.2% and then 1% were tried; the whole-corpus lead had its code bits in 411 of 411 uses and the candidate in 407,
#  which is a bit that travels with the PIP, not a bit of it: benny's dual check, 2026-12-30)


def opn(p):
    return gzip.open(p, "rt") if p.endswith(".gz") else open(p)


def load_table(path):
    code, cert = {}, {}
    GOOD.clear()
    with opn(path) as f:
        for line in f:
            e = json.loads(line)
            cert[e["pip"]] = not e["status"].startswith("not")
            if e.get("validated"):
                GOOD.add(e["pip"])
            if e.get("bits"):
                code[e["pip"]] = frozenset(tuple(b) for b in e["bits"])
    return code, cert


GOOD = set()       # PIPs with identical-build evidence (from the table's "validated" field)


def dest(p):
    return p.partition("->")[2]


def judge(cands, builds, code=None):
    """cands: [{"pip", "bit"}, ...]; builds: iterable; code: the table's bits per PIP -> the candidates with their
    counts and a verdict.  "replicated" needs the candidate set in at least as many uses as the PIP's least-set code
    bit (in every use, if the PIP has no code or no table is given)."""
    code = code or {}
    hc = [dict.fromkeys(code.get(norm(c["pip"]), ()), 0) for c in cands]
    by_dest = collections.defaultdict(list)
    for i, c in enumerate(cands):
        by_dest[dest(norm(c["pip"]))].append(i)
    n = [[0] * 6 for _ in cands]                           # H, h, K, k, S, s
    nb = 0
    for bd in builds:
        if bd.get("filtered"):
            continue
        nb += 1
        on = {norm(p) for p in bd["pips"]}
        driven = {dest(p) for p in on}
        sb = {tuple(b) for b in bd["set_bits"]}
        for d, idx in by_dest.items():
            for i in idx:
                c = cands[i]
                a = 0 if norm(c["pip"]) in on else (4 if d in driven else 2)
                n[i][a] += 1
                n[i][a + 1] += tuple(c["bit"]) in sb
                if a == 0:
                    for x in hc[i]:
                        hc[i][x] += x in sb
    out, cnt = [], collections.Counter()
    for c, (H, h, K, k, S, s), hx in zip(cands, n, hc):
        ref = min(hx.values()) if hx else H
        v = ("not measured" if H < REP_H or K < REP_K else
             "replicated" if h >= ref and h >= REP_SHARE * H and k == 0 else
             "associated" if h >= REP_SHARE * H and k == 0 else "not replicated")
        cnt[v] += 1
        out.append({"pip": c["pip"], "bit": list(c["bit"]), "verdict": v, "with the PIP": [h, H],
                    "the PIP's least-set code bit": [ref, H],
                    "destination undriven": [k, K], "another source into the destination": [s, S]})
    return {"builds": nb, "counts": dict(cnt), "judged": out}


def norm(p):
    u, _, v = p.partition("->")
    return f"{u.strip()}->{v.strip()}"


def run(code, cert, builds, baseline=(), good=None):
    """builds: iterable of dicts -> findings dict.  baseline: bits set in the empty design; good: PIPs with
    identical-build evidence (default: the table's)."""
    baseline = {tuple(b) for b in baseline}
    good = GOOD if good is None else good
    owners = collections.defaultdict(set)
    for p, b in code.items():
        for x in b:
            owners[x].add(p)
    shared = {x: ps for x, ps in owners.items() if len({p.split("->")[1] for p in ps}) > 1}
    cnt = collections.Counter()
    d1, d3 = collections.Counter(), collections.Counter()
    with_p = collections.Counter()                         # builds having p
    inter = {}                                             # bit -> the PIPs on in every build where it is set and unowned
    interd = {}                                            # bit -> the destinations driven in every such build
    with_d = collections.Counter()                         # builds driving the destination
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
        driven = frozenset(dest(p) for p in on)
        for d in driven:
            with_d[d] += 1
        nocode = [p for p in on if p not in code]
        owned = collections.defaultdict(set)
        for p in on:
            for x in code.get(p, ()):
                owned[x].add(p)
                if x not in sb and not filt and x not in baseline:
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
                          "missing": 0 if filt else sum(1 for p in on for x in code.get(p, ())
                                                         if x not in sb and x not in baseline),
                          "unowned": len(un)})
        for p in on:
            with_p[p] += 1
        for x in un:
            set_in[x] += 1
            inter[x] = (inter[x] & on) if x in inter else on       # first sight: the build's own set, not a copy
            interd[x] = (interd[x] & driven) if x in interd else driven
        for x, ps in shared.items():
            sides = collections.defaultdict(set)
            for p in ps:
                sides[p.split("->")[1]].add(p)
            on_sides = [d for d, pp in sides.items() if pp & on]
            if len(on_sides) == 1:
                a2[x][(on_sides[0], "set" if x in sb else "clear")] += 1
    cand, cand_d = [], []
    into = collections.defaultdict(list)
    for p in with_p:
        into[dest(p)].append(p)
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
        good_ = [p for p in fit if n / with_p[p] >= RECALL]
        if not good_:
            cnt["A1 bits with no PIP always present (or only common ones)"] += 1
            ds = [d for d in interd[x] if n / with_d[d] >= RECALL]
            if ds and len(ds) <= MAXFIT:
                for d in ds:
                    cand_d.append({"destination": d, "bit": list(x), "builds": n, "of builds driving it": with_d[d],
                                   "also fits other destinations": len(ds) - 1,
                                   "pips into it": [{"pip": p, "builds": with_p[p], "coded": p in code,
                                                     "certified": cert.get(p, False)}
                                                    for p in sorted(into[d], key=lambda q: -with_p[q])[:12]]})
            continue
        if len(good_) > MAXFIT:
            cnt["A1 bits fitting more than MAXFIT PIPs (not listed)"] += 1
            continue
        for p in good_:
            cand.append({"pip": p, "certified": cert.get(p, False), "bit": list(x), "builds": n,
                         "of builds with the pip": with_p[p], "also fits other PIPs": len(good_) - 1,
                         "owned in the table by an off PIP": x in owners, "validated": p in good})
    verdicts = []
    for x, c in sorted(a2.items()):
        dests = sorted({d for d, _ in c})
        row = {"bit": list(x), "sides": []}
        for d in dests:
            ps = sorted(p for p in shared[x] if p.split("->")[1] == d)
            row["sides"].append({"destination": d, "pips": [{"pip": p, "certified": cert.get(p, False)} for p in ps],
                                 "alone, bit set": c[(d, "set")], "alone, bit clear": c[(d, "clear")]})
        verdicts.append(row)
    # calibration: a candidate on a PIP with identical-build evidence is false by construction
    elig = [p for p, m in with_p.items() if m >= MIN and cert.get(p) and p in code]
    cc = [c for c in cand if c["certified"]]
    calib = {"eligible certified PIPs (in >= MIN builds)": len(elig),
             "of them validated": sum(p in good for p in elig),
             "candidates on certified PIPs": len(cc), "of them on validated PIPs": sum(c["validated"] for c in cc),
             "candidates with n = m": sum(c["builds"] == c["of builds with the pip"] for c in cc),
             "of them on validated PIPs (n = m)": sum(c["validated"] for c in cc if c["builds"] == c["of builds with the pip"])}
    s5 = sorted(p for p, b in code.items() if cert.get(p) and b & baseline)
    cnt["S5 certified PIPs with a code bit set in the baseline"] = len(s5)
    cnt["A1d destination candidates"] = len(cand_d)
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
            "calibration": calib, "S5": s5[:5000],
            "A1 uncoded PIPs (bits put down to them)": {p: {"bits": k, "builds": with_p[p]} for p, k in
                                                        uncoded_bits.most_common() if with_p[p] >= UNC_MIN},
            "A1d destination candidates": sorted(cand_d, key=lambda c: (c["also fits other destinations"], -c["builds"])),
            "A1 candidates": sorted(cand, key=lambda c: (-c["certified"], c["also fits other PIPs"], -c["builds"], c["pip"])),
            "A2 shared-bit verdicts": verdicts, "per build": per_build}


def main() -> int:
    a = sys.argv[1:]
    if len(a) < 2:
        print(__doc__)
        return 2
    code, cert = load_table(a[0])
    if "--judge" in a:
        f0 = json.load(opn(a[a.index("--judge") + 1]))
        cands = f0["A1 candidates"] if isinstance(f0, dict) else f0
        with opn(a[1]) as f:
            r = judge(cands, (json.loads(line) for line in f if line.strip()), code)
        print(r["builds"], "builds;", r["counts"])
        if "--out" in a:
            json.dump(r, open(a[a.index("--out") + 1], "w"), indent=0)
        return 0
    base = json.load(open(a[a.index("--baseline") + 1])) if "--baseline" in a else ()
    with opn(a[1]) as f:
        r = run(code, cert, (json.loads(line) for line in f if line.strip()), baseline=base)
    for k, v in r["counts"].items():
        print(f"{k}: {v}")
    if "--out" in a:
        json.dump(r, open(a[a.index("--out") + 1], "w"), indent=0)
    return 0


if __name__ == "__main__":
    sys.exit(main())
