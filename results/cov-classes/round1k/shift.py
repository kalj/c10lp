# shift.py (Tycho 2 Jan ~16:30): a real control for the anchor, no builds. Written before any shifted prediction is computed or checked.
# For group (b) (the 5,282 tile-only PIPs, tile/gapsplit.json "b"), a random 1,000 (seed 20270102: 5,282 would take over an hour of v3 beside
# gapx B), each gets the SHIFTED prediction the frozen rule would have made: its class's answer at ONE learning position whose column distance
# (gapsplit gap) differs from the PIP's (drawn with seed "PIP|20270102"), relative to that position's OLD anchor (analyse.py: v's tile), placed at
# the PIP's OLD anchor. If that equals the tile prediction the PIP is left out ("not shifted", counted).
# Then cconf3.py (01da54bf, unchanged) runs on round1k-run/ctrl/. Pass rule, fixed now: of the sampled PIPs for which tile v3 said "agree" to the
# right prediction, v3 must reject (predicted bit off or unexplained bit) at least 95% of the shifted ones; every accepted one is listed by name.
# Writes ctrl/key/PRED.json (bits, local), ctrl/key/SEL.json, ctrl/compare.json, ctrl/A_local.json, ctrl/B_local.json (empty), ctrl/sample.json.
import sys, json, random, hashlib, collections
D = "/home/kalle/claude-c10lp-workdir/round1k-run"
src = open(D + "/analyse.py").read().split("aud = {}")[0]
src = "\n".join(l for l in src.splitlines() if "json.dump(C[r]" not in l)      # no writes: analyse.py's merged A/B files stay as they are
exec(src)
def gap(k):
    u, v = k.split("->"); pu, pv = CS.parse(u), CS.parse(v); a = CS.vanchor(pu[1], pv[2], anc); b = CS.vanchor(pv[1], pv[2], anc)
    return None if a is None or b is None else a[0] - b[0]
G = json.load(open(D + "/tile/gapsplit.json")); PT = json.load(open(D + "/covt/key/PRED.json")); V3 = json.load(open(D + "/covt/cconf3.json"))["per_pip"]
grpb = sorted(t for t, g in G.items() if g == "b"); print("group (b) PIPs", len(grpb))
sample = sorted(random.Random(20270102).sample(grpb, 1000))
learn = dict(SEL["positions"]); learn.update(SEL["reuse_measured"])
def answer_old(kk, k):
    if kk in SEL["reuse_measured"]: ans, _ = state(k, C4, L4, X4)
    else: ans, _ = state(k)
    vals = set(ans.values()); return next(iter(vals)) if len(vals) == 1 else None
PRED = {}; T = collections.Counter(); info = {}
for t in sample:
    kk = PT[t]["key"]; g = gap(t); cand = [k for k in learn[kk] if gap(k) != g and answer_old(kk, k) is not None]
    if not cand: T["no learning position with another gap and one answer"] += 1; continue
    k = random.Random("%s|20270102" % t).choice(sorted(cand)); rel_old = answer_old(kk, k); a = anchor(*t.split("->"))
    bits = sorted([f + a[0], w + a[1]] for f, w in rel_old)
    if bits == sorted(PT[t]["bits"]): T["not shifted (equals the tile prediction)"] += 1; continue
    PRED[t] = dict(key=kk, group="keys", bits=bits); info[t] = dict(position=k, gap_pip=g, gap_position=gap(k), tile_v3=V3.get(t, {}).get("v2", "not checked"))
    T["shifted"] += 1
json.dump(PRED, open(D + "/ctrl/key/PRED.json", "w")); json.dump({"keys": {}, "block_keys": {}}, open(D + "/ctrl/key/SEL.json", "w"))
json.dump({t: dict(verdict="not probed") for t in PRED}, open(D + "/ctrl/compare.json", "w"))
for r in "AB": json.dump({}, open(D + "/ctrl/%s_local.json" % r, "w"))
json.dump(dict(sample=sample, info=info), open(D + "/ctrl/sample.json", "w"), indent=0)
print(dict(T)); print("tile v3 on the shifted sample:", dict(collections.Counter(e["tile_v3"] for e in info.values())))
for f in ("ctrl/key/PRED.json", "ctrl/sample.json"): print(f, hashlib.sha256(open(D + "/" + f, "rb").read()).hexdigest()[:16])
