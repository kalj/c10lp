# Column-distance reuse test, step 2 after key/PRED.json is hashed (written 2 Jan ~15:32, before any build). Usage: compare.py (any cwd)
# Per test PIP: verdict = "equal" if every run's answer equals the prediction; else per differing run "missing a bit" (answer < prediction) /
# "has more" (answer > prediction) / "other"; "unanswered" if no run answered it ("flagged, unanswered" apart); "no prediction" if its class
# had none. Counts per kind and per sort of distance (C4->R4: learnt by 2 / by 1 of the class's learning positions; R4->R4 / R4->C4: learnt by
# one / by none / by one (second)), with "in both runs" beside. Writes compare.json (names and verdicts only) and records.json for the results
# branch (pip, kind, class, role, sort, gap, runs, flagged_in, outcome; no bits).
import json, collections
D = "/home/kalle/claude-c10lp-workdir/gapx-run"; SEL = json.load(open(D + "/key/SEL.json")); PRED = json.load(open(D + "/key/PRED.json"))
CA, CB = json.load(open(D + "/A_c.json")), json.load(open(D + "/B_c.json")); LA, LB = json.load(open(D + "/A_local.json")), json.load(open(D + "/B_local.json"))
res, rec, T = {}, [], collections.Counter()
for kd in SEL:
    for kk, e in SEL[kd].items():
        for role in ("learn", "test"):
            for t in e.get(role, []):
                st = {r: C[t]["status"] for r, C in (("A", CA), ("B", CB))}
                runs = {r: {tuple(x) for x in L[t]["near"]} for r, C, L in (("A", CA, LA), ("B", CB, LB)) if st[r] == "answer"}
                flag = [r for r in "AB" if st[r] == "flagged"]; sort = e["sort"].get(t, "learning").split(" of ")[0]
                if role == "test":
                    if t not in PRED: v = "no prediction"
                    elif not runs: v = "flagged, unanswered" if flag else "unanswered"
                    else:
                        p = {tuple(x) for x in PRED[t]["bits"]}
                        vs = ["equal" if a == p else "missing a bit" if a < p else "has more" if a > p else "other" for a in runs.values()]
                        v = "equal" if all(x == "equal" for x in vs) else next(x for x in vs if x != "equal")
                    both = len(runs) == 2
                    res[t] = dict(kind=kd, key=kk, sort=sort, verdict=v, answered_in_both=both, runs_agree=(runs.get("A") == runs.get("B")) if both else None, flagged_in=flag)
                    T[(kd, sort, v)] += 1
                    if both: T[(kd, sort, v, "in both runs")] += 1
                else: v = "answered in both runs" if len(runs) == 2 else "answered in one run" if runs else "flagged" if flag else "not answered"
                rec.append(dict(pip=t, kind=kd, key=kk, role="learning" if role == "learn" else "test", sort=sort, gap=e["gaps"][t],
                                runs="+".join(sorted(runs)) or "none", flagged_in=flag, outcome=v))
json.dump(res, open(D + "/compare.json", "w"), indent=0); json.dump(rec, open(D + "/records.json", "w"), indent=0)
for x, n in sorted(T.items(), key=str): print(x, n)
ab = [r for r in res.values() if r["answered_in_both"]]; print("test PIPs answered in both runs:", len(ab), "runs agree:", sum(r["runs_agree"] for r in ab))
for t, r in sorted(res.items()):
    if r["verdict"] not in ("equal", "no prediction", "unanswered", "flagged, unanswered"): print("DIFFERENT:", t, r)
