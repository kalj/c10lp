# extra84.py (2 Jan ~19:40, Tycho; a LIST, not counted; compare84 v3 stays as it is): per judged chunk, every no-answer run where the judge still
# saw near bits beyond the prediction (pjB8 searched, H and C > 0: set in all its H builds, clear in all its controls; loc "near" minus PRED).
# Per case: PIP, chunk, run, H, C, how many extra bits (count only), the other run's status and whether its near bits equal the prediction.
# Writes extra84.json (names and counts, no bits). Usage: extra84.py [c1 ...]  (default: chunks with both runs judged)
import sys, os, json
D = "/home/kalle/claude-c10lp-workdir/audit84-run"; P = json.load(open(D + "/key/PRED.json"))
chunks = sys.argv[1:] or [c for c in ("c1", "c2", "c3", "c4") if all(os.path.exists(f"{D}/judged/{c}{r}_c.json") for r in "AB")]
out = []
for c in chunks:
    C = {r: json.load(open(f"{D}/judged/{c}{r}_c.json")) for r in "AB"}; L = {r: json.load(open(f"{D}/judged/{c}{r}_local.json")) for r in "AB"}
    for p in json.load(open(f"{D}/chunks/{c}.json")):
        pred = {tuple(b) for b in P[p]["bits"]}
        for r, o in (("A", "B"), ("B", "A")):
            e = C[r][p]
            if e["status"] != "no answer" or p not in L[r]: continue
            extra = {tuple(b) for b in L[r][p]["near"]} - pred
            if not extra: continue
            oe = C[o][p]; oeq = oe["status"] == "answer" and {tuple(b) for b in L[o][p]["near"]} == pred
            out.append({"pip": p, "chunk": c, "run": r, "H": e["H"], "C": e["C"], "extra bits": len(extra), "other run": oe["status"],
                        "other run equal to the prediction": oeq, "settled": "by the other run (equal)" if oeq else "to explain by name from the corpus"})
json.dump(out, open(D + "/extra84.json", "w"), indent=1)
print(len(out), "cases;", sum(x["settled"].startswith("by") for x in out), "settled by the other run;", sum(not x["settled"].startswith("by") for x in out), "to explain")
for x in out: print(" ", x["chunk"], x["run"], x["pip"], "H", x["H"], "C", x["C"], "extra", x["extra bits"], "| other run:", x["other run"], "equal" if x["other run equal to the prediction"] else "")
