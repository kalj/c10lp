"""#74 gate, the (e) IO_DATAIN_X3_Y0_N1_I0->C4_X3_Y1_N0_I20 (Tycho 31 Dec item 2): over every corpus build, group
G1 = route record has a hop into C4_X3_Y1_N0_I20, G2 = a routed path starts at it (no hop into it), G0 = not touched.
Per group: nets through the wire and their path's first node; per bit of the whole file, how many builds set it.
Output: counts and the bits that are set in every G1 build and in no G0 build (a full code would show them all)."""
import json, os, collections, numpy as np
from multiprocessing import Pool
C = "/home/kalle/claude-c10lp-workdir/c10lp/out/fuzz_corpus"; V = "C4_X3_Y1_N0_I20"; NB = 510856
def work(names):
    cnt = np.zeros((3, NB * 8), np.int32); n = [0, 0, 0]; nets = collections.Counter(); first = collections.Counter()
    for nm in names:
        try:
            rj = json.load(open(f"{C}/{nm}.route.json")); b = np.frombuffer(open(f"{C}/{nm}.rbf", "rb").read(), np.uint8)
        except (OSError, ValueError): continue
        if len(b) != NB: continue
        g = 0
        for net, pth in rj.get("paths", {}).items():
            ns = [x[0] for x in pth if isinstance(x, list) and x and isinstance(x[0], str)]
            if V in ns:
                i = ns.index(V); gg = 1 if i > 0 else 2; g = max(g, gg) if g != 1 else 1
                if i > 0: g = 1
                nets[(gg, net)] += 1; first[(gg, ns[0] if i == 0 else ns[i - 1])] += 1
        n[g] += 1; cnt[g] += np.unpackbits(b, bitorder="little")
    return cnt, n, nets, first
names = sorted(e.name[:-11] for e in os.scandir(C) if e.name.endswith(".route.json"))
cnt = np.zeros((3, NB * 8), np.int64); n = np.zeros(3, np.int64); nets = collections.Counter(); first = collections.Counter()
with Pool(12) as p:
    for c, nn, ne, fi in p.imap_unordered(work, [names[i::96] for i in range(96)]):
        cnt += c; n += nn; nets += ne; first += fi
print("builds: untouched", n[0], "hop into it", n[1], "path starts at it", n[2])
print("nets through the wire (group, net):", nets.most_common(8))
print("node before the wire / path start (group, node):", first.most_common(8))
cell = lambda i: ((i // 8 - 32) // 255, (i // 8 - 32) % 255, i % 8)
both = np.nonzero((cnt[1] == n[1]) & (cnt[0] == 0))[0]
print("bits set in every G1 build and in no G0 build:", [cell(i) for i in both])
for i in both: print("  ", cell(i), "G2 set in", int(cnt[2][i]), "of", int(n[2]))
near = np.nonzero((cnt[1] >= 0.99 * n[1]) & (cnt[0] <= 0.01 * n[0]))[0]
print("relaxed (>= 99% of G1, <= 1% of G0):", [(cell(i), int(cnt[1][i]), int(cnt[0][i]), int(cnt[2][i])) for i in near][:20])
