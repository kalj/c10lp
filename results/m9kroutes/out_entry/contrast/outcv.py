#!/usr/bin/env python3
"""Verdicts v2 for the M9K output contrast (31 Dec), from outca.py's counts.  Per cell and side:
  companion  = clear in some honoured build with the hop routed (seen apart from the hop: decisive);
  code cell  = set in every build with the hop (>= 3) and in 0 of >= 3 builds with the destination undriven;
  shared?    = set in every build with the hop, and also in some build with the destination undriven (a cell shared
               with another mux or a companion that always comes along: not separated; kept apart, Tycho's B rule);
  follows the destination = set in every build with the hop (>= 3) and in every build with the destination driven by
               another source (>= 3 builds, >= 2 distinct other sources on that side; outc_full_othersources.json):
               the cell goes with the destination being driven, whoever drives it (Tycho's split; a companion);
  undecided  = fewer than 3 builds with the hop, or with every build set but < 3 undriven builds.
A cell's verdict = both sides agree; else "disagree".  Hop: "two-cell code" when every candidate is a companion on both
sides and both code cells are set in every build with the hop on both sides; "third cell" when a candidate is a code
cell on both sides; "shared cell" when a candidate is shared? on both sides; else "undecided".   outcv.py IN.json OUT.json"""
import json, sys, collections
d = json.load(open(sys.argv[1])); OS = json.load(open(__import__("os").environ.get("OUTC_OS", "outc_full_othersources.json")))
def v(s, nsrc):
    wn, ws, un, us, on, os_ = s
    if wn and ws < wn: return "companion"
    if wn < 3: return "undecided"
    if on >= 3 and os_ == on and nsrc >= 2 and not (un >= 3 and us == 0): return "follows the destination"
    if un >= 3 and us == 0: return "code cell"
    if us > 0: return "shared?"
    return "undecided"
res = {}; ct = collections.Counter(); hv = collections.Counter(); byk = collections.Counter()
for h, x in d["hops"].items():
    rows = []
    for c in x["cells"]:
        m, t = c["measure (with n, set, undriven n, set, other source n, set)"], c["test"]
        a, b = v(m, len(OS.get(h, {}).get("measure", ()))), v(t, len(OS.get(h, {}).get("test", ()))); f = a if a == b else "disagree"
        rows.append({**c, "measure verdict v2": a, "test verdict v2": b, "verdict v2": f}); ct[(c["kind"], f)] += 1
    cand = [r for r in rows if r["kind"] == "candidate"]; code = [r for r in rows if r["kind"] == "code cell"]
    code_ok = all(r["measure (with n, set, undriven n, set, other source n, set)"][0] >= 3 and r["test"][0] >= 3 and
                  r["measure (with n, set, undriven n, set, other source n, set)"][1] == r["measure (with n, set, undriven n, set, other source n, set)"][0] and r["test"][1] == r["test"][0] for r in code)
    if any(r["verdict v2"] == "code cell" for r in cand): hvv = "third cell"
    elif code_ok and all(r["verdict v2"] in ("companion", "follows the destination") for r in cand): hvv = "two-cell code"
    elif any(r["verdict v2"] == "shared?" for r in cand): hvv = "shared cell (not separated)"
    else: hvv = "undecided"
    hv[hvv] += 1; byk[(h.split("->")[1].split("_X")[0], hvv)] += 1
    res[h] = {"verdict v2": hvv, "missing output": x["missing output"], "cells": rows}
S = {"cells (kind, verdict)": {f"{a}, {b}": n for (a, b), n in sorted(ct.items())}, "hops": dict(hv), "hops by destination kind": {f"{a}: {b}": n for (a, b), n in sorted(byk.items())}}
print(json.dumps(S, indent=1))
json.dump({"_what": __doc__, "summary": S, "builds": d["summary"]["builds"], "hops": res}, open(sys.argv[2], "w"), indent=1)
