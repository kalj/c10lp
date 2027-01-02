# How many of the round's 15,880 pool PIPs reusegate.py's held lists remove, per list, and assoc_hold.json's by recorded reason. Names only.
# Usage: heldcount.py RGATE_WORKTREE   (reads its out/ and docs/goal_d/ as reusegate.held_lists() does; 57c227d)
import sys, json, gzip, re, os, collections
G = sys.argv[1]; D = "/home/kalle/claude-c10lp-workdir/round1k-run"
P = json.load(open(D + "/key/POOL_local.json")); pool = [k for kk in P["rank"] for k in P["groups"][kk]]
ld = lambda f: json.load(gzip.open(os.path.join(G, f)) if f.endswith(".gz") else open(os.path.join(G, f)))
a = ld("out/assoc_hold.json"); d1 = set(ld("out/d1_excluded.json")["excluded"]); hf = {h for h, e in ld("out/hopfix.json").items() if isinstance(e, dict) and e.get("refused")}
NAME = re.compile(r"([A-Z0-9_]+)_X(\d+)_Y(\d+)_N\d+_I\d+")
e56 = {h for h in re.findall(r"[A-Z0-9_]+->[A-Z0-9_]+", json.dumps(ld("docs/goal_d/e56_cut.json.gz"))) if all(NAME.fullmatch(w) for w in h.split("->"))}
wires = set(ld("docs/goal_d/guard_wires.json")["wires"])
def why(v):
    if isinstance(v, list): return "assoc.py cell(s) recorded: a corpus check spoke against it" if v else "no cell recorded: not measured, reading failed, or rim deferral (lack of evidence)"
    t = v.lower()
    if "precaution" in t or "never in a quartus-identical" in t or "can't build" in t: return "text: precaution / not seen used (lack of evidence): " + v[:60]
    return "text: a check spoke against it: " + v[:60]
S = set(pool); held = set(a["held"])
print("pool PIPs", len(pool))
for n, s in (("assoc_hold held", held), ("d1_excluded", d1), ("hopfix refused", hf), ("e56 cut", e56)): print("  in %-16s %6d  (list size %d)" % (n, len(S & s), len(s)))
g = {k for k in pool if set(k.split("->")) & wires}; print("  touching a guarded wire %6d  (%d wires)" % (len(g), len(wires)))
bad = held | d1 | hf | e56; anyl = {k for k in pool if k in bad} | g; print("  removed by any of them", len(anyl), "| left", len(pool) - len(anyl))
c = collections.Counter(why(a["held"][k]) for k in pool if k in held)
print("assoc_hold.json, pool PIPs by recorded reason:"); [print("  %6d  %s" % (n, r)) for r, n in c.most_common()]
print("  (class keys held in held_class_keys: %d; not used by reusegate.py)" % len(a["held_class_keys"]))
c2 = collections.Counter(why(v) for v in a["held"].values()); print("assoc_hold.json, all %d held by recorded reason:" % len(a["held"])); [print("  %6d  %s" % (n, r)) for r, n in c2.most_common()]
