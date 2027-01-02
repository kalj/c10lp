# spell3.py: the 3 trial PIPs whose table bit is spelled (byte 0, plane p): read raw, in the corpus builds routing each PIP, the two
# physical bits with that row index: byte 0 bit p (the table's spelling) and byte 252 bit p+1 (the model's, routegraph.cell_of).
import sys, os, json, collections
sys.path[:0] = ["mapping", "lib", "flow"]; import numpy as np, classsolve as CS
W = "/home/kalle/claude-c10lp-workdir"; FZ = [W + "/c10lp/out/fuzz_corpus", W + "/c10lp/out/fuzz_corpus_b_r3092"]
T = json.load(open(W + "/c10lp-t293/out/entry84t_codes.json"))
P = ["C4_X25_Y11_N0_I18->R4_X26_Y14_N0_I2", "R4_X31_Y22_N0_I29->C4_X32_Y18_N0_I21", "R4_X35_Y14_N0_I17->C4_X35_Y10_N0_I12"]
ix = CS.load_raw(CS.INDEX); nodes = ix["nodes"]; nid = {n: i for i, n in enumerate(nodes)}; names = ix["names"]
want = {(nid[p.split("->")[0]], nid[p.split("->")[1]]): p for p in P if all(w in nid for w in p.split("->"))}
used = collections.defaultdict(list)
for b, h in enumerate(ix["hops"]):
    for row in h.tolist():
        t = want.get(tuple(row))
        if t: used[t].append(b)
where = {}
for d in FZ:
    if os.path.isdir(d):
        for f in os.listdir(d):
            if f.endswith(".rbf"): where.setdefault(f, d)
REF = np.frombuffer(open(W + "/c10lp/out/lo_quartus_0000.rbf", "rb").read(), dtype=np.uint8)
for p in P:
    f0, i0, p0 = next((f, i, pl) for f, i, pl in T[p] if i == 0)
    o_tab, o_mod = 32 + f0 * 255 + 0, 32 + f0 * 255 + 252
    c = collections.Counter(); bs = used.get(p, [])[:200]
    for b in bs:
        n = names[b].replace(".route.json", ".rbf")
        if n not in where: c["no rbf"] += 1; continue
        a = np.frombuffer(open(os.path.join(where[n], n), "rb").read(), dtype=np.uint8)
        c[("byte0 bit%d" % p0, bool(a[o_tab] >> p0 & 1), "byte252 bit%d" % (p0 + 1), bool(a[o_mod] >> (p0 + 1) & 1))] += 1
    print(p, "| routing builds", len(used.get(p, [])), "read", len(bs), "|", dict(c), "| reference: byte0", bool(REF[o_tab] >> p0 & 1), "byte252", bool(REF[o_mod] >> (p0 + 1) & 1))
