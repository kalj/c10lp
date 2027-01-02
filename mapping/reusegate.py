#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""#84: which PIPs may get the feature bits measured at other positions of their class (the proposed evidence rule; Karl decides, nothing uses this yet).

  reusegate.py RECORDS.json [AUDIT.json]   -> counts per reason; with the audit, whether each kind may be released

The class measurement only supplies what to check.  **The check at the PIP's own position carries the safety** and is never relaxed "because the
classes were always right" (Kepler, #84).  Everything unknown or missing in a record refuses the PIP.

RECORDS: {pip: {"kind": "C4>R4", "class": key, "src": [x, y], "dst": [x, y],
                "measured": [{"pos": name, "bits": digest relative to the anchor or null, "runs": equal runs, "flag": open far or extra bit}, ...],
                "own": {"verdict": "agree" | ..., "builds": [[driver of the source wire, [continuations of the target wire]], ...]},
                "certified_into": a certified PIP leads into the target wire}}
AUDIT: {pip: {"kind", "class", "groups": [...], "how": "probe" | "design", "outcome": "equal" | "more" | "missing" | "other" | "unanswered",
              "own_bits": (designs) no other routed PIP shares one of its bits}}
Names and digests only: the feature bits themselves are not needed here.
"""
import collections
import json
import sys

KINDS = ("C4>R4", "R4>R4")                   # each further kind needs a reuse test, a corpus check and Karl's word of its own
X, Y = (3, 36), (2, 27)                      # the interior
HOLE = (1, 10, 14, 20)                       # x0, x1, y0, y1: the hole at the left and its neighbours
GROUPS = ("shape", "edge", "two builds")     # where a failure is expected first
PER_GROUP, MAX_WRONG = 60, 10                # audited per group; bound on the error rate (95%) x PIPs released


def outside(p) -> bool:
    return not (X[0] <= p[0] <= X[1] and Y[0] <= p[1] <= Y[1])


def at_hole(p) -> bool:
    return HOLE[0] <= p[0] <= HOLE[1] and HOLE[2] <= p[1] <= HOLE[3]


def builds_enough(builds) -> bool:
    """Three builds, or two with different drivers of the source wire and no continuation of the target wire in common."""
    b = [(d, frozenset(c)) for d, c in builds]
    return len(b) >= 3 or len(b) == 2 and None not in (b[0][0], b[1][0]) and b[0][0] != b[1][0] and bool(b[0][1]) and bool(b[1][1]) and not b[0][1] & b[1][1]


def refuse(r: dict) -> str | None:
    """Why this PIP doesn't qualify; None: it does."""
    if r.get("kind") not in KINDS:
        return "kind not covered"
    ends = (r.get("src"), r.get("dst"))
    if None in ends or any(outside(p) for p in ends):
        return "not in the interior"
    if any(at_hole(p) for p in ends):
        return "at the hole"
    m = r.get("measured") or []
    if any(e.get("flag", True) for e in m):
        return "class: open flag"
    if len({e.get("pos") for e in m if e.get("pos") and e.get("bits") and e.get("runs", 0) >= 2}) < 3:
        return "class: fewer than 3 positions in two runs"
    if len({e.get("bits") for e in m}) != 1:
        return "class: positions differ"
    own = r.get("own") or {}
    if own.get("verdict") != "agree":
        return f"own position: {own.get('verdict') or 'not checked'}"
    if not builds_enough(own.get("builds") or []):
        return "own position: too few independent builds"
    if r.get("certified_into") is not True:
        return "no certified PIP into the target wire"
    return None


def release(passed: dict, audit: dict) -> dict:
    """{kind: (may it be released, why)}.  passed: {pip: record} that refuse() lets through.  One wrong answer stops its kind."""
    out = {}
    for kind in KINDS:
        n = sum(r["kind"] == kind for r in passed.values())
        a = {p: e for p, e in audit.items() if e.get("kind") == kind}
        wrong = sorted(p for p, e in a.items() if e.get("outcome") not in ("equal", "unanswered"))
        stray = sorted(set(a) - set(passed))
        good = {p: e for p, e in a.items() if p in passed and e.get("outcome") == "equal" and (e.get("how") == "probe" or e.get("how") == "design" and e.get("own_bits") is True)}
        per = {g: sum(g in e.get("groups", ()) for e in good.values()) for g in GROUPS}
        bound = 3 * n / len(good) if good else float("inf")                          # 0 wrong of k: rate below 3/k at 95%
        what = f"{n} PIPs, {len(good)} clean checks in {len({e.get('class') for e in good.values()})} classes, at most {bound:.1f} wrong at 95%"
        if wrong:
            out[kind] = False, f"STOP, {len(wrong)} wrong: {', '.join(wrong[:5])}"
        elif stray:
            out[kind] = False, f"{len(stray)} audited PIPs didn't pass the rule (the audit is drawn from those that did): {stray[0]}"
        elif not n:
            out[kind] = False, "nothing to release"
        elif bound >= MAX_WRONG:
            out[kind] = False, f"too few checks: {what}, must be below {MAX_WRONG}"
        elif min(per.values()) < PER_GROUP:
            out[kind] = False, f"fewer than {PER_GROUP} checks in a risky group: {per}"
        else:
            out[kind] = True, what
    return out


def main() -> int:
    rec = json.load(open(sys.argv[1]))
    why = {p: refuse(r) for p, r in rec.items()}
    for k, v in collections.Counter((rec[p].get("kind"), w or "QUALIFIES") for p, w in why.items()).most_common():
        print(f"{v:7d}  {k[0]}: {k[1]}")
    if len(sys.argv) > 2:
        for kind, (ok, text) in release({p: rec[p] for p, w in why.items() if w is None}, json.load(open(sys.argv[2]))).items():
            print(f"{kind}: {'may be released' if ok else 'NOT released'}: {text}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
