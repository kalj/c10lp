#!/usr/bin/env python3
"""#77 screen judge (local only): the v3 --judge rule (own_design.py judge(): H,h / K,k / S,s per candidate; replicated
when H >= 12, K >= 6, h >= 0.9 H, k = 0), computed straight from the corpus (.route.json + raw .rbf beyond
lo_quartus_0000, as judgebuilds.py) without the per-build loop over every candidate:
  per build only the candidate destinations it drives are visited; K = n - H - S and k = set(bit) - h - s.
   judgefast.py CANDS.json OUT.json [workers] [limit]      CANDS: [[pip, [f,b,p]], ...]"""
import gzip, json, os, sys
from multiprocessing import Pool
import numpy as np
CORPUS = "/home/kalle/claude-c10lp-workdir/c10lp/out/fuzz_corpus"
ZERO = np.frombuffer(open("/home/kalle/claude-c10lp-workdir/c10lp-own77/out/lo_quartus_0000.rbf", "rb").read(), np.uint8)
C = [(p.partition("->")[0].strip() + "->" + p.partition("->")[2].strip(), tuple(b)) for p, b in json.load(open(sys.argv[1]))]
BITS = sorted({b for _, b in C}); BI = {b: i for i, b in enumerate(BITS)}
POS = np.array([32 + f * 255 + y for f, y, _ in BITS]); PLANE = np.array([p for _, _, p in BITS], np.uint8)
CB = np.array([BI[b] for _, b in C])                       # candidate -> bit index
BYDEST = {}
for i, (p, _) in enumerate(C):
    BYDEST.setdefault(p.partition("->")[2], []).append(i)
def work(names):
    H = np.zeros(len(C), np.int32); h = H.copy(); S = H.copy(); s = H.copy(); nset = np.zeros(len(BITS), np.int32); n = 0
    for nm in names:
        try:
            rj = json.load(open(os.path.join(CORPUS, nm + ".route.json")))
            rbf = np.frombuffer(open(os.path.join(CORPUS, nm + ".rbf"), "rb").read(), np.uint8)
        except (OSError, ValueError):
            continue
        n += 1
        on = set()
        for pth in rj.get("paths", {}).values():
            ns = [x[0] for x in pth if isinstance(x, list) and x and isinstance(x[0], str)]
            on |= {f"{a}->{b}" for a, b in zip(ns, ns[1:]) if b in BYDEST}
        sb = ((rbf[POS] & ~ZERO[POS]) >> PLANE) & 1
        nset += sb
        for d in {p.partition("->")[2] for p in on}:
            for i in BYDEST[d]:
                if C[i][0] in on:
                    H[i] += 1; h[i] += sb[CB[i]]
                else:
                    S[i] += 1; s[i] += sb[CB[i]]
    return n, H, h, S, s, nset
if __name__ == "__main__":
    names = sorted(e.name[:-11] for e in os.scandir(CORPUS) if e.name.endswith(".route.json"))
    if len(sys.argv) > 4:
        names = names[:int(sys.argv[4])]
    w = int(sys.argv[3]) if len(sys.argv) > 3 else 8
    chunks = [names[i::w * 8] for i in range(w * 8)]
    tot = None
    with Pool(w) as pool:
        for r in pool.imap_unordered(work, chunks):
            tot = list(r) if tot is None else [a + b for a, b in zip(tot, r)]
    nb, H, h, S, s, nset = tot
    K = nb - H - S; k = nset[CB] - h - s
    out, cnt = [], {}
    for i, (p, b) in enumerate(C):
        v = ("not measured" if H[i] < 12 or K[i] < 6 else "replicated" if h[i] >= 0.9 * H[i] and k[i] == 0 else "not replicated")
        cnt[v] = cnt.get(v, 0) + 1
        out.append({"pip": p, "bit": list(b), "verdict": v, "with the PIP": [int(h[i]), int(H[i])],
                    "destination undriven": [int(k[i]), int(K[i])], "another source into the destination": [int(s[i]), int(S[i])]})
    print(nb, "builds;", cnt)
    json.dump({"builds": int(nb), "counts": cnt, "judged": out}, open(sys.argv[2], "w"))
