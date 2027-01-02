# The round's v3 cases on covt that aren't agree / undecidable / no box (20 unexplained bit, 1 predicted bit off): look at each (Tycho's rule:
# every case listed). Local only (prints bit positions relative to nothing public; counts and PIP names go to the README). cwd c10lp-us978.
import sys, json, collections
R = "/home/kalle/claude-c10lp-workdir/round1k-run/covt"; D = "/home/kalle/claude-c10lp-workdir/round1k-run"; sys.argv = ["cconf3.py", R]
src = open("/home/kalle/claude-c10lp-workdir/cconf-run/cconf3.py").read().split("T = collections.Counter(); rnd")[0]; exec(src)
o3 = json.load(open(R + "/cconf3.json"))["per_pip"]; BAD = sorted(t for t, v in o3.items() if v["v2"] in ("unexplained bit", "predicted bit off"))
GS = json.load(open(D + "/tile/gapsplit.json")); CMPR = json.load(open(R + "/compare.json"))
cases = []
for t in BAD:
    u, v = t.split("->"); pred = {f * ROW + r for f, r in PRED[t]["bits"]}; box, kind = box2(t)
    for b in used[t]:
        c = cells[b]; s = {x for x in c[np.searchsorted(c, box[0] * ROW):np.searchsorted(c, (box[1] + 1) * ROW)].tolist() if box[2] <= x % ROW <= box[3]}
        hs = [(p, q) for p, q in hops(b) if (p, q) != (u, v)]; ex3 = set().union(*[fb(p, q) for p, q in hs if p + "->" + q in CERT3]) if hs else set()
        off = pred - set(c[np.isin(c, list(pred))].tolist()); un = s - ex3 - pred
        cases.append((t, b, off, un, [h for h in hs if h[0] + "->" + h[1] not in CERT3]))
key = lambda p, q: (int(nid[p]) << 32) | int(nid[q])
allc = {key(p, q): (p, q) for *_, hs in cases for p, q in hs if p in nid and q in nid}; ak = np.array(sorted(allc), dtype=np.int64)
builds_of = collections.defaultdict(list)
for bb, a in enumerate(ix["hops"]):
    if not len(a): continue
    hk = (a[:, 0].astype(np.int64) << 32) | a[:, 1]
    for h in hk[np.isin(hk, ak)].tolist(): builds_of[allc[h]].append(bb)
def xset(bb, x): c = cells[bb]; i = np.searchsorted(c, x); return i < len(c) and c[i] == x
byt = collections.defaultdict(list)
for cs in cases: byt[cs[0]].append(cs)
for t in BAD:
    cs = byt[t]; g = GS.get(t, {}) if isinstance(GS, dict) else {}
    print("\n==", t, "| v3", o3[t]["v2"], "| v2", "?", "| gap group", g if not isinstance(g, dict) else g.get("group", g), "| probe", CMPR.get(t, {}).get("verdict"), "| corpus builds", len(cs), "| pred bits", len(PRED[t]["bits"]))
    offs = collections.Counter(x for _, _, off, _, _ in cs for x in off); print("  predicted bits off: in", sum(1 for c in cs if c[2]), "of", len(cs), "builds;", "per bit: %s" % [n for _, n in offs.most_common()])
    print("  builds with an unexplained box bit:", sum(1 for c in cs if c[3]), "of", len(cs), "| unexplained cells per build:", [len(c[3]) for c in cs][:12])
    seen = set()
    for t_, b, off, un, hs in cs:
        for x in un:
            if x in seen: continue
            seen.add(x); sc = []
            for h in hs:
                bl = builds_of.get(h, []); 
                if not bl: continue
                k = sum(1 for bb in bl if xset(bb, x)); sc.append((k / len(bl), k, len(bl), h[0] + "->" + h[1], "model bits" if fb(*h) else "no model bits"))
            sc.sort(reverse=True); best = sc[0] if sc else None
            full = [r for r in sc if r[1] == r[2] and r[2] >= 3]
            ofthe = sum(1 for c in cs if xset(c[1], x))
            print("   cell (set in %d of %d builds routing t): best %s | candidates set in every build routing them (>=3): %d" % (ofthe, len(cs), "%d/%d %s (%s)" % best[1:] if best else None, len(full)))
