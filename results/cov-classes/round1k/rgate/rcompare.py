# Compare mapping/reusegate.py's verdict per PIP with chain_tile.py's v3 chain (master 1895d23), reason by reason. Written 2 Jan ~15:35 (Tycho),
# before any v3 output of the round is read. Usage: rcompare.py RECORDS.json REUSEGATE.py   (no index needed: builds come from the records)
# chain reason (chain_tile.py's order): key not measured -> hole -> fewer than 2 corpus builds -> no certified PIP into v -> v3 verdict -> COVERED
# filter reason: reusegate.refuse() as is. Also, to see what each stricter condition costs: refuse() with one-run answers counted as two
# ("one run accepted"), and chain-covered PIPs by the filter's build rule vs chain_tile's stricter count.
import sys, json, re, collections, importlib.util
REC = json.load(open(sys.argv[1])); spec = importlib.util.spec_from_file_location("reusegate", sys.argv[2]); G = importlib.util.module_from_spec(spec); spec.loader.exec_module(G)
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
def strict(b): return len(b) >= 3 or (len(b) == 2 and b[0][0] != b[1][0] and b[0][1] != b[1][1])   # chain_tile's stricter count (tuples)
def relax(r):
    r = json.loads(json.dumps(r))
    for e in r["measured"]:
        if e["runs"] == 1: e["runs"] = 2
    return r
ch = {k: chain(k, r) for k, r in REC.items()}; fi = {k: G.refuse(r) or "QUALIFIES" for k, r in REC.items()}; f1 = {k: G.refuse(relax(r)) or "QUALIFIES" for k, r in REC.items()}
print("== filter (reusegate.py as is) =="); [print("%7d  %s" % (n, s)) for s, n in collections.Counter(fi.values()).most_common()]
print("== chain (v3, cert into v on 1895d23) =="); [print("%7d  %s" % (n, s)) for s, n in collections.Counter(ch.values()).most_common()]
print("== chain reason x filter reason ==")
for (a, b), n in sorted(collections.Counter((ch[k], fi[k]) for k in REC).items(), key=str): print("%7d  chain: %-32s | filter: %s" % (n, a, b))
cov = [k for k in REC if ch[k] == "COVERED"]; q = [k for k in REC if fi[k] == "QUALIFIES"]
print("== summary ==")
print("chain COVERED", len(cov), "| filter QUALIFIES", len(q), "| both", len(set(cov) & set(q)), "| covered, not qualified", len(set(cov) - set(q)), "| qualified, not covered", len(set(q) - set(cov)))
print("covered, not qualified, by filter reason:", dict(collections.Counter(fi[k] for k in set(cov) - set(q))))
print("qualified, not covered, by chain reason:", dict(collections.Counter(ch[k] for k in set(q) - set(cov))))
print("== what the two-runs rule costs ==")
q1 = [k for k in REC if f1[k] == "QUALIFIES"]
print("qualifies with one-run answers accepted", len(q1), "| as is", len(q), "| lost to the two-runs rule", len(set(q1) - set(q)))
print("lost, of them chain-covered", len((set(q1) - set(q)) & set(cov)))
print("== build rules on chain-covered PIPs ==")
print("chain stricter count", sum(strict(REC[k]["own"]["builds"]) for k in cov), "| filter builds_enough", sum(G.builds_enough(REC[k]["own"]["builds"]) for k in cov),
      "| differ", sum(strict(REC[k]["own"]["builds"]) != G.builds_enough(REC[k]["own"]["builds"]) for k in cov))
print("  2-build cases that differ:", dict(collections.Counter((strict(REC[k]["own"]["builds"]), G.builds_enough(REC[k]["own"]["builds"]),
      "driver None" if None in (REC[k]["own"]["builds"][0][0], REC[k]["own"]["builds"][1][0]) else "same driver" if REC[k]["own"]["builds"][0][0] == REC[k]["own"]["builds"][1][0] else "drivers differ",
      "a continuation empty" if not (REC[k]["own"]["builds"][0][1] and REC[k]["own"]["builds"][1][1]) else "continuations share one" if set(REC[k]["own"]["builds"][0][1]) & set(REC[k]["own"]["builds"][1][1]) else "disjoint")
      for k in cov if len(REC[k]["own"]["builds"]) == 2 and strict(REC[k]["own"]["builds"]) != G.builds_enough(REC[k]["own"]["builds"]))))
print("== by kind ==", dict(collections.Counter(r["kind"] for r in REC.values())))
