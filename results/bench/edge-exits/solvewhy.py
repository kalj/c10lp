# the class solver's own reason for each class key of the switches in status.json (classsolve.solve_key, same code and
# index as the real solve), plus specimens and distinct positions per key; read-only (writes solvewhy.json here)
import collections, json, os, sys, time
os.environ["C10LP_GOALD"] = "1"
C = "/home/kalle/claude-c10lp-workdir/c10lp-115"; os.chdir(C)
sys.path[:0] = [os.path.join(C, d) for d in ("mapping", "lib", "flow", "nextpnr")]
import classsolve as CS
d = json.load(open("/home/kalle/claude-c10lp-workdir/edge-run/status.json"))["switches"]
keys = sorted({r["key"] for r in d.values() if r["key"]})
t0 = time.time(); CS._IX = CS._load(); print(f"index loaded {time.time() - t0:.0f} s; {len(keys)} keys", flush=True)
kid = CS._IX["keyed"]
out = {}
for i, ks in enumerate(keys):
    k = tuple(int(x) if x.lstrip("-").isdigit() else x for x in ks.split("|"))
    try:
        inst = kid[k]
    except KeyError:
        out[ks] = {"why": "never put to the solver (no corpus specimen under this key)", "specimens": 0, "positions": 0}
        continue
    n, npos = len(inst), len({v for _b, v in inst})
    try:
        _k, rec, why = CS.solve_key(k)
    except Exception as e:
        why = f"solver error: {type(e).__name__}"
    out[ks] = {"why": why, "specimens": n, "positions": npos}
    if i % 200 == 0: print(i, dict(collections.Counter(o["why"] for o in out.values())), flush=True)
json.dump(out, open("/home/kalle/claude-c10lp-workdir/edge-run/solvewhy.json", "w"), indent=0)
print("done", dict(collections.Counter(o["why"] for o in out.values())))
