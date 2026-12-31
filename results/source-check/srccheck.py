#!/usr/bin/env python3
"""Source check (Tycho 31 Dec, #108): snetlist.prove_source(TOP.v, TOP, TOP.json) on the saved sets of rp-run/dirs.txt
(the 15,540 complete sets: decoded_TOP.v + TOP.json + ypnr_TOP.rbf), from the checkout c10lp-src at master 45c329e.
  srccheck.py LIST OUT.json [--jobs J] [--stop SECONDS]     LIST: lines "dir top"
Per design: answer (True/False/None), how, seconds, peak RSS of its Yosys runs (MB), certified (from the batch's results file),
async (a dffeas whose prn isn't constant 1 or aload isn't constant 0: an asynchronous set / load)."""
import json, os, sys, time, resource
from concurrent.futures import ProcessPoolExecutor, as_completed
SRC = "/home/kalle/claude-c10lp-workdir/c10lp-src"
def asyncset(net, top):
    m = json.load(open(net))["modules"][top]
    return any(c["type"] == "dffeas" and (c["connections"].get("prn", ["1"]) != ["1"] or c["connections"].get("aload", ["0"]) != ["0"])
               for c in m["cells"].values())
def one(job):
    d, top = job
    os.chdir(SRC); sys.path[:0] = [SRC + "/flow", SRC + "/lib"]
    import snetlist as S
    t = time.time()
    try:
        ok, how, p = S.prove_source(os.path.join(d, top + ".v"), top, os.path.join(d, top + ".json"))
        err = "" if ok else ((p.stderr or "") + (p.stdout or "")).strip()[-300:]
    except Exception as e:
        ok, how, err = "error", "exception", repr(e)[-300:]
    try: asy = asyncset(os.path.join(d, top + ".json"), top)
    except Exception: asy = None
    return d, top, {"answer": ok, "how": how, "seconds": round(time.time() - t, 1), "async": asy,
                    "peak_mb": resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss // 1024, **({"err": err} if err else {})}
if __name__ == "__main__":
    a = sys.argv; jobs = int(a[a.index("--jobs") + 1]) if "--jobs" in a else 8
    stop = float(a[a.index("--stop") + 1]) if "--stop" in a else 1e9
    todo = [tuple(l.split()) for l in open(a[1]) if l.strip()]
    out = json.load(open(a[2])) if os.path.exists(a[2]) else {}
    todo = [j for j in todo if f"{j[0]}|{j[1]}" not in out]
    t0 = time.time(); n = 0
    with ProcessPoolExecutor(jobs, max_tasks_per_child=1) as ex:
        fs = [ex.submit(one, j) for j in todo]
        for f in as_completed(fs):
            d, top, r = f.result(); out[f"{d}|{top}"] = r; n += 1
            if r["answer"] is False: print("DIFFERENT", d, top, r["how"], r.get("err", "")[-150:].replace("\n", " "), flush=True)
            if n % 50 == 0:
                json.dump(out, open(a[2], "w"), indent=0); print(time.strftime("%T"), n, "of", len(todo), flush=True)
            if time.time() - t0 > stop:
                print("STOP: time limit", stop, "s", flush=True)
                for g in fs: g.cancel()
                break
    json.dump(out, open(a[2], "w"), indent=0)
    import collections; print(dict(collections.Counter(str(r["answer"]) for r in out.values())), "in", round(time.time() - t0), "s")
