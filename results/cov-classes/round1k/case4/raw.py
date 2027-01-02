# Tycho 2 Jan ~15:58: is the "off" bit of C4_X3_Y7_N0_I12->R4_X4_Y10_N0_I15 hidden by the index (index cells = build & ~reference)?
# Raw reading of the RBFs, no index. Cell = frame * ROW + i + PLANE_START[p] <-> byte 32 + frame * 255 + i, bit p (classsolve._one).
# Local output (bit values per file, no positions printed).
import sys, os, json, random, collections
sys.path[:0] = ["mapping", "lib", "flow"]; import numpy as np, lutpos
W = "/home/kalle/claude-c10lp-workdir"; ROW = 1 << 16; FZ = W + "/c10lp/out/fuzz_corpus"
REF = np.frombuffer(open(W + "/c10lp/out/lo_quartus_0000.rbf", "rb").read(), dtype=np.uint8)
def places(cell):
    f, r = divmod(cell, ROW)
    return [(32 + f * 255 + (r - s), p) for p, s in lutpos.PLANE_START.items() if 0 <= r - s < 253]
def raw(a, cell): return [bool(a[o] >> p & 1) for o, p in places(cell)]
PR = json.load(open(W + "/round1k-run/covt/key/PRED.json")); V3 = json.load(open(W + "/round1k-run/covt/cconf3.json"))["per_pip"]
REC = json.load(open(W + "/rgate-run/RECORDS3_local.json"))
t = "C4_X3_Y7_N0_I12->R4_X4_Y10_N0_I15"; bits = [f * ROW + r for f, r in PR[t]["bits"]]
print("readings per predicted bit (plane ambiguity):", [len(places(c)) for c in bits])
routing = [x["build"].replace(".route.json", ".rbf") for x in REC[t]["own"]["builds"]]
allr = sorted(f for f in os.listdir(FZ) if f.endswith(".rbf")); rs = set(routing)
other = random.Random(20270102).sample([f for f in allr if f not in rs], 76)
for j, c in enumerate(bits):
    print("\npredicted bit", j + 1, "| in the reference (raw):", raw(REF, c))
    for name, fs in (("routing t", routing), ("not routing t", other)):
        cnt = collections.Counter()
        for f in fs:
            a = np.frombuffer(open(os.path.join(FZ, f), "rb").read(), dtype=np.uint8)
            if len(a) != len(REF): cnt["size differs"] += 1; continue
            v = raw(a, c); idx = [bool(x and not y) for x, y in zip(v, raw(REF, c))]   # what the index sees (build & ~ref)
            cnt[("raw", tuple(v), "index", tuple(idx))] += 1
        print("  %-14s %d builds:" % (name, len(fs)), dict(cnt))
# all PIPs of the check: predicted bits that are set in the reference
hid = collections.Counter(); per = collections.Counter()
for k, p in PR.items():
    cs = [f * ROW + r for f, r in p["bits"]]; nset = sum(any(raw(REF, c)) for c in cs)
    v = V3.get(k, {}).get("v2", "no corpus build (not in per_pip)")
    hid[(nset > 0, v)] += 1; per[("predicted bits set in the reference", nset, "of", len(cs))] += 1
print("\nPIPs in covt/PRED:", len(PR)); [print(" ", k, n) for k, n in sorted(per.items(), key=str)]
print("v3 verdict by 'a predicted bit is set in the reference':"); [print(" ", k, n) for k, n in sorted(hid.items(), key=str)]
