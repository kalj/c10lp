# Blind test of reuse across column distances, all three kinds (Tycho 2 Jan ~15:35; Kepler #84 comment 8308919163, question 3). Written 2 Jan
# ~15:40, before any build. Replaces the "blind draw of 100 from group (b)". A test of the method: no table entry, no certificate.
# Usage (cwd c10lp-us978, master 1895d23, C10LP_GOALD=1): sel.py  -> key/SEL.json (never read by the runs), hops.json, pcodes.json, key/PRED_c4r4.json
#
# Distance ("gap", whole frames) of a PIP u->v: frame of vanchor(u's X, R) minus frame of vanchor(v's X, R), R = the R4 wire's row (R4->R4: the
#   row). For C4->R4 this is gapsplit.py's gap. None if either column has no anchor (the PIP is then left out).
# Anchor = the tile the PIP lives in, from nextpnr/c10lp_arch_gen.py tile_pips, fixed here before any build:
#   C4->R4: tile (C4's X, R4's Y)  (as analyse_tile.py 080f7355);   R4->C4: tile (C4's X, R4's Y)  (as reuse-r4c4-run/predict.py);
#   R4->R4: tile (r4r4model.drive_lab(u's X, v's X), the row): v's start column for right-going wires, 3 columns back for left-going ones.
# Common rules (all kinds): both ends in the interior and not at the hole, and not held, cut, refused or on a guarded wire, all as
#   mapping/reusegate.py at 57c227d (c10lp-rgate) decides them; never probed before (pilot, hidden2, speed batches, #56's entry, the three
#   reuse tests, the round of 1,000); in #56's routed file; one class counted once per kind.
# C4->R4 (100): PIPs of the round's measured classes (tile version: round1k-run/covt/key/PRED.json) whose gap isn't the gap of all of their
#   class's learning positions (gapsplit group (b)), one per class, 100 classes drawn (seed). The prediction is the frozen tile version's
#   (copied to key/PRED_c4r4.json now and hashed with the selection). Sort = how many of the class's learning positions have the PIP's gap.
# R4->R4 and R4->C4 (40 classes each): class keys (CS.key_of) of missing PIPs (not certified on 1895d23, no model bits). Eligible: a gap d1 with
#   >= 2 members and another gap d2 with >= 2 members. Per class 3 learning positions (2 at d1, 1 at d2) and 2 test positions: one at d2
#   ("learnt by one"), one at a gap no learning position has ("learnt by none") where the class has one; otherwise another at d2 (d2 then needs
#   >= 3 members), counted apart as "learnt by one (second)". Classes with a third gap are drawn first; d1 = the class's most common gap,
#   d2 = the next one with enough members. Members within a gap are drawn at random (seed).
import sys, json, random, re, collections, hashlib, importlib.util
sys.path[:0] = ["mapping", "lib", "flow"]; import switchmodel as S, basegen as B, classsolve as CS, muxanalyse as MA, r4r4model as RR
W = "/home/kalle/claude-c10lp-workdir"; D = W + "/gapx-run"; RN = random.Random(20270112); M = S.Model()
spec = importlib.util.spec_from_file_location("reusegate", W + "/c10lp-rgate/mapping/reusegate.py"); G = importlib.util.module_from_spec(spec); spec.loader.exec_module(G)
HELD = G.held_lists(); anc = {(x, y): (f0, l0) for (x, y), f0, l0 in B.labs()}
cert = set(json.load(open("out/strict_switches_goald.json"))); routed = set(json.load(open(W + "/bprobe-run/routed_hops.json"))); P2 = W + "/pbh2-run"
used = set()
for f in (W + "/pbpilot-run/hops.json", P2 + "/hops.json", P2 + "/t100/hops.json", P2 + "/t50r/hops.json", W + "/reuse-r4c4-run/e56.json", W + "/reuse-run/hops.json",
          W + "/reuse4-run/hops.json", W + "/reuse-r4c4-run/hops.json", W + "/round1k-run/hops.json"):
    used |= set(json.load(open(f)))
R1 = W + "/round1k-run"; SEL1 = json.load(open(R1 + "/key/SEL.json"))
used |= {k for v in SEL1["positions"].values() for k in v} | {k for v in SEL1["reuse_measured"].values() for k in v} | set(SEL1["audit"].values())
def ok(k):   # reusegate's place and held rules, and never probed
    e = G.ends(k)
    if not e or k in used or k not in routed: return False
    if any(not (G.X[0] <= w[1] <= G.X[1] and G.Y[0] <= w[2] <= G.Y[1]) for w in e) or any(G.at_hole(w) for w in e): return False
    return k not in HELD[0] and not (set(k.split("->")) & HELD[1])
def gap(k):
    e = G.ends(k); row = e[1][2] if e[1][0] == "R4" else e[0][2]
    a, b = CS.vanchor(e[0][1], row, anc), CS.vanchor(e[1][1], row, anc)
    return None if a is None or b is None else int(a[0] - b[0])
def kkey(k): u, v = k.split("->"); t = CS.key_of(u, v, anc, MA); return "|".join(map(str, t)) if t else None
SEL = {"C4>R4": {}, "R4>R4": {}, "R4>C4": {}}
# --- C4->R4 from the round (frozen tile prediction) ---
PR1 = json.load(open(R1 + "/covt/key/PRED.json")); P1 = json.load(open(R1 + "/key/POOL_local.json"))
learn1 = dict(SEL1["positions"]); learn1.update(SEL1["reuse_measured"])
byc = collections.defaultdict(list)
for t, p in PR1.items():
    if G.kind(t) != "C4>R4" or not ok(t): continue
    g = gap(t); lg = [gap(q) for q in learn1[p["key"]]]
    if g is None or None in lg or all(x == g for x in lg): continue
    byc[p["key"]].append((t, sum(x == g for x in lg)))
cl = sorted(byc); RN.shuffle(cl); PRED4 = {}
for kk in cl[:100]:
    t, n = RN.choice(sorted(byc[kk])); SEL["C4>R4"][kk] = dict(test=[t], sort={t: "learnt by %d of %d" % (n, len(learn1[kk]))}, gaps={t: gap(t)}, learn_gaps=[gap(q) for q in learn1[kk]])
    PRED4[t] = PR1[t]
print("C4>R4: classes with a group (b) PIP left after the rules", len(byc), "| drawn", len(SEL["C4>R4"]))
# --- R4->R4 and R4->C4 from the missing PIPs ---
groups = {"R4>R4": collections.defaultdict(list), "R4>C4": collections.defaultdict(list)}
for k in routed:
    kd = G.kind(k) if "->" in k else None
    if kd not in groups or k in cert or not ok(k) or M.bits(*k.split("->")): continue
    g = gap(k); kk = kkey(k)
    if g is not None and kk: groups[kd][kk].append((k, g))
for kd, gr in groups.items():
    first, second = [], []
    for kk, m in gr.items():
        bg = collections.defaultdict(list)
        for k, g in m: bg[g].append(k)
        order = sorted(bg, key=lambda g: (-len(bg[g]), g)); big = [g for g in order if len(bg[g]) >= 2]
        if len(big) < 2: continue
        d1 = big[0]; rest = [g for g in order if g != d1]
        d2s = [g for g in rest if len(bg[g]) >= 2]
        with3 = [(d2, d3) for d2 in d2s for d3 in rest if d3 != d2]
        if with3: first.append((kk, d1, with3[0][0], with3[0][1]))
        else:
            d2 = next((g for g in d2s if len(bg[g]) >= 3), None)
            if d2 is not None: second.append((kk, d1, d2, None))
    first.sort(); second.sort(); RN.shuffle(first); RN.shuffle(second); pick = (first + second)[:40]
    for kk, d1, d2, d3 in pick:
        bg = collections.defaultdict(list)
        for k, g in gr[kk]: bg[g].append(k)
        a1 = RN.sample(sorted(bg[d1]), 2); a2 = RN.sample(sorted(bg[d2]), 3 if d3 is None else 2)
        learn = a1 + [a2[0]]; t1 = a2[1]
        if d3 is not None: t2 = RN.choice(sorted(bg[d3])); sort = {t1: "learnt by one", t2: "learnt by none"}
        else: t2 = a2[2]; sort = {t1: "learnt by one", t2: "learnt by one (second)"}
        SEL[kd][kk] = dict(learn=learn, test=[t1, t2], sort=sort, gaps={k: gap(k) for k in learn + [t1, t2]}, members=len(gr[kk]))
    print(kd, ": classes", len(gr), "| with two gaps of >= 2 members: with a third gap", len(first), ", without", len(second), "| drawn", len(pick))
hops = [k for kd in SEL for e in SEL[kd].values() for k in e.get("learn", []) + e["test"]]; assert len(set(hops)) == len(hops); RN.shuffle(hops)
json.dump(SEL, open(D + "/key/SEL.json", "w"), indent=0); json.dump(PRED4, open(D + "/key/PRED_c4r4.json", "w"), indent=0)
json.dump(hops, open(D + "/hops.json", "w")); json.dump({k: [[0, 0, 7]] for k in hops}, open(D + "/pcodes.json", "w"))
print("PIPs", len(hops), {kd: len(SEL[kd]) for kd in SEL}, "| test sorts", dict(collections.Counter((kd, s.split(" of ")[0]) for kd in SEL for e in SEL[kd].values() for s in e["sort"].values())))
for f in ("key/SEL.json", "key/PRED_c4r4.json", "hops.json", "pcodes.json"): print(f, hashlib.sha256(open(D + "/" + f, "rb").read()).hexdigest()[:16])
