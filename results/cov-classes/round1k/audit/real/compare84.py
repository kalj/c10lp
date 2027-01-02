# compare84.py v2 (2 Jan ~19:45, before any audit answer is read; replaces v1 3b89c3b0). Why: v1 made every PIP that only one run answers
# "unanswered", also when that one answer differs from the prediction, so a wrong answer could vanish (Tycho 19:4x). The rule, in this order:
#   1. an open flag in either run (status "flagged" and that run's xref, judged/xref_cN{r}in{other}.json, not "refuted"; a missing xref entry is
#      open) -> "more", listed for explanation by name (CRC bit or a named companion PIP);
#   2. any run with bits to read (status "answer", or "flagged" with the flag refuted) whose near bits differ from the prediction -> "more" if a run
#      has a bit beyond it, else "missing" if a run lacks one, else "other"; whether the other run answered doesn't matter;
#   3. both runs have bits to read and both equal the prediction -> "equal" (a refuted-flag run counts as an answer here; listed by name);
#   (with bit sets, a difference always has a bit too many or one missing, so "other" is never reached; it stays for completeness)
#   4. else "unanswered" (one run equal and the other "no answer", or none).
# Stops with an error (no default) if a drawn PIP is absent from a run's judged file or from PRED, if a status is unknown, or if a run with bits
# to read has no near bits. With all four chunks, asserts that the audit holds exactly the draw.
# Writes AUDIT_local.json ({pip: {"how": "probe", "outcome": ...}}, no bits) and compare84.json (counts; names of PIPs not equal/unanswered, flags,
# refuted-flag equals). Usage: compare84.py [c1 c2 ...]  (default: every chunk with both runs judged);  compare84.py --test  (made-up inputs)
import sys, json, os, collections, hashlib
STATUSES = ("answer", "no answer", "flagged")
def classify(pred, runs):
    """pred: set of bits; runs: {r: (status, near set or None, xref verdict or None)} for r in A, B. -> (outcome, notes)."""
    for r, (st, near, xv) in runs.items():
        if st not in STATUSES: raise SystemExit(f"unknown status {st!r} in run {r}")
    if any(st == "flagged" and xv != "refuted" for st, _n, xv in runs.values()):
        return "more", ["open flag"]
    read = {r: near for r, (st, near, xv) in runs.items() if st == "answer" or (st == "flagged" and xv == "refuted")}
    for r, near in read.items():
        if near is None: raise SystemExit(f"run {r} has bits to read but no near bits")
    diff = {r: n for r, n in read.items() if n != pred}
    if diff:
        if any(n - pred for n in diff.values()): return "more", []
        if any(pred - n for n in diff.values()): return "missing", []
        return "other", []
    notes = ["refuted flag, equal bits, run " + r for r, (st, _n, xv) in runs.items() if st == "flagged"]
    return ("equal", notes) if len(read) == 2 else ("unanswered", [])
def test():
    P = {(1, 2)}; A = lambda n: ("answer", set(n), None); N = ("no answer", None, None)
    assert classify(P, {"A": A({(1, 2)}), "B": N})[0] == "unanswered"
    assert classify(P, {"A": A({(1, 2), (3, 4)}), "B": N})[0] == "more"
    assert classify(P, {"A": N, "B": A(set())})[0] == "missing"
    assert classify(P, {"A": A({(1, 2)}), "B": A({(1, 2)})})[0] == "equal"
    assert classify(P, {"A": A({(1, 2)}), "B": ("flagged", {(1, 2)}, "refuted")}) == ("equal", ["refuted flag, equal bits, run B"])
    assert classify(P, {"A": N, "B": ("flagged", {(1, 3)}, "refuted")})[0] == "more"      # refuted flag, other bits (one extra, one lacking): stops
    assert classify(P, {"A": N, "B": ("flagged", set(), "refuted")})[0] == "missing"
    assert classify(P, {"A": A({(1, 2)}), "B": ("flagged", {(1, 2)}, None)})[0] == "more"
    assert classify(P, {"A": A({(1, 2)}), "B": ("flagged", {(1, 2)}, "confirmed")})[0] == "more"
    assert classify(P, {"A": A({(1, 2)}), "B": A({(5, 6)})})[0] == "more"       # a bit too many counts first ("other" is then unreachable for bit sets)
    for bad in ({"A": ("lost", None, None), "B": N}, {"A": ("answer", None, None), "B": N}):
        try: classify(P, bad); raise AssertionError("no error")
        except SystemExit: pass
    # a PIP absent from a run's judged file -> error (main's lookup)
    try: status({}, "X", "A"); raise AssertionError("no error")
    except SystemExit: pass
    print("compare84 tests: all passed")
def status(Cr, p, r):
    if p not in Cr: raise SystemExit(f"{p} absent from run {r}'s judged file")
    return Cr[p]["status"]
def main(argv):
    D = "/home/kalle/claude-c10lp-workdir/audit84-run"; P = json.load(open(D + "/key/PRED.json")); draw = json.load(open(D + "/draw.json"))
    chunks = argv[1:] or [c for c in ("c1", "c2", "c3", "c4") if all(os.path.exists(f"{D}/judged/{c}{r}_c.json") for r in "AB")]
    AUD, T, why, flags, reflist = {}, collections.Counter(), {}, [], []
    for c in chunks:
        hops = json.load(open(f"{D}/chunks/{c}.json"))
        C = {r: json.load(open(f"{D}/judged/{c}{r}_c.json")) for r in "AB"}; L = {r: json.load(open(f"{D}/judged/{c}{r}_local.json")) for r in "AB"}
        X = {"A": json.load(open(f"{D}/judged/xref_{c}AinB.json")), "B": json.load(open(f"{D}/judged/xref_{c}BinA.json"))}
        for p in hops:
            if p not in P: raise SystemExit(f"{p} absent from PRED")
            runs = {}
            for r in "AB":
                st = status(C[r], p, r)
                near = {tuple(b) for b in L[r][p]["near"]} if p in L[r] and "near" in L[r][p] else None
                runs[r] = (st, near, X[r].get(p, {}).get("verdict"))
            o, notes = classify({tuple(b) for b in P[p]["bits"]}, runs)
            if "open flag" in notes: flags.append({"pip": p, "chunk": c, "why": "open flag: to be explained by name (CRC bit or a named companion PIP)"})
            reflist += [{"pip": p, "chunk": c, "note": n} for n in notes if n.startswith("refuted")]
            if o == "unanswered": why[p] = "/".join(runs[r][0] for r in "AB")
            AUD[p] = {"how": "probe", "outcome": o}; T[o] += 1
    if len(chunks) == 4: assert set(AUD) == set(draw) and len(AUD) == len(draw), "the audit doesn't hold exactly the draw"
    json.dump(AUD, open(D + "/AUDIT_local.json", "w"), sort_keys=True)
    out = {"chunks": chunks, "PIPs": len(AUD), "outcomes": dict(T), "unanswered by run status (A/B)": dict(collections.Counter(why.values())),
           "not equal and not unanswered": sorted(p for p, e in AUD.items() if e["outcome"] in ("more", "missing", "other")), "flags": flags,
           "refuted flags counted as answers": reflist, "AUDIT sha256": hashlib.sha256(open(D + "/AUDIT_local.json", "rb").read()).hexdigest()[:16]}
    json.dump(out, open(D + "/compare84.json", "w"), indent=1)
    print(json.dumps({k: v for k, v in out.items() if k not in ("flags", "refuted flags counted as answers")}, indent=0)[:3000]); print("flags:", len(flags), "| refuted-flag answers:", len(reflist))
if __name__ == "__main__":
    test() if "--test" in sys.argv else main(sys.argv)
