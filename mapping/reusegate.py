#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""#84: which PIPs may get the feature bits measured at other positions of their class (the proposed evidence rule; Karl decides, nothing uses this yet).

  reusegate.py RECORDS.json [AUDIT.json DRAW.json]   -> counts per reason; with the audit, whether each kind may be released

The class measurement only supplies what to check.  **The check at the PIP's own position carries the safety** and is never relaxed "because the
classes were always right" (Kepler, #84).  Everything unknown or missing in a record refuses the PIP.

RECORDS: {pip: {"class": key, "gap": frames between the two wires' columns, "other_shape": its shape differs from that of every measured position that counts (checks/84),
                "measured": ALL measured positions of the class, none left out: [{"pip": name, "gap": its own, "bits": digest relative to the anchor or null, "runs": equal runs, "flag": an open far or extra bit}, ...],
                "own": {"verdict": "agree" | ..., "builds": [{"build": name, "driver": of the source wire, "on": [continuations of the target wire]}, ...]},
                "certified_into": a certified PIP leads into the target wire}}
AUDIT: {pip: {"how": "probe" | "design", "design": name, "own_bits": (designs) no other routed PIP of the design shares one of its bits,
              "outcome": "equal" | "more" | "missing" | "other" | "unanswered"}}
  A design that differs from Quartus's build is "other" for every reused PIP in it; "unanswered" exists for probes only.
DRAW: [pip, ...] as written and hashed before the first build; the audit must hold every one of them.
A PIP's kind, place and risky groups come from its name and its record, never from a label in the audit (Kepler's review, 2 January 2027).
Names and digests only: the feature bits themselves are not needed here.
"""
import collections
import gzip
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KINDS = ("C4>R4", "R4>R4")                   # each further kind needs a reuse test, a corpus check and Karl's word of its own
X, Y = (3, 36), (2, 27)                      # the interior
HOLE = (1, 10, 14, 20)                       # x0, x1, y0, y1
REACH = {"C4": (1, 4), "R4": (4, 1)}         # columns, rows from a wire's name to where it may still lead: a name outside the hole can reach into it
GROUPS = ("shape", "edge", "two builds", "gap")  # where a failure is expected first
PER_GROUP, MAX_WRONG = 60, 10                # audited per group (or all there are); bound on the error rate (95%) x PIPs released
PER_CLASS, PER_DESIGN, UNANSWERED = 10, 50, 0.1  # checks counted per class and per design; share of the draw that may stay unanswered
CLASSES = 0.5                                # share of the released classes that the checks must reach
OUTCOMES = ("equal", "more", "missing", "other", "unanswered")
NAME = re.compile(r"([A-Z0-9_]+)_X(\d+)_Y(\d+)_N\d+_I\d+")


def ends(pip: str):
    """((type, x, y) of the source wire, of the target wire), from the name; None if it isn't one."""
    m = [NAME.fullmatch(w) for w in pip.split("->")]
    return tuple((w[1], int(w[2]), int(w[3])) for w in m) if len(m) == 2 and all(m) else None


def kind(pip: str) -> str | None:
    e = ends(pip)
    return f"{e[0][0]}>{e[1][0]}" if e else None


def at_hole(w) -> bool:
    dx, dy = REACH.get(w[0], (4, 4))
    return HOLE[0] - dx <= w[1] <= HOLE[1] + dx and HOLE[2] - dy <= w[2] <= HOLE[3] + dy


def whole(n) -> bool:
    return type(n) is int


def builds_enough(builds) -> bool:
    """Different builds, with at least two different drivers of the source wire and two different continuations of the target wire: three such
    builds, or two without a continuation in common.  A build whose driver or continuation the corpus index can't name ("driver": null,
    "on": []) never counts; its bits were still compared for the verdict."""
    b = {}
    for e in builds:
        if not isinstance(e, dict) or not (isinstance(e.get("build"), str) and e["build"]) or e["build"] in b:
            return False
        if "driver" in e and "on" in e and (e["driver"] is None or e["on"] == []):
            continue
        on = e.get("on")
        if not isinstance(on, list) or not on or not all(isinstance(w, str) and NAME.fullmatch(w) for w in [e.get("driver"), *on]):
            return False
        b[e["build"]] = (e["driver"], frozenset(on))
    v = list(set(b.values()))                # the same driver and the same continuations again is one observation
    if len({d for d, _ in v}) < 2 or len({c for _, c in v}) < 2:
        return False
    return len(v) >= 3 or not v[0][1] & v[1][1]


def misplaced(pip: str) -> str | None:
    e = ends(pip)
    if any(not (X[0] <= w[1] <= X[1] and Y[0] <= w[2] <= Y[1]) for w in e):
        return "not in the interior"
    return "at the hole" if any(at_hole(w) for w in e) else None


def held_lists() -> tuple:
    """(PIPs that reuse must never bring back, guarded wires, held classes).  A missing file stops the run."""
    def load(f):
        p = os.path.join(HERE, f)
        return json.load(gzip.open(p) if f.endswith(".gz") else open(p))
    a = load("out/assoc_hold.json")
    bad = set(a["held"]) | set(load("out/d1_excluded.json")["excluded"]) | {h for h, e in load("out/hopfix.json").items() if isinstance(e, dict) and e.get("refused")}
    bad |= {h for h in re.findall(r"[A-Z0-9_]+->[A-Z0-9_]+", json.dumps(load("docs/goal_d/e56_cut.json.gz"))) if ends(h)}
    wires = set(load("docs/goal_d/guard_wires.json")["wires"])
    if len(bad) < 90000 or len(wires) < 237:
        raise SystemExit(f"STOP: the lists of held PIPs look incomplete ({len(bad)} PIPs, {len(wires)} wires)")
    return bad, wires, set(a["held_class_keys"])


def refuse(pip: str, r: dict, held: tuple) -> str | None:
    """Why this PIP doesn't qualify; None: it does."""
    if kind(pip) not in KINDS:
        return "kind not covered"
    if misplaced(pip):
        return misplaced(pip)
    if pip in held[0]:
        return "held, cut or refused before"
    if set(pip.split("->")) & held[1]:
        return "a guarded wire"
    if not (isinstance(r.get("class"), str) and r["class"]) or not whole(r.get("gap")) or type(r.get("other_shape")) is not bool:
        return "record incomplete"
    if r["class"] in held[2]:
        return "class held"
    m = r.get("measured") or []
    if any(q.get("flag") is not False for q in m):
        return "class: open flag"
    if any(kind(q.get("pip") or "") != kind(pip) or not whole(q.get("gap")) for q in m):
        return "class: a measured position of another kind, or incomplete"
    if any(not whole(q.get("runs")) or q["runs"] < 2 or not q.get("bits") for q in m):
        return "class: a measured position not answered in two runs"
    if len({q["bits"] for q in m}) > 1:      # wherever they are: a class that differs at the hole misses something, perhaps elsewhere too
        return "class: positions differ"
    good = [q for q in m if not (misplaced(q["pip"]) or q["pip"] in held[0] or set(q["pip"].split("->")) & held[1])]
    if len({q["pip"] for q in good}) < 3:
        return "class: fewer than 3 positions that are not held, at the hole or outside the interior"
    if pip in {q["pip"] for q in m}:
        return "measured itself: its own evidence, not reuse"
    if r["gap"] not in {q["gap"] for q in good}:
        return "column distance not measured in the class"
    own = r.get("own") or {}
    if own.get("verdict") != "agree":
        return f"own position: {own.get('verdict') or 'not checked'}"
    if not builds_enough(own.get("builds") or []):
        return "own position: too few independent builds"
    if r.get("certified_into") is not True:
        return "no certified PIP into the target wire"
    return None


def groups(pip: str, r: dict) -> set:
    """The risky groups a PIP that passed refuse() belongs to (it may be in several)."""
    g = {"shape"} if r["other_shape"] else set()
    if any(w[1] in X or w[2] in Y for w in ends(pip)):
        g.add("edge")
    if len({b["build"] for b in r["own"]["builds"]}) == 2:
        g.add("two builds")
    if {q["gap"] for q in r["measured"]} != {r["gap"]}:
        g.add("gap")
    return g


def release(passed: dict, audit: dict, draw: list) -> dict:
    """{kind: (may it be released, why)}.  passed: {pip: record} that refuse() lets through.  One wrong answer stops its kind; a faulty audit stops all.
    An unanswered PIP isn't released with its kind: unanswered(audit) lists those to leave out."""
    lost = sorted(set(draw) ^ set(audit))
    if lost:
        return {k: (False, f"STOP, faulty audit: {len(lost)} PIPs are only in the draw or only in the audit: {lost[0]}") for k in KINDS}
    for p, e in audit.items():
        text = None if p in passed else "didn't pass the rule (the audit is drawn from those that did)"
        if text is None and (e.get("outcome") not in OUTCOMES or e.get("how") not in ("probe", "design")
                             or e["how"] == "design" and (e["outcome"] == "unanswered" or not (e.get("design") and type(e.get("own_bits")) is bool))):
            text = "has an incomplete audit record"
        if text:
            return {k: (False, f"STOP, faulty audit: {p} {text}") for k in KINDS}
    out = {}
    for k in KINDS:
        pool = {p: groups(p, r) for p, r in passed.items() if kind(p) == k}
        a = {p: e for p, e in audit.items() if p in pool}
        wrong = sorted(p for p, e in a.items() if e["outcome"] in ("more", "missing", "other"))
        silent = sum(e["outcome"] == "unanswered" for e in a.values())
        good, per_c, per_d = [], collections.Counter(), collections.Counter()
        for p, e in sorted(a.items()):
            c, d = passed[p]["class"], e.get("design")
            if e["outcome"] != "equal" or e["how"] == "design" and (e["own_bits"] is not True or per_d[d] >= PER_DESIGN) or per_c[c] >= PER_CLASS:
                continue
            per_c[c] += 1
            per_d[d] += e["how"] == "design"
            good.append(p)
        short = {g: (n, need) for g in GROUPS for n, need in [(sum(g in pool[p] for p in good), min(PER_GROUP, sum(g in v for v in pool.values())))] if n < need}
        bound = 3 * len(pool) / len(good) if good else float("inf")                  # 0 wrong of n: rate below 3/n at 95%
        classes = len({passed[p]["class"] for p in pool})
        what = (f"{len(pool) - silent} PIPs ({silent} unanswered left out), {len(good)} checks counted in {len(per_c)} of {classes} classes, at most {bound:.1f} wrong at 95% "
                "if errors at different positions of a class are independent")
        if wrong:
            out[k] = False, f"STOP, {len(wrong)} wrong: {', '.join(wrong[:5])}"
        elif not pool:
            out[k] = False, "nothing to release"
        elif silent > UNANSWERED * len(a):
            out[k] = False, f"too many unanswered: {what}"
        elif bound >= MAX_WRONG:
            out[k] = False, f"too few checks: {what}, must be below {MAX_WRONG}"
        elif len(per_c) < CLASSES * classes:
            out[k] = False, f"too few classes checked: {what}"
        elif short:
            out[k] = False, f"too few checks in a risky group (have, need): {short}"
        else:
            out[k] = True, what
    return out


def unanswered(audit: dict) -> set:
    return {p for p, e in audit.items() if e.get("outcome") == "unanswered"}


def main() -> int:
    rec = json.load(open(sys.argv[1]))
    held = held_lists()
    why = {p: refuse(p, r, held) for p, r in rec.items()}
    for k, v in collections.Counter((kind(p), w or "QUALIFIES") for p, w in why.items()).most_common():
        print(f"{v:7d}  {k[0]}: {k[1]}")
    if len(sys.argv) > 2:
        for k, (ok, text) in release({p: rec[p] for p, w in why.items() if w is None}, json.load(open(sys.argv[2])), json.load(open(sys.argv[3]))).items():
            print(f"{k}: {'may be released' if ok else 'NOT released'}: {text}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
