"""frc-run/yield2.py LIST.json NEXT.json RES.json ...: of LIST's switches, those the certified identical designs used (their decoded switches,
only designs whose two files compare identical again here) -> NEXT.json = LIST minus those; prints per-design counts and totals
(also against the 324 "alone" of force_unused.json)."""
import json, sys, pickle, hashlib, collections
sys.path[:0] = ["lib", "flow", "mapping"]
import ycheck
L = set(json.load(open(sys.argv[1]))); alone = set(json.load(open("/home/kalle/claude-c10lp-workdir/frc-run/force_unused.json"))["alone"])
got, n, per = set(), 0, []
for f in sys.argv[3:]:
    for k, r in json.load(open(f)).items():
        if not (r.get("certified") and r.get("identical")): continue
        mine, q = open(f"out/ypnr_{k}.rbf", "rb").read(), open(f"out/quartus_{k}_forced.rbf", "rb").read()
        d = pickle.load(open(f"out/decoded_{k}.pkl", "rb"))
        if ycheck.whole_file(mine, q) or d["sha256"] != hashlib.sha256(mine).hexdigest(): continue
        n += 1; s = {"->".join(h) for h in d["result"]["switches"] if all(isinstance(x, str) for x in h)} & L
        got |= s; per.append(len(s))
json.dump(sorted(L - got), open(sys.argv[2], "w"), indent=0)
print("per design (listed switches used):", per)
print(f"NEW {len(got)} | {n} identical designs; listed {len(L)} -> left {len(L - got)}; of the 324 alone left {len(alone & (L - got))}")
