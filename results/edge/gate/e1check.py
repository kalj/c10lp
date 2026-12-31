import json, os, collections
from multiprocessing import Pool
C = "/home/kalle/claude-c10lp-workdir/c10lp/out/fuzz_corpus"; V = "C4_X3_Y1_N0_I20"; F, B, Q = 177, 12, 7
def work(names):
    c = collections.Counter(); src = collections.Counter()
    for nm in names:
        try:
            rj = json.load(open(f"{C}/{nm}.route.json")); rbf = open(f"{C}/{nm}.rbf", "rb").read()
        except (OSError, ValueError): continue
        hops = set()
        for pth in rj.get("paths", {}).values():
            ns = [x[0] for x in pth if isinstance(x, list) and x and isinstance(x[0], str)]
            hops |= set(zip(ns, ns[1:]))
        into = [a for a, b in hops if b == V]; out = [b for a, b in hops if a == V]
        bit = rbf[32 + F * 255 + B] >> Q & 1
        st = "hop into it" if into else ("used onward, no hop into it" if out else "not touched")
        c[(st, bit)] += 1
        for a in into: src[(a, bit)] += 1
        if out and not into:
            # the path's first node: what starts the path that goes through V
            for pth in rj.get("paths", {}).values():
                ns = [x[0] for x in pth if isinstance(x, list) and x and isinstance(x[0], str)]
                if V in ns: src[("path starts at " + ns[0].split("_X")[0] + ("_X3_Y0" if "_X3_Y0_" in ns[0] else ""), bit)] += 1; break
    return c, src
names = sorted(e.name[:-11] for e in os.scandir(C) if e.name.endswith(".route.json"))
tc, ts = collections.Counter(), collections.Counter()
with Pool(16) as p:
    for c, s in p.imap_unordered(work, [names[i::128] for i in range(128)]): tc += c; ts += s
for k, v in sorted(tc.items()): print(v, k)
for k, v in ts.most_common(12): print("  ", v, k)
