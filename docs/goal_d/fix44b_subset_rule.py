# issue #44, part 2 (subset audit, out/i44_dup_subset.json): in each pair u->v, v->w where one code lies inside the other,
# the uncertified member(s) get code_unknown (one is wrong, from data alone not which unless the other is certified)
import sys, json
sys.path[:0] = ["lib", "flow", "mapping"]
import switchmodel as S, certify
st = certify.Strict(S.Model())
import os; os.environ["C10LP_GOALD"] = "1"; import importlib; gd = importlib.reload(certify).Strict(S.Model())   # (the 2026-12-14 run lacked this: 6 goal-D-certified hops were marked, then unmarked)
d = json.load(open("out/hopfix.json")); sub = json.load(open("out/i44_dup_subset.json")); marked = []
for k, e in sorted(sub.items()):
    u, v = k.split("->"); w, n = sorted(e["next"], key=lambda t: -t[1])[0]
    pair = [(u, v), (v, w)]
    cert = {h: not st.status(*h).startswith("not") or not gd.status(*h).startswith("not") for h in pair}   # goal C or goal D
    for h in pair:
        hk = f"{h[0]}->{h[1]}"
        if cert[h] or hk in d:
            continue
        other = pair[1] if h == pair[0] else pair[0]
        d[hk] = {"code_unknown": True, "evidence": f"issue #44 (2026-12-14): the model's cells of {k} lie inside those of "
                 f"{v} -> {w} (routed together in {n} corpus builds); one of the two codes carries the other's cells"
                 + (f"; the other hop ({other[0]} -> {other[1]}) is certified" if cert[other] else "; neither is certified, both unpriced")}
        marked.append(hk)
json.dump(d, open("out/hopfix.json", "w"), indent=0)
print(len(marked), "hops marked code_unknown:", marked)
