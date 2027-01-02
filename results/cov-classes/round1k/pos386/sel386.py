# sel386.py (Tycho 2 Jan ~16:30): one extra measured position for each class the filter (reusegate.py at the head c6b59158) refuses ONLY by
# its rule on measured positions (a measured position at the hole or on a guarded wire). Written before any of these positions is built.
# Records: rgate-run/RECORDS3h_local.json (with the hidden-bit verdicts). rcompare3.py's own code (cf9b5c2e) up to its "build rules" part
# is exec'd unchanged: it gives the classes (cls_only) and, per class, the candidates that pass the filter's place rules (alt: a member of
# the class in the round's pool, not measured before, not misplaced (interior, not at the hole), not held, no guarded wire).
# Per bad measured position of a class, one candidate drawn with seed "CLASS|20270102" (no other preference). Writes hops.json (the PIPs),
# pcodes.json (placeholders [[0, 0, 7]]), key/SEL.json (class -> new position, the bad position it replaces, the two kept ones).
import sys, json, random, hashlib, collections
W = "/home/kalle/claude-c10lp-workdir"; D = W + "/pos386-run"
sys.argv = ["rcompare3.py", W + "/rgate-run/RECORDS3h_local.json", W + "/c10lp-rgate"]
src = open(W + "/rgate-run/rcompare3.py").read().split('print("== build rules')[0]; exec(src)
D = W + "/pos386-run"   # rcompare3's code sets D = round1k-run: reset it (the first run of this script, 16:27:54, wrote into round1k-run; restored)
SELX = {}; T = collections.Counter()
for kk in sorted(cls_only):
    m = next(REC[k]["measured"] for k in REC if REC[k]["class"] == kk); bad = [e["pip"] for e in m if not placed_ok(e["pip"])]
    if not alt[kk]: T["no candidate"] += 1; continue
    r = random.Random("%s|20270102" % kk); cand = sorted(alt[kk]); new = r.sample(cand, min(len(bad), len(cand)))
    SELX[kk] = dict(new=new, replaces=bad, kept=[e["pip"] for e in m if placed_ok(e["pip"])], candidates=len(cand)); T[("positions", len(new))] += 1
hops = sorted({p for e in SELX.values() for p in e["new"]})
json.dump(hops, open(D + "/hops.json", "w")); json.dump({k: [[0, 0, 7]] for k in hops}, open(D + "/pcodes.json", "w")); json.dump(SELX, open(D + "/key/SEL.json", "w"), indent=0)
print("classes", len(SELX), dict(T), "| PIPs", len(hops), "| kinds", dict(collections.Counter(p.split("_")[0] + ">" + p.split("->")[1].split("_")[0] for p in hops)))
for f in ("hops.json", "pcodes.json", "key/SEL.json"): print(f, hashlib.sha256(open(D + "/" + f, "rb").read()).hexdigest()[:16])
