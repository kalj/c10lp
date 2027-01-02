# hiddenrec.py (Tycho 2 Jan ~16:00): RECORDS3 with own.verdict = "hidden bit" for the PIPs whose v3 box holds a reference-set cell
# (round1k-run/covt/cconf3h.json, from hidden-run/hidden.py); everything else unchanged. v3 itself stays frozen.
import json, sys, hashlib, collections
R = json.load(open("RECORDS3_local.json")); H = json.load(open("/home/kalle/claude-c10lp-workdir/round1k-run/covt/cconf3h.json"))["per_pip"]
c = collections.Counter()
for t, r in R.items():
    e = H.get(t)
    if e and e["v3h"] == "hidden bit": c[(r["own"]["verdict"], "-> hidden bit")] += 1; r["own"]["verdict"] = "hidden bit"
json.dump(R, open("RECORDS3h_local.json", "w"), indent=0); print(dict(c)); print("sha256", hashlib.sha256(open("RECORDS3h_local.json", "rb").read()).hexdigest()[:16])
