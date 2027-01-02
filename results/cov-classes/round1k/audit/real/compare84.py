# compare84.py (written 2 Jan ~19:35, before any audit answer is read): the audit's outcomes by the README's rules (Tycho 18:48), per judged chunk.
# Per drawn PIP and run: status from judged/cN{A,B}_c.json ("answer", "no answer", "flagged"), near bits from cN{r}_local.json, vs key/PRED.json.
#   a run flagged (a far or extra bit) and its xref (judged/xref_cN{r}in{other}.json) not "refuted"  -> "more", listed for explanation by name
#   both runs answer: a run with a bit beyond the prediction -> "more"; else a run lacking one -> "missing"; else the runs differ or differ from
#   the prediction in another way -> "other"; else "equal"
#   otherwise (one run or none answers) -> "unanswered"
# Writes AUDIT_local.json ({pip: {"how": "probe", "outcome": ...}}, no bits) and compare84.json (counts, the PIPs not equal/unanswered by name).
# Usage: compare84.py [c1 c2 ...]   (default: every chunk with both runs judged)
import sys, json, os, collections, hashlib
D = "/home/kalle/claude-c10lp-workdir/audit84-run"; P = json.load(open(D + "/key/PRED.json"))
chunks = sys.argv[1:] or [c for c in ("c1", "c2", "c3", "c4") if all(os.path.exists(f"{D}/judged/{c}{r}_c.json") for r in "AB")]
AUD, T, why, flags = {}, collections.Counter(), {}, []
for c in chunks:
    hops = json.load(open(f"{D}/chunks/{c}.json"))
    C = {r: json.load(open(f"{D}/judged/{c}{r}_c.json")) for r in "AB"}; L = {r: json.load(open(f"{D}/judged/{c}{r}_local.json")) for r in "AB"}
    X = {"A": json.load(open(f"{D}/judged/xref_{c}AinB.json")), "B": json.load(open(f"{D}/judged/xref_{c}BinA.json"))}
    for p in hops:
        pred = {tuple(b) for b in P[p]["bits"]}; st = {r: C[r].get(p, {}).get("status", "missing") for r in "AB"}
        fl = [r for r in "AB" if st[r] == "flagged" and X[r].get(p, {}).get("verdict") != "refuted"]
        if fl:
            o = "more"; flags.append({"pip": p, "chunk": c, "runs": fl, "why": "open flag: to be explained by name (CRC bit or a named companion PIP)"})
        elif st["A"] == st["B"] == "answer":
            near = {r: {tuple(b) for b in L[r][p]["near"]} for r in "AB"}
            if any(n - pred for n in near.values()): o = "more"
            elif any(pred - n for n in near.values()): o = "missing"
            elif near["A"] != near["B"] or near["A"] != pred: o = "other"
            else: o = "equal"
        else:
            o = "unanswered"; why[p] = "/".join(st[r] for r in "AB")
        AUD[p] = {"how": "probe", "outcome": o}; T[o] += 1
json.dump(AUD, open(D + "/AUDIT_local.json", "w"), sort_keys=True)
out = {"chunks": chunks, "PIPs": len(AUD), "outcomes": dict(T), "unanswered by run status (A/B)": dict(collections.Counter(why.values())),
       "not equal and not unanswered": sorted(p for p, e in AUD.items() if e["outcome"] in ("more", "missing", "other")), "flags": flags,
       "AUDIT sha256": hashlib.sha256(open(D + "/AUDIT_local.json", "rb").read()).hexdigest()[:16]}
json.dump(out, open(D + "/compare84.json", "w"), indent=1)
print(json.dumps({k: v for k, v in out.items() if k != "flags"}, indent=0)[:3000]); print("flags:", len(flags))
