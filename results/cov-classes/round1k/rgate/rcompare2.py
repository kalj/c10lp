# Compare mapping/reusegate.py (57c227d, c1dc56194ccce667) per PIP with chain_tile.py's v3 chain (master 1895d23), reason by reason.
# Replaces rcompare.py (553ada82, 1575c08's format; never run). Written 2 Jan ~15:27 (Tycho), before any v3 output of the round is read.
# Usage: rcompare2.py RECORDS.json RGATE_WORKTREE   (imports RGATE_WORKTREE/mapping/reusegate.py; held lists from that worktree, as its main())
# chain reason (chain_tile.py's order): key not measured -> hole -> fewer than 2 corpus builds -> no certified PIP into v -> v3 verdict -> COVERED
# filter reason: reusegate.refuse(pip, record, held_lists()) as is. Also what each stricter condition costs on its own: refuse() with one-run
# answers counted as two ("one run accepted"), and on chain-covered PIPs the filter's build rule vs chain_tile's stricter count.
import sys, json, re, collections, importlib.util
REC = json.load(open(sys.argv[1])); spec = importlib.util.spec_from_file_location("reusegate", sys.argv[2] + "/mapping/reusegate.py")
G = importlib.util.module_from_spec(spec); spec.loader.exec_module(G); HELD = G.held_lists()
D = "/home/kalle/claude-c10lp-workdir/round1k-run"; CL = json.load(open(D + "/tile/classes.json"))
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
def strict(b):      # chain_tile's stricter count: 3 builds, or 2 with different drivers and different continuations
    return len(b) >= 3 or (len(b) == 2 and b[0]["driver"] != b[1]["driver"] and sorted(b[0]["on"]) != sorted(b[1]["on"]))
def relax(r):
    r = json.loads(json.dumps(r))
    for e in r["measured"]:
        if e["runs"] == 1: e["runs"] = 2
    return r
ch = {k: chain(k, r) for k, r in REC.items()}; fi = {k: G.refuse(k, r, HELD) or "QUALIFIES" for k, r in REC.items()}
f1 = {k: G.refuse(k, relax(r), HELD) or "QUALIFIES" for k, r in REC.items()}
print("== filter (reusegate.py 57c227d as is) =="); [print("%7d  %s" % (n, s)) for s, n in collections.Counter(fi.values()).most_common()]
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
print("  classes with a one-run position:", sum(1 for kk in {r["class"] for r in REC.values()} if any(e["runs"] == 1 for e in next(r for r in REC.values() if r["class"] == kk)["measured"])))
print("== build rules on chain-covered PIPs ==")
be = lambda k: G.builds_enough(REC[k]["own"]["builds"]); st = lambda k: strict(REC[k]["own"]["builds"])
print("chain stricter count", sum(map(st, cov)), "| filter builds_enough", sum(map(be, cov)), "| filter yes chain no", sum(be(k) and not st(k) for k in cov), "| filter no chain yes", sum(st(k) and not be(k) for k in cov))
def why_b(k):
    b = REC[k]["own"]["builds"]
    if any(x["driver"] is None for x in b): return "a build without a single driver"
    if any(not x["on"] for x in b): return "a build with no continuation"
    v = list({(x["driver"], frozenset(x["on"])) for x in b})
    if len({d for d, _ in v}) < 2: return "one driver only"
    if len(v) == 2 and v[0][1] & v[1][1]: return "2 observations sharing a continuation"
    return "other"
print("  covered, refused by builds_enough, why:", dict(collections.Counter(why_b(k) for k in cov if not be(k))))
print("== held lists on the pool ==", dict(collections.Counter(fi[k] for k in REC if fi[k] in ("held, cut or refused before", "a guarded wire"))))
print("== groups of the qualifying PIPs ==", dict(collections.Counter(g for k in q for g in G.groups(k, REC[k]))), "| in no group", sum(not G.groups(k, REC[k]) for k in q))
print("== kinds ==", dict(collections.Counter(G.kind(k) for k in REC)))
