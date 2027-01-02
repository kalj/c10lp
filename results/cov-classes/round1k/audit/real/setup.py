# setup.py (2 Jan ~18:55, before any build): the audit's probe files from the draw (draw.json bc2e99bb, seed 8312765237, drawn once 18:49:41).
# hops.json = the draw in shuffled order (random.Random("8312765237|hops")); chunks c1..c4 of about 693; pcodes placeholders [[0, 0, 7]]
# as in the round. key/PRED.json (LOCAL, bits) = the class prediction per drawn PIP: the round's tile prediction (round1k-run/covt/key/PRED.json,
# 15,768 PIPs, the class's answers at the PIP's own tile anchor), copied unchanged; its hash is pushed, the bits are not.
import json, random, hashlib
D = "/home/kalle/claude-c10lp-workdir/audit84-run"; W = "/home/kalle/claude-c10lp-workdir"
draw = json.load(open(D + "/draw.json")); PT = json.load(open(W + "/round1k-run/covt/key/PRED.json"))
assert len(draw) == 2772 and all(p in PT for p in draw)
hops = sorted(draw); random.Random("8312765237|hops").shuffle(hops); json.dump(hops, open(D + "/hops.json", "w"))
n = 4; size = -(-len(hops) // n)
for i in range(n):
    c = hops[i * size:(i + 1) * size]; json.dump(c, open(f"{D}/chunks/c{i + 1}.json", "w")); json.dump({h: [[0, 0, 7]] for h in c}, open(f"{D}/chunks/c{i + 1}_pcodes.json", "w"))
json.dump({p: PT[p] for p in draw}, open(D + "/key/PRED.json", "w"))
for f in ["hops.json"] + [f"chunks/c{i + 1}.json" for i in range(n)] + ["key/PRED.json"]:
    print(f, hashlib.sha256(open(f"{D}/{f}", "rb").read()).hexdigest()[:16])
