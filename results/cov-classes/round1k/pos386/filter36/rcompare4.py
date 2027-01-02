# rcompare4.py (2 Jan ~18:37): rcompare3.py (cf9b5c2e) for reusegate 36d422f: the header prints the filter file's own sha256 (not a fixed commit),
# and POSRULE is the new place rule's text. Nothing else changed. Usage: rcompare4.py RECORDS.json RGATE_WORKTREE
# Compare mapping/reusegate.py (fa7c103, sha256 52b45e5513881e38) per PIP with chain_tile.py's v3 chain (master 1895d23), reason by reason.
# rcompare2.py (c8f8de5f, 57c227d) with the held tuple of fa7c103 and the counts Tycho asked for on 2 Jan ~15:38. Written 2 Jan ~15:40, before
# any v3 output of the round is read. Usage: rcompare3.py RECORDS.json RGATE_WORKTREE
# Added:
#  - lost only to the rule on measured positions: PIPs (and classes) refused with "class: a measured position is held, at the hole or not in the
#    interior" that refuse() would let through if that one test were left out (same record, that test alone switched off for the positions);
#    and how many of those classes offer another position that passes it (a member of the class in the round's pool, not yet measured,
#    whose place, held and guarded tests pass): one more measurement each would bring them back.
#  - records with a build name twice (the filter refuses them) and builds whose driver isn't a single wire.
import hashlib, sys, json, re, collections, importlib.util
REC = json.load(open(sys.argv[1])); spec = importlib.util.spec_from_file_location("reusegate", sys.argv[2] + "/mapping/reusegate.py")
G = importlib.util.module_from_spec(spec); spec.loader.exec_module(G); HELD = G.held_lists()
D = "/home/kalle/claude-c10lp-workdir/round1k-run"; CL = json.load(open(D + "/tile/classes.json")); P = json.load(open(D + "/key/POOL_local.json"))
P2 = re.compile(r"_X(\d+)_Y(\d+)_")
def hole(k): return any(1 <= int(x) <= 10 and 14 <= int(y) <= 20 for x, y in P2.findall(k))
def chain(k, r):
    s = CL[r["class"]]["status"]
    if s != "measured": return "key " + s
    if hole(k): return "hole"
    if len(r["own"]["builds"]) < 2: return "fewer than 2 corpus builds"
    if not r["certified_into"]: return "no certified PIP into v"
    if r["own"]["verdict"] != "agree": return "v3 " + r["own"]["verdict"]
    return "COVERED"
def strict(b): return len(b) >= 3 or (len(b) == 2 and b[0]["driver"] != b[1]["driver"] and sorted(b[0]["on"]) != sorted(b[1]["on"]))
def relax(r):
    r = json.loads(json.dumps(r))
    for e in r["measured"]:
        if e["runs"] == 1: e["runs"] = 2
    return r
def placed_ok(q): return not G.misplaced(q) and q not in HELD[0] and not (set(q.split("->")) & HELD[1])
POSRULE = "class: fewer than 3 positions that are not held, at the hole or outside the interior"
def refuse_wo_posrule(k, r):   # refuse() with the measured-position test alone left out
    pos = {q["pip"] for q in r["measured"]} - {k}; own = set(k.split("->"))
    held = (HELD[0] - pos, HELD[1] - ({w for q in pos for w in q.split("->")} - own), HELD[2])
    orig = G.misplaced
    G.misplaced = lambda p: orig(p) if p == k else None
    try: return G.refuse(k, r, held)
    finally: G.misplaced = orig
ch = {k: chain(k, r) for k, r in REC.items()}; fi = {k: G.refuse(k, r, HELD) or "QUALIFIES" for k, r in REC.items()}
f1 = {k: G.refuse(k, relax(r), HELD) or "QUALIFIES" for k, r in REC.items()}
print("== filter (%s, sha256 %s, as is) ==" % (sys.argv[2] + "/mapping/reusegate.py", hashlib.sha256(open(sys.argv[2] + "/mapping/reusegate.py", "rb").read()).hexdigest()[:16])); [print("%7d  %s" % (n, s)) for s, n in collections.Counter(fi.values()).most_common()]
print("== chain (v3, cert into v on 1895d23) =="); [print("%7d  %s" % (n, s)) for s, n in collections.Counter(ch.values()).most_common()]
print("== chain reason x filter reason ==")
for (a, b), n in sorted(collections.Counter((ch[k], fi[k]) for k in REC).items(), key=str): print("%7d  chain: %-34s | filter: %s" % (n, a, b))
cov = {k for k in REC if ch[k] == "COVERED"}; q = {k for k in REC if fi[k] == "QUALIFIES"}
print("== summary ==")
print("chain COVERED", len(cov), "| filter QUALIFIES", len(q), "| both", len(cov & q), "| covered, not qualified", len(cov - q), "| qualified, not covered", len(q - cov))
print("covered, not qualified, by filter reason:", dict(collections.Counter(fi[k] for k in cov - q)))
print("qualified, not covered, by chain reason:", dict(collections.Counter(ch[k] for k in q - cov)))
print("== what the two-runs rule costs ==")
q1 = {k for k in REC if f1[k] == "QUALIFIES"}
print("qualifies with one-run answers accepted", len(q1), "| as is", len(q), "| lost to the two-runs rule", len(q1 - q), "| of them chain-covered", len((q1 - q) & cov))
print("== the rule on measured positions ==")
hit = [k for k in REC if fi[k] == POSRULE]; only = [k for k in hit if refuse_wo_posrule(k, REC[k]) is None]
cls_hit = {REC[k]["class"] for k in hit}; cls_only = {REC[k]["class"] for k in only}
print("refused by it: PIPs", len(hit), "in", len(cls_hit), "classes | lost only to it (would qualify otherwise): PIPs", len(only), "in", len(cls_only), "classes")
why_pos = collections.Counter()
for kk in cls_hit:
    m = next(REC[k]["measured"] for k in REC if REC[k]["class"] == kk)
    for e in m:
        p = e["pip"]
        if G.misplaced(p): why_pos[G.misplaced(p)] += 1
        elif p in HELD[0]: why_pos["held, cut or refused before"] += 1
        elif set(p.split("->")) & HELD[1]: why_pos["a guarded wire"] += 1
print("  measured positions that break it (in the refused classes):", dict(why_pos))
measured_all = {e["pip"] for r in REC.values() for e in r["measured"]}
alt = {kk: [p for p in P["groups"].get(kk, []) if p not in measured_all and placed_ok(p)] for kk in cls_only}
print("  of the", len(cls_only), "classes lost only to it, offering another position that passes:", sum(1 for v in alt.values() if v),
      "| positions needed (one per bad position):", sum(sum(1 for e in next(REC[k]["measured"] for k in REC if REC[k]["class"] == kk) if not placed_ok(e["pip"])) for kk in cls_only if alt[kk]))
print("== build rules on chain-covered PIPs ==")
be = lambda k: G.builds_enough(REC[k]["own"]["builds"]); st = lambda k: strict(REC[k]["own"]["builds"])
print("chain stricter count", sum(map(st, cov)), "| filter builds_enough", sum(map(be, cov)), "| filter yes chain no", sum(be(k) and not st(k) for k in cov), "| filter no chain yes", sum(st(k) and not be(k) for k in cov))
def why_b(k):
    b = REC[k]["own"]["builds"]
    if len({x["build"] for x in b}) != len(b): return "a build name twice"
    if any(not (isinstance(x["driver"], str) and G.NAME.fullmatch(x["driver"])) for x in b): return "a build without a single driver"
    if any(not x["on"] for x in b): return "a build with no continuation"
    v = list({(x["driver"], frozenset(x["on"])) for x in b})
    if len({d for d, _ in v}) < 2: return "one driver only"
    if len({c for _, c in v}) < 2: return "one continuation set only"
    if len(v) == 2 and v[0][1] & v[1][1]: return "2 observations sharing a continuation"
    return "other"
print("  covered, refused by builds_enough, why:", dict(collections.Counter(why_b(k) for k in cov if not be(k))))
print("  records with a build name twice:", sum(len({x["build"] for x in r["own"]["builds"]}) != len(r["own"]["builds"]) for r in REC.values()))
print("== held lists on the pool ==", dict(collections.Counter(fi[k] for k in REC if fi[k] in ("held, cut or refused before", "a guarded wire", "class held"))))
print("== groups of the qualifying PIPs ==", dict(collections.Counter(g for k in q for g in G.groups(k, REC[k]))), "| in no group", sum(not G.groups(k, REC[k]) for k in q))
