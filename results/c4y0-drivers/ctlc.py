#!/usr/bin/env python3
"""c4y0-drivers control C (31 Dec): 20 codes (>= 2 cells, >= 10 half-B uses) with one real cell removed.  The full-range
check on half B - cells set in every use (up to 60), in none of 300 half-B builds where the destination is undriven, beyond
the baseline, not owned by a certified PIP into another destination, and not in the (reduced) code - must report the
removed cell.  Also reports what else that check finds for the 20 (their far cells on half B).   ctlc.py OUT.json"""
import json, glob, pickle, random, collections, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import c4drv as M
import numpy as np
B = pickle.load(open(M.D + "/index.pkl", "rb"))
codes = {}
for f in glob.glob(M.D + "/codes/codes_X*.json"): codes.update(json.load(open(f)))
Bh = [i for i, b in enumerate(B) if b[1] == "B"]
users = collections.defaultdict(list)
for i in Bh:
    for h in B[i][2]:
        if h in codes: users[h].append(i)
rnd = random.Random(2020)
cand = sorted(h for h, v in codes.items() if v["uses"] >= 10 and len(v["cells"]) >= 2 and len(users[h]) >= 10 and not v["far cells"])
pick = rnd.sample(cand, 20); pool = rnd.sample(Bh, 1500); OW = M.owned(); out = {}
for h in pick:
    d = h.split("->")[1]; c = [tuple(x) for x in codes[h]["cells"]]; rm = c[rnd.randrange(len(c))]; red = [x for x in c if x != rm]
    use = rnd.sample(users[h], min(60, len(users[h]))); und = [i for i in pool if d not in B[i][3]][:300]
    A = None; O = None
    for i in use:
        a = np.frombuffer(open(os.path.join(M.CORPUS, B[i][0] + ".rbf"), "rb").read(), np.uint8) & ~M.base; A = a.copy() if A is None else A & a
    for i in und:
        a = np.frombuffer(open(os.path.join(M.CORPUS, B[i][0] + ".rbf"), "rb").read(), np.uint8); O = a.copy() if O is None else O | a
    full = A & ~O; nf = (len(full) - M.HDR) // M.FB
    fb = np.unpackbits(full[M.HDR:M.HDR + nf * M.FB].reshape(nf, M.FB, 1), axis=2, bitorder="little").astype(bool)
    allset = [(int(f), int(b), int(p)) for f, b, p in zip(*np.nonzero(fb)) if b < 253]
    found = [x for x in allset if x not in red and not any(o != d for o in OW.get(x, ()))]
    out[h] = {"removed": rm, "found": found, "caught": rm in found, "other cells found": [x for x in found if x != rm], "uses": len(use), "undriven": len(und)}
    print(h, "caught" if rm in found else "MISSED", len(found) - (rm in found), "other", flush=True)
json.dump(out, open(sys.argv[1], "w"), indent=0)
print("control C:", sum(v["caught"] for v in out.values()), "/ 20 caught; other cells on half B:", sum(1 for v in out.values() if v["other cells found"]))
