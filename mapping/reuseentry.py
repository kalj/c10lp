#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""#84: write the entry of reused PIPs (out/entry84_codes.json, _keys.json, _base.json; C10LP_ENTRY84, off by default), only if its audit has passed.

  reuseentry.py RECORDS.json AUDIT.json DRAW.json BITS.json [OUT]      (the first three: mapping/reusegate.py; C10LP_GOALD=1)

BITS: {PIP: [[frame, byte, plane], ...]}, in the model's spelling (routegraph.cell_of: never byte 0, the frame marker).
Stops, and writes nothing, if the audit releases no kind, a released PIP has no bits, or a PIP certified already has other bits.
Left out: PIPs the filter refuses, kinds not released, PIPs the audit got no answer for, and PIPs certified already (they have evidence of their own)."""
import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "mapping"))
import reusegate as G  # noqa: E402


def sha(p: str) -> str:
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def choose(rec: dict, audit: dict, draw: list, bits: dict, strict: dict, held: tuple) -> tuple:
    """({PIP: bits} to enter, {kind: why it's released}, counts).  SystemExit: nothing may be written."""
    passed = {p: r for p, r in rec.items() if G.refuse(p, r, held) is None}
    verdict = G.release(passed, audit, draw)
    kinds = {k: why for k, (ok, why) in verdict.items() if ok}
    if not kinds or any("STOP" in why for ok, why in verdict.values()):
        raise SystemExit("STOP: the audit releases nothing: " + "; ".join(f"{k}: {why}" for k, (_ok, why) in verdict.items()))
    silent = G.unanswered(audit)
    want = [p for p in sorted(passed) if G.kind(p) in kinds and p not in silent]
    norm = lambda b: sorted([int(x) for x in c] for c in b)
    for p in want:
        b = bits.get(p)
        if not b or any(len(c) != 3 or c[1] == 0 for c in b):
            raise SystemExit(f"STOP: {p} has no bits, or one spelled with byte 0")
        if p in strict and norm(strict[p]) != norm(b):
            raise SystemExit(f"STOP: {p} is certified already, with other bits")
    new = {p: norm(bits[p]) for p in want if p not in strict}
    return new, kinds, {"passed the filter": len(passed), "no answer in the audit": len(silent & set(passed)), "certified already": len(want) - len(new), "entered": len(new)}


def main() -> int:
    a = sys.argv[1:5]
    out = sys.argv[5] if len(sys.argv) > 5 else os.path.join(HERE, "out")
    rec, audit, draw, bits = (json.load(open(f)) for f in a)
    strict = json.load(open(os.path.join(HERE, "out", "strict_switches_goald.json")))
    new, kinds, n = choose(rec, audit, draw, bits, strict, G.held_lists())
    about = "#84: feature bits reused from other positions of the class (C10LP_ENTRY84), written by mapping/reuseentry.py"
    for f, d in (("entry84_codes.json", {"_about": about, **new}), ("entry84_keys.json", {"_about": about, "keys": {}, "reused": new})):
        json.dump(d, open(os.path.join(out, f), "w"), indent=0, sort_keys=True)
    json.dump({"files": {f: sha(os.path.join(out, f)) for f in ("entry84_codes.json", "entry84_keys.json")},
               "audit": {"released": kinds, "drawn": len(draw), "counts": n, "sha256": dict(zip(("records", "audit", "draw", "bits"), map(sha, a))),
                         "filter": sha(os.path.join(HERE, "mapping", "reusegate.py"))}}, open(os.path.join(out, "entry84_base.json"), "w"), indent=1)
    print(n, kinds)
    return 0


if __name__ == "__main__":
    sys.exit(main())
