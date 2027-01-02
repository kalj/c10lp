# hidden.py (Tycho 2 Jan ~16:00): a separate step after v3 (cconf3.py 01da54bf, frozen, unchanged; its head is exec'd as is).
# The index holds build & ~reference (lo_quartus_0000.rbf), so a bit set in the reference never shows in v3's reading: a predicted bit reads
# "off" and an unpredicted box bit never reads "unexplained". For each checked PIP: the reference's set cells inside v3's box (mux box + 1 /
# class box + 1). Each such cell is read raw in the PIP's routing builds (up to 100, fixed draw) and in as many builds not routing it (fixed draw
# from the index, seed 20270102): follows = set in all routing builds and in <= 20% of the others; does not follow = clear in >= 1 routing
# build; cannot tell = set in all routing builds but in > 20% of the others. A cell that follows and isn't predicted = a missing bit.
# Verdict v3h: "hidden bit" for every PIP whose box holds a reference-set cell (either direction), else v3's verdict unchanged.
# Usage (cwd c10lp-us978, master env): hidden.py REUSEDIR  -> REUSEDIR/cconf3h.json (verdicts, counts), REUSEDIR/hidden_local.json (cells; local).
import sys, os
R0 = sys.argv[1]
src = open("/home/kalle/claude-c10lp-workdir/cconf-run/cconf3.py").read().split("T = collections.Counter(); rnd")[0]; exec(src)
import lutpos, hashlib
W = "/home/kalle/claude-c10lp-workdir"; names = ix["names"]
REF = np.frombuffer(open(W + "/c10lp/out/lo_quartus_0000.rbf", "rb").read(), dtype=np.uint8)
refc = set()
for o in np.nonzero(REF)[0]:
    if o < 32: continue
    f, i = divmod(int(o) - 32, 255)
    if i >= 253: continue
    for p in range(8):
        if REF[o] >> p & 1: refc.add(f * ROW + i + lutpos.PLANE_START[p])
refa = np.array(sorted(refc), dtype=np.int64)
def place(cell):
    f, r = divmod(cell, ROW); pl = [(32 + f * 255 + (r - s), p) for p, s in lutpos.PLANE_START.items() if 0 <= r - s < 253]; assert len(pl) == 1; return pl[0]
DIRS = [d for d in (W + "/c10lp/out/fuzz_corpus", W + "/c10lp/out/fuzz_corpus_b_r3092", os.path.expanduser("~/.cache/c10lp-corpus")) if os.path.isdir(d)]
where = {}
for d in DIRS:
    for f in os.listdir(d):
        if f.endswith(".rbf"): where.setdefault(f, d)
def rbf(b):
    n = names[b].replace(".route.json", ".rbf"); d = where.get(n)
    return None if d is None else np.frombuffer(open(os.path.join(d, n), "rb").read(), dtype=np.uint8)
VF = os.environ.get("HID_VERDICTS", "cconf3.json"); V3 = json.load(open(R + "/" + VF))["per_pip"]   # HID_VERDICTS=cconf2.json for the two earlier reuse tests (no v3 run)
T = collections.Counter(); per = {}; loc = {}; NB = len(names)
for t, p in PRED.items():
    if not used.get(t) or t not in V3: continue
    v3 = V3[t]["v2"]; pred = {f * ROW + r for f, r in p["bits"]}; box, kind = box2(t)
    if box is None: per[t] = dict(v3=v3, v3h=v3); T[("no box", v3)] += 1; continue
    inb = [int(c) for c in refa[(refa >= box[0] * ROW) & (refa < (box[1] + 1) * ROW)] if box[2] <= c % ROW <= box[3]]
    if not inb: per[t] = dict(v3=v3, v3h=v3); T[("box without a reference-set cell", v3)] += 1; continue
    rnd = random.Random("%s|20270102" % t)
    H = list(used[t]); H = rnd.sample(H, 100) if len(H) > 100 else H; us = set(used[t])
    C = []
    while len(C) < len(H):
        b = rnd.randrange(NB)
        if b not in us and b not in C: C.append(b)
    T[("routing builds without an rbf on benny",)] += sum(1 for b in H if names[b].replace(".route.json", ".rbf") not in where)
    ah = [a for a in (rbf(b) for b in H) if a is not None and len(a) == len(REF)]; ac = [a for a in (rbf(b) for b in C) if a is not None and len(a) == len(REF)]
    res = []
    for c in inb:
        o, bt = place(c); sh = sum(int(a[o] >> bt & 1) for a in ah); sc = sum(int(a[o] >> bt & 1) for a in ac)
        cls = "does not follow" if sh < len(ah) else ("follows" if sc <= 0.2 * len(ac) else "cannot tell")
        role = "predicted" if c in pred else "not predicted"
        res.append(dict(cell=[c // ROW, c % ROW], role=role, H=len(ah), H_set=sh, C=len(ac), C_set=sc, reading=cls))
        T[("cell", role, cls)] += 1
    missing = [r for r in res if r["role"] == "not predicted" and r["reading"] == "follows"]
    T[("box with a reference-set cell", v3)] += 1
    if missing: T[("MISSING BIT (a reference-set cell follows the PIP, not predicted)", v3)] += 1
    per[t] = dict(v3=v3, v3h="hidden bit", missing_bits=len(missing), H=len(ah), cells=[(r["role"], r["reading"]) for r in res]); loc[t] = res
out = dict(v3="cconf3.py 01da54bf" if VF == "cconf3.json" else VF, per_pip=per, counts={" | ".join(map(str, k)): n for k, n in T.items()},
           v3h_counts=dict(collections.Counter(e["v3h"] for e in per.values())))
OUTF = R + "/" + VF.replace(".json", "h.json"); json.dump(out, open(OUTF, "w"), indent=0); json.dump(loc, open(R + "/hidden_local.json", "w"))
for k, n in sorted(T.items(), key=str): print(k, n)
print("v3h", out["v3h_counts"])
for t, e in sorted(per.items()):
    if e.get("missing_bits"): print("MISSING BIT:", t, "| v3", e["v3"], "| routing builds read", e["H"])
print(OUTF, "sha256", hashlib.sha256(open(OUTF, "rb").read()).hexdigest()[:16])
