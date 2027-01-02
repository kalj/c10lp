# nocause.py v4 (2 Jan ~19:50; Kepler #84 comment 8313895304: cause "other" and an empty prediction are errors). v3's header:
# nocause.py CHUNK RUN (2 Jan ~19:40, before any audit answer is read; Kepler on #84, point 2): for every PIP the judge (pjB8 a2776f3b) gave
# "no answer" in this run, its cause from pjB8's own code, and a raw reading of the builds that route it. Causes (pjB8 lines 33/36):
#   "in no build" (H = 0); "no control build" (C = 0, H > 0: the judge doesn't search); "too few honoured builds or controls" (H < 8 or C < 4,
#   searched, no far bit). (An empty search with H >= 8, C >= 4 is "answer" with no near bits: compare84 counts it "missing".) Else "other".
# Raw reading (key/PRED.json's predicted bits, (frame, row) -> routegraph.cell_of -> rbf byte and bit, as pj.py maps them): in how many of the
# run's builds routing the PIP a predicted bit is clear. "judge found no bits" = searched (H, C > 0) and near = far = 0 with H >= 2.
# Loader: pj.py's (pbpilot-run, exec'd as pjB8 does), so H is the judge's own H. Writes judged/nocause_CHUNKRUN.json (counts per PIP, no bits).
# Usage (cwd c10lp-us978, master env, as the judge): nocause.py c1 A   (test: nocause.py CHUNK RUN HOPS BUILDDIR JUDGEDDIR PRED OUT)
import sys, os, json, collections
A = "/home/kalle/claude-c10lp-workdir/audit84-run"; CH_, RUN_ = sys.argv[1], sys.argv[2]   # (not c / r: the exec'd loader uses r as a loop variable)
HOPS_, BD_ = f"{A}/chunks/{CH_}.json", f"out/a84_{CH_}{RUN_}_builds"
JD, PRED_F, OUT_F = f"{A}/judged", f"{A}/key/PRED.json", f"{A}/judged/nocause_{CH_}{RUN_}.json"
if len(sys.argv) > 3:   # test on another run's files only: nocause.py CHUNK RUN HOPS BUILDDIR JUDGEDDIR PRED OUT
    HOPS_, BD_, JD, PRED_F, OUT_F = sys.argv[3:8]
src = open("/home/kalle/claude-c10lp-workdir/pbpilot-run/pj.py").read().split("out, loc = {}, {}")[0]
sys.argv = ["pj.py", HOPS_, BD_, "/dev/null", "/dev/null"]; exec(src)
J = json.load(open(f"{JD}/{CH_}{RUN_}_c.json")); PRED = json.load(open(PRED_F))
out = {}
for k in keys:
    if k not in J: raise SystemExit(f"{k} absent from {CH_}{RUN_}_c.json")
    e = J[k]
    if e["status"] != "no answer": continue
    u, v = k.split("->")
    H = [i for i, t in enumerate(info) if (u, v) in t[0]]
    if len(H) != e["H"]: raise SystemExit(f"{k}: H {len(H)} here, {e['H']} in the judge's file")
    if e["H"] == 0: cause = "in no build"
    elif e["C"] == 0: cause = "no control build"
    elif e["H"] < 8 or e["C"] < 4: cause = "too few honoured builds or controls"
    else: raise SystemExit(f"{k}: no answer with H {e['H']} >= 8 and C {e['C']} >= 4 and no far bit: a cause pjB8's code doesn't have")
    pb = []
    if k not in PRED: raise SystemExit(f"{k} absent from PRED")
    if not PRED[k]["bits"]: raise SystemExit(f"{k}: an empty prediction")
    for f, L in PRED[k]["bits"]:
        g = G.cell_of(f, L)
        if not g: raise SystemExit(f"{k}: a predicted bit without a cell")
        pb.append((32 + g[0] * 255 + g[1], g[2]))
    clear = sum(1 for i in H if any(not (rb[i][o] >> bt) & 1 for o, bt in pb))
    searched = e["H"] > 0 and e["C"] > 0
    out[k] = {"cause": cause, "H": e["H"], "C": e["C"], "builds with a predicted bit clear": clear,
              "judge found no bits": bool(searched and e.get("near", 0) == 0 and e.get("far", 0) == 0 and e["H"] >= 2)}
json.dump(out, open(OUT_F, "w"), indent=0)
print(CH_, RUN_, "no answer", len(out), dict(collections.Counter(x["cause"] for x in out.values())),
      "| a predicted bit clear in a build:", sum(x["builds with a predicted bit clear"] > 0 for x in out.values()), "| judge found no bits:", sum(x["judge found no bits"] for x in out.values()))
