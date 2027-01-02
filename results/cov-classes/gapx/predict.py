# Column-distance reuse test, step 1 after the answers are hashed (written 2 Jan ~15:45, before any build). Usage: predict.py (cwd c10lp-us978)
# R4->R4 and R4->C4: predictions from the learning positions alone. Each learning answer (each run) is taken relative to the PIP's anchor:
#   R4->C4: tile (C4's X, R4's Y);  R4->R4: tile (r4r4model.drive_lab(u's X, v's X), the row)  (the rule in sel.py, fixed before any build).
#   A class gets a prediction if its learning position at the second distance (learn[2]) and at least one at the first (learn[0:2]) are answered
#   in >= 1 run, and all available learning answers (every run, every position) are equal. Otherwise "no prediction", with the reason counted:
#   "learning positions disagree" (a finding for reuse across distances: listed per class with the distances) or "a learning position unanswered".
#   Prediction for a test PIP = that relative set at the test PIP's anchor.
# C4->R4: the frozen tile prediction (key/PRED_c4r4.json, hashed with the selection), copied unchanged.
# Writes key/PRED.json (local: bit positions) and prints its hash.
import sys, json, collections, hashlib
sys.path[:0] = ["mapping", "lib", "flow"]; import classsolve as CS, basegen as B, r4r4model as RR
D = "/home/kalle/claude-c10lp-workdir/gapx-run"; anc = {(x, y): (f0, l0) for (x, y), f0, l0 in B.labs()}
SEL = json.load(open(D + "/key/SEL.json"))
def anchor(k):
    u, v = k.split("->"); pu, pv = CS.parse(u), CS.parse(v)
    if u.startswith("R4_") and v.startswith("C4_"): return CS.vanchor(pv[1], pu[2], anc)
    if u.startswith("R4_") and v.startswith("R4_"): return CS.vanchor(RR.drive_lab(pu[1], pv[1]), pv[2], anc)
    raise SystemExit("no anchor rule for " + k)
ans = {}
for r in "AB":
    C = json.load(open(f"{D}/{r}_c.json")); L = json.load(open(f"{D}/{r}_local.json"))
    for kd in ("R4>R4", "R4>C4"):
        for e in SEL[kd].values():
            for k in e["learn"]:                              # learning PIPs only: test entries are never touched here
                if C[k]["status"] == "answer":
                    a = anchor(k); ans[(r, k)] = frozenset((f - a[0], w - a[1]) for f, w in L[k]["near"])
PRED = {t: dict(p, kind="C4>R4") for t, p in json.load(open(D + "/key/PRED_c4r4.json")).items()}; why = collections.Counter(); dis = []
for kd in ("R4>R4", "R4>C4"):
    for kk, e in SEL[kd].items():
        got = {(r, k): ans[(r, k)] for r in "AB" for k in e["learn"] if (r, k) in ans}; pos = {k for r, k in got}
        if e["learn"][2] not in pos or not pos & set(e["learn"][:2]): why[(kd, "a learning position unanswered")] += 1; continue
        if len(set(got.values())) != 1:
            why[(kd, "learning positions disagree")] += 1
            dis.append((kd, kk, [(k, e["gaps"][k], sorted(r for r, q in got if q == k)) for k in e["learn"]], len(set(got.values())))); continue
        rel = next(iter(got.values())); why[(kd, "predicted")] += 1
        for t in e["test"]:
            a = anchor(t); PRED[t] = dict(key=kk, kind=kd, bits=sorted([f + a[0], w + a[1]] for f, w in rel))
json.dump(PRED, open(D + "/key/PRED.json", "w"), indent=0)
print(dict(why), "| test PIPs with a prediction", len(PRED), "| sha256", hashlib.sha256(open(D + "/key/PRED.json", "rb").read()).hexdigest()[:16])
for x in dis: print("disagree:", x)
