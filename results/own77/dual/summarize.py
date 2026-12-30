import json, collections
W = "/home/kalle/claude-c10lp-workdir"
D = json.load(open("dual_raw.json")); nb = D["builds"]; R = D["res"]
SW = json.load(open(W + "/c10lp-bl2/out/corpus_swept.json"))["swept"]
PROVEN = set(json.load(open(W + "/r3-303-run/proven_before303.json")))
C4 = "C4_X5_Y21_N0_I9->C16_X5_Y23_N0_I0"
def bin_(x):
    if x is None: return "no live bit (all baseline or K=0)"
    return "0" if x == 0 else "(0, 0.1%]" if x <= 0.001 else "(0.1%, 1%]" if x <= 0.01 else "(1%, 10%]" if x <= 0.1 else "(10%, 50%]" if x <= 0.5 else "> 50%"
ORDER = ["0", "(0, 0.1%]", "(0.1%, 1%]", "(1%, 10%]", "(10%, 50%]", "> 50%", "no live bit (all baseline or K=0)"]
def dist(keys):
    c = collections.Counter(bin_(R[p]["max k/K"]) for p in keys); return {b: c.get(b, 0) for b in ORDER}
swept = [p for p in SW if p in R]
used = [p for p in R if "#" not in p and (R[p]["uses"] or 0) > 0]
proven = [p for p in used if p in PROVEN]
def flagged(keys):
    out = []
    for p in sorted(keys, key=lambda p: -(R[p]["max k/K"] or 0)):
        x = R[p]["max k/K"]
        if x is not None and x > 0.01:
            out.append({"pip": p, "swept": p in SW, "proven (identical designs)": p in PROVEN, "uses": R[p]["uses"], "code source": R[p]["src"],
                        "max k/K": round(x, 5), "bits": [{"bit": b["bit"], "baseline": b["baseline"], "k/K": [b["k"], b["K"]]} for b in R[p]["bits"]]})
    return out
fs, fu = flagged(swept), flagged(used)
summ = {"builds": nb, "swept PIPs with a code": len(swept), "swept PIPs without a code (not in master table or sweep tables)": len(SW) - len(swept),
        "swept: max k/K per PIP": dist(swept), "swept: flagged (> 1%)": len(fs),
        "certified PIPs used >= 1 corpus build": len(used), "certified used: max k/K per PIP": dist(used), "certified used: flagged (> 1%)": len(fu),
        "baseline code bits (excepted)": sum(1 for p in used for b in R[p]["bits"] if b["baseline"]),
        "control: proven PIPs used": len(proven), "control: proven max k/K": dist(proven),
        "control: C4_X5_Y21 PIP": {"uses": R[C4]["uses"], "max k/K": R[C4]["max k/K"], "bits": R[C4]["bits"]},
        "control: seeded (code on always-set bits)": {p: R[p]["max k/K"] for p in R if p.endswith("#seeded")}}
json.dump({"summary": summ, "flagged swept": fs, "flagged certified used": fu}, open("dual77.json", "w"), indent=1)
print(json.dumps(summ, indent=1))
print("top flagged used:"); [print(" ", f["pip"], f["max k/K"], f["uses"], f["swept"], f["bits"]) for f in fu[:15]]
