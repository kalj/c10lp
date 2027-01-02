# compare84.py v4 (2 Jan ~19:50, before any audit answer is read; replaces v3 66d119b5; Kepler on #84, comment 8313895304): "judge found no bits"
# is listed, not a stop (no evidence against the prediction when every predicted bit is set in every routing build); an empty prediction is an
# error; the audit holding exactly the draw is an explicit error; a chunk named twice is refused.
# v3's header (2 Jan ~19:35; replaced v2 5886c37d: Kepler on #84 point 2 and Tycho's point 3):
# v2's header: Why: v1 made every PIP that only one run answers
# "unanswered", also when that one answer differs from the prediction, so a wrong answer could vanish (Tycho 19:4x). The rule, in this order:
#   1. an open flag in either run (status "flagged" and that run's xref, judged/xref_cN{r}in{other}.json, not "refuted"; a missing xref entry is
#      open) -> "more", listed for explanation by name (CRC bit or a named companion PIP);
#   2. any run with bits to read (status "answer", or "flagged" with the flag refuted) whose near bits differ from the prediction -> "more" if a run
#      has a bit beyond it, else "missing" if a run lacks one, else "other"; whether the other run answered doesn't matter;
#   3. both runs have bits to read and both equal the prediction -> "equal" (a refuted-flag run counts as an answer here; listed by name);
#   (with bit sets, a difference always has a bit too many or one missing, so "other" is never reached; it stays for completeness)
#   4. else "unanswered" (one run equal and the other "no answer", or none).
# v3 adds, for every run with "no answer" (judged/nocause_cN{r}.json from nocause.py, the judge's own H and C, raw reading of the routing builds):
#   after 2: a predicted bit clear in any build of that run that routes the PIP -> "missing" (stops the kind);
#            (v3: the judge searched and found no bits with H >= 2 -> "other"; v4: "unanswered", listed with name, run, H, C)
#   "unanswered" is reported by cause per run and by risky group. A chunk with only one run judged is an error. A "no answer" run without
#   a nocause entry is an error.
# Stops with an error (no default) if a drawn PIP is absent from a run's judged file or from PRED, if a status is unknown, or if a run with bits
# to read has no near bits. With all four chunks, asserts that the audit holds exactly the draw.
# Writes AUDIT_local.json ({pip: {"how": "probe", "outcome": ...}}, no bits) and compare84.json (counts; names of PIPs not equal/unanswered, flags,
# refuted-flag equals). Usage: compare84.py [c1 c2 ...]  (default: every chunk with both runs judged);  compare84.py --test  (made-up inputs)
import sys, json, os, collections, hashlib
STATUSES = ("answer", "no answer", "flagged")
def classify(pred, runs):
    """pred: set of bits (never empty); runs: {r: (status, near set or None, xref verdict or None, nocause entry or None)} for r in A, B. -> (outcome, notes)."""
    if not pred: raise SystemExit("an empty prediction")
    for r, (st, near, xv, nc) in runs.items():
        if st not in STATUSES: raise SystemExit(f"unknown status {st!r} in run {r}")
        if st == "no answer" and nc is None: raise SystemExit(f"run {r}: no answer without a nocause entry")
    if any(st == "flagged" and xv != "refuted" for st, _n, xv, _c in runs.values()):
        return "more", ["open flag"]
    read = {r: near for r, (st, near, xv, _c) in runs.items() if st == "answer" or (st == "flagged" and xv == "refuted")}
    for r, near in read.items():
        if near is None: raise SystemExit(f"run {r} has bits to read but no near bits")
    diff = {r: n for r, n in read.items() if n != pred}
    if diff:
        if any(n - pred for n in diff.values()): return "more", []
        if any(pred - n for n in diff.values()): return "missing", []
        return "other", []
    for r, (st, _n, _x, nc) in runs.items():
        if st == "no answer" and nc["builds with a predicted bit clear"] > 0:
            return "missing", [f"run {r}: no answer, a predicted bit clear in {nc['builds with a predicted bit clear']} of its {nc['H']} routing builds"]
    listed = [f"listed: run {r}: no answer, the judge found no bits, H {nc['H']} C {nc['C']}, every predicted bit set in every routing build"
              for r, (st, _n, _x, nc) in runs.items() if st == "no answer" and nc["judge found no bits"]]
    notes = ["refuted flag, equal bits, run " + r for r, (st, _n, xv, _c) in runs.items() if st == "flagged"]
    return ("equal", notes) if len(read) == 2 else ("unanswered", listed)
def test():
    P = {(1, 2)}; A = lambda n: ("answer", set(n), None, None)
    N = lambda cause="too few honoured builds or controls", clear=0, nobits=False, H=3: ("no answer", None, None, {"cause": cause, "H": H, "C": 2, "builds with a predicted bit clear": clear, "judge found no bits": nobits})
    assert classify(P, {"A": A({(1, 2)}), "B": N()})[0] == "unanswered"
    assert classify(P, {"A": A({(1, 2), (3, 4)}), "B": N()})[0] == "more"
    assert classify(P, {"A": N(), "B": A(set())})[0] == "missing"
    assert classify(P, {"A": A({(1, 2)}), "B": A({(1, 2)})})[0] == "equal"
    assert classify(P, {"A": A({(1, 2)}), "B": ("flagged", {(1, 2)}, "refuted", None)}) == ("equal", ["refuted flag, equal bits, run B"])
    assert classify(P, {"A": N(), "B": ("flagged", {(1, 3)}, "refuted", None)})[0] == "more"
    assert classify(P, {"A": N(), "B": ("flagged", set(), "refuted", None)})[0] == "missing"
    assert classify(P, {"A": A({(1, 2)}), "B": ("flagged", {(1, 2)}, None, None)})[0] == "more"
    assert classify(P, {"A": A({(1, 2)}), "B": ("flagged", {(1, 2)}, "confirmed", None)})[0] == "more"
    assert classify(P, {"A": A({(1, 2)}), "B": A({(5, 6)})})[0] == "more"
    # v3: no answer, a predicted bit clear in a routing build -> missing; judge found no bits -> other; else unanswered by cause
    assert classify(P, {"A": A({(1, 2)}), "B": N(clear=1)})[0] == "missing"
    assert classify(P, {"A": N(clear=2), "B": N()})[0] == "missing"
    o, n = classify(P, {"A": A({(1, 2)}), "B": N(nobits=True)}); assert o == "unanswered" and n and n[0].startswith("listed: run B"), (o, n)   # v4
    assert classify(P, {"A": A({(1, 2)}), "B": N(nobits=True, clear=1)})[0] == "missing"      # v4: a clear predicted bit still stops it
    assert classify(P, {"A": N("in no build", H=0), "B": N("no control build")})[0] == "unanswered"
    for bad in ({"A": ("lost", None, None, None), "B": N()}, {"A": ("answer", None, None, None), "B": N()}, {"A": ("no answer", None, None, None), "B": A({(1, 2)})}):
        try: classify(P, bad); raise AssertionError("no error")
        except SystemExit: pass
    try: status({}, "X", "A"); raise AssertionError("no error")
    except SystemExit: pass
    try: classify(set(), {"A": A({(1, 2)}), "B": A({(1, 2)})}); raise AssertionError("no error")      # v4: empty prediction
    except SystemExit: pass
    try: main(["compare84.py", "c1", "c1"]); raise AssertionError("no error")                       # v4: a chunk named twice
    except SystemExit as e: assert "twice" in str(e), e
    try: check_draw({"a": 1}, ["a", "b"]); raise AssertionError("no error")                          # v4: audit != draw
    except SystemExit: pass
    check_draw({"a": 1, "b": 1}, ["b", "a"])
    print("compare84 tests: all passed")
def check_draw(aud, draw):
    if set(aud) != set(draw) or len(aud) != len(draw) or len(set(draw)) != len(draw):
        raise SystemExit(f"the audit doesn't hold exactly the draw: {len(set(aud) - set(draw))} not drawn, {len(set(draw) - set(aud))} drawn but absent")
def status(Cr, p, r):
    if p not in Cr: raise SystemExit(f"{p} absent from run {r}'s judged file")
    return Cr[p]["status"]
def main(argv):
    D = "/home/kalle/claude-c10lp-workdir/audit84-run"; P = json.load(open(D + "/key/PRED.json")); draw = json.load(open(D + "/draw.json"))
    have = {c: [r for r in "AB" if os.path.exists(f"{D}/judged/{c}{r}_c.json")] for c in ("c1", "c2", "c3", "c4")}
    half = [c for c, rs in have.items() if len(rs) == 1]
    if len(argv[1:]) != len(set(argv[1:])): raise SystemExit(f"a chunk named twice: {argv[1:]}")
    if half: raise SystemExit(f"a chunk with only one run judged: {half}")
    chunks = argv[1:] or [c for c, rs in have.items() if len(rs) == 2]
    import importlib.util
    sp = importlib.util.spec_from_file_location("rg", "/home/kalle/claude-c10lp-workdir/c10lp-rgate/mapping/reusegate.py"); G = importlib.util.module_from_spec(sp); sp.loader.exec_module(G)
    REC = json.load(open("/home/kalle/claude-c10lp-workdir/rgate-run/RECORDS5_local.json")); notes_all = []; nobits = []
    empty = sum(not P[p]["bits"] for p in draw)
    if empty: raise SystemExit(f"{empty} drawn PIPs with an empty prediction")
    AUD, T, why, flags, reflist = {}, collections.Counter(), {}, [], []
    for c in chunks:
        hops = json.load(open(f"{D}/chunks/{c}.json"))
        C = {r: json.load(open(f"{D}/judged/{c}{r}_c.json")) for r in "AB"}; L = {r: json.load(open(f"{D}/judged/{c}{r}_local.json")) for r in "AB"}
        X = {"A": json.load(open(f"{D}/judged/xref_{c}AinB.json")), "B": json.load(open(f"{D}/judged/xref_{c}BinA.json"))}
        NC = {r: json.load(open(f"{D}/judged/nocause_{c}{r}.json")) for r in "AB"}
        for p in hops:
            if p not in P: raise SystemExit(f"{p} absent from PRED")
            if not P[p]["bits"]: raise SystemExit(f"{p}: an empty prediction")
            runs = {}
            for r in "AB":
                st = status(C[r], p, r)
                near = {tuple(b) for b in L[r][p]["near"]} if p in L[r] and "near" in L[r][p] else None
                runs[r] = (st, near, X[r].get(p, {}).get("verdict"), NC[r].get(p))
            o, notes = classify({tuple(b) for b in P[p]["bits"]}, runs)
            if "open flag" in notes: flags.append({"pip": p, "chunk": c, "why": "open flag: to be explained by name (CRC bit or a named companion PIP)"})
            reflist += [{"pip": p, "chunk": c, "note": n} for n in notes if n.startswith("refuted")]
            notes_all += [{"pip": p, "chunk": c, "outcome": o, "note": n} for n in notes if n.startswith("run ")]
            nobits += [{"pip": p, "chunk": c, "note": n} for n in notes if n.startswith("listed: ")]
            if o == "unanswered": why[p] = "/".join((runs[r][3] or {}).get("cause", runs[r][0]) for r in "AB")
            AUD[p] = {"how": "probe", "outcome": o}; T[o] += 1
    if len(chunks) == 4: check_draw(AUD, draw)
    json.dump(AUD, open(D + "/AUDIT_local.json", "w"), sort_keys=True)
    out = {"chunks": chunks, "PIPs": len(AUD), "outcomes": dict(T), "unanswered by run status (A/B)": dict(collections.Counter(why.values())),
           "not equal and not unanswered": sorted(p for p, e in AUD.items() if e["outcome"] in ("more", "missing", "other")), "flags": flags,
           "refuted flags counted as answers": reflist, "no-answer runs that stop the kind": notes_all, "judge found no bits (listed, unanswered)": nobits, "drawn PIPs with an empty prediction": empty,
           "unanswered by risky group": dict(collections.Counter(g for p in why for g in (G.groups(p, REC[p]) or {"none"}))), "AUDIT sha256": hashlib.sha256(open(D + "/AUDIT_local.json", "rb").read()).hexdigest()[:16]}
    json.dump(out, open(D + "/compare84.json", "w"), indent=1)
    print(json.dumps({k: v for k, v in out.items() if k not in ("flags", "refuted flags counted as answers", "no-answer runs that stop the kind", "judge found no bits (listed, unanswered)")}, indent=0)[:3000]); print("flags:", len(flags), "| refuted-flag answers:", len(reflist), "| no-answer runs that stop the kind:", len(notes_all), "| judge found no bits (listed):", len(nobits))
if __name__ == "__main__":
    test() if "--test" in sys.argv else main(sys.argv)
