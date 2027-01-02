# audit_draw.py (Tycho 2 Jan ~18:30; NOT RUN on the real records: no draw until Tycho says Karl approved and Kepler answered).
# The audit's draw for the PIPs reusegate.py lets through, per kind, sized by the filter's own release rule (reusegate 36d422f):
#   counted checks n with 3 x PIPs / n < MAX_WRONG (10)  ->  n = floor(0.3 x PIPs) + 1  (8,651 PIPs: 2,596)
#   at most PER_CLASS (10) per class (more aren't counted), at least PER_GROUP (60) per risky group (or all there are), CLASSES (50%) of the classes,
#   plus a margin for unanswered checks (MARGIN, default 5%: the measured share with no answer per run was 0.5-2.4% today; an unanswered check
#   doesn't count and more than 10% unanswered stops the kind).
# Method (seeded; the seed is given when the draw is made, not now): shuffle the pool with random.Random(SEED); take PIPs in that order while their
# class has fewer than PER_CLASS; stop at the target size. Then each risky group short of ceil(PER_GROUP / (1 - MARGIN)) (or all of the group)
# gets further PIPs of that group, in the same shuffled order, under the same class cap. Then the class share is checked (not forced).
# Usage: audit_draw.py RECORDS.json RGATE_WORKTREE SEED OUT_DIR [--margin 0.05]  -> OUT_DIR/draw.json (PIP list, sorted), draw_about.json (counts)
import sys, json, math, random, hashlib, collections, importlib.util
def main(argv):
    rec_p, rg, seed, out = argv[1:5]; margin = float(argv[argv.index("--margin") + 1]) if "--margin" in argv else 0.05
    s = importlib.util.spec_from_file_location("reusegate", rg + "/mapping/reusegate.py"); G = importlib.util.module_from_spec(s); s.loader.exec_module(G)
    REC = json.load(open(rec_p)); H = G.held_lists() if "--no-held" not in argv else (set(), set(), set())
    passed = {p: r for p, r in REC.items() if G.refuse(p, r, H) is None}
    about = {"records": hashlib.sha256(open(rec_p, "rb").read()).hexdigest()[:16], "reusegate": hashlib.sha256(open(rg + "/mapping/reusegate.py", "rb").read()).hexdigest()[:16],
             "seed": seed, "margin": margin, "kinds": {}}
    draw = []
    for k in G.KINDS:
        pool = sorted(p for p in passed if G.kind(p) == k)
        if not pool: continue
        need = math.floor(3 * len(pool) / G.MAX_WRONG) + 1; target = math.ceil(need / (1 - margin))
        order = pool[:]; random.Random(f"{seed}|{k}").shuffle(order)
        grp = {p: G.groups(p, passed[p]) for p in pool}; per_c = collections.Counter(); got = []
        def take(p):
            if p in got_s or per_c[passed[p]["class"]] >= G.PER_CLASS: return False
            got.append(p); got_s.add(p); per_c[passed[p]["class"]] += 1; return True
        got_s = set()
        for p in order:
            if len(got) >= target: break
            take(p)
        for g in G.GROUPS:
            have = sum(g in grp[p] for p in got); avail = sum(g in v for v in grp.values())
            want = min(math.ceil(G.PER_GROUP / (1 - margin)), avail)
            for p in order:
                if have >= want: break
                if g in grp[p] and take(p): have += 1
        classes = len({passed[p]["class"] for p in pool}); cap = sum(min(G.PER_CLASS, n) for n in collections.Counter(passed[p]["class"] for p in pool).values())
        about["kinds"][k] = {"pool": len(pool), "classes": classes, "counted checks needed": need, "target with margin": target, "drawn": len(got),
                             "class cap allows at most": cap, "classes reached": len(per_c), "classes needed": math.ceil(G.CLASSES * classes),
                             "per group drawn (pool)": {g: [sum(g in grp[p] for p in got), sum(g in v for v in grp.values())] for g in G.GROUPS},
                             "ok": len(got) >= target and len(per_c) >= G.CLASSES * classes}
        draw += got
    draw.sort(); json.dump(draw, open(out + "/draw.json", "w"), indent=0)
    about["draw sha256"] = hashlib.sha256(open(out + "/draw.json", "rb").read()).hexdigest()[:16]
    json.dump(about, open(out + "/draw_about.json", "w"), indent=1); print(json.dumps(about, indent=1)); return draw, passed, G
if __name__ == "__main__":
    main(sys.argv)
