# dryrun.py: audit_draw.py on MADE-UP records (no real PIP record is read): 900 classes with 3-25 members each (made-up C4->R4 names in the filter's
# interior, off the hole), records built to pass reusegate.refuse() with no held lists; risky groups set at random (shape 25%, gap 35%, two builds 1%;
# edge from the names). Then a simulated audit (every drawn PIP "equal" by probe, 3% "unanswered") through reusegate.release(): must be released;
# and the same with one "more": must STOP. Usage: dryrun.py RGATE_WORKTREE OUT_DIR
import sys, json, random, os
sys.argv += [] ; rg, out = sys.argv[1], sys.argv[2]
import importlib.util
s = importlib.util.spec_from_file_location("reusegate", rg + "/mapping/reusegate.py"); G = importlib.util.module_from_spec(s); s.loader.exec_module(G)
RN = random.Random(1); REC = {}; H = (set(), set(), set())
def name(x, y, i, j): return f"C4_X{x}_Y{y}_N0_I{i}->R4_X{x + 1}_Y{y}_N0_I{j}"
spots = [(x, y) for x in range(G.X[0], G.X[1]) for y in range(G.Y[0], G.Y[1] + 1) if not G.misplaced(name(x, y, 0, 0))]
for c in range(900):
    i, j = c % 16, c // 16; mem = RN.sample(spots, RN.randint(6, 28)); ps = [name(x, y, i, j) for x, y in mem]
    meas = [{"pip": p, "gap": -35, "bits": "made-up", "runs": 2, "flag": False} for p in ps[:3]]
    for p in ps[3:]:
        two = RN.random() < 0.01; gap = 95 if RN.random() < 0.35 else -35
        m = meas if gap == -35 else meas[:2] + [dict(meas[2], gap=95)]
        b = [{"build": f"b{n}", "driver": f"R4_X1_Y{n + 1}_N0_I{n}", "on": [f"C4_X2_Y{n + 1}_N0_I{n}"]} for n in range(2 if two else 3)]
        REC[p] = {"class": f"made-up class {c}", "gap": gap, "other_shape": RN.random() < 0.25, "measured": m, "own": {"verdict": "agree", "builds": b}, "certified_into": True}
why = {p: G.refuse(p, r, H) for p, r in REC.items()}
import collections; print("made-up records", len(REC), "| refuse():", dict(collections.Counter(w or "QUALIFIES" for w in why.values())))
json.dump(REC, open(out + "/madeup_records.json", "w"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import audit_draw as A
draw, passed, _ = A.main(["audit_draw.py", out + "/madeup_records.json", rg, "dry-run-seed", out, "--no-held"])
aud = {p: {"how": "probe", "outcome": "unanswered" if RN.random() < 0.03 else "equal"} for p in draw}
for k, v in G.release(passed, aud, draw).items(): print("simulated audit, all equal, 3% unanswered:", k, v)
aud[draw[0]]["outcome"] = "more"
for k, v in G.release(passed, aud, draw).items(): print("same with one 'more':", k, v)
