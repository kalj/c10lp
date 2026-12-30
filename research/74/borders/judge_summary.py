import json, collections
R = {r["pip"]: r for r in json.load(open("border_rows.json"))}
J = collections.defaultdict(list)
for e in json.load(open("judged.json"))["judged"]:
    J[e["pip"]].append(e)
by = collections.defaultdict(collections.Counter); fails = collections.defaultdict(list)
for p, es in J.items():
    r = R[p]; c = by[r["rule"]]
    used = [e for e in es if e["with the PIP"][1] > 0]
    if not used: c["predicted, unused in corpus"] += 1; continue
    H = used[0]["with the PIP"][1]
    allset = all(e["with the PIP"][0] == e["with the PIP"][1] for e in es)
    most = all(e["with the PIP"][0] >= 0.9 * e["with the PIP"][1] for e in es)
    k0 = all(e["destination undriven"][0] == 0 for e in es)
    c["used in corpus"] += 1
    c["every predicted bit set in every use"] += allset
    c["... and k = 0 (dual)"] += allset and k0
    c["used >= 3x, all set, k = 0"] += allset and k0 and H >= 3
    c["some predicted bit clear in > 10% of uses"] += not most
    if not most: fails[r["rule"]].append((p, H, [(e["bit"], e["with the PIP"]) for e in es]))
for k, c in sorted(by.items()): print(k, dict(c))
for k, f in fails.items():
    print("fails", k, len(f)); [print("  ", x) for x in sorted(f, key=lambda x: -x[1])[:6]]
