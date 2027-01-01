#!/usr/bin/env python3
"""rc106-run/cmp/x13cmp.py N SEED0 JOBS (run in a c10lp worktree; env as romval, RV_RAM=1, RV_RES): Tycho 1 Jan 07:40: N 9-bit RAM designs
at X13_Y11 only, through mapping/romval.one (the same per-seed design as romval), seeds = the first N seeds >= SEED0 that romval would
put at X13_Y11 (seed % len(ready) == its index).  Prints romval's line per design and a summary; records to RV_RES."""
import os, sys, json, time, concurrent.futures as cf
sys.path[:0] = ["mapping", "lib", "flow"]
n, s0, jobs = int(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3])
sys.argv = ["romval.py"]
import romval
OUT = romval.OUT; RES = romval.RES
ready = [s for s, x in json.load(open(os.path.join(OUT, "m9kram_strict.json")))["sites"].items() if x["ready"]]
idx = ready.index("X13_Y11")
seeds = [s for s in range(s0, s0 + 6 * n + 6) if s % len(ready) == idx][:n]
got = json.load(open(RES)) if os.path.exists(RES) else {}
t0 = time.time()
with cf.ThreadPoolExecutor(jobs) as ex:
    todo = {ex.submit(romval.one, "X13_Y11", s): s for s in seeds if f"rv{s}" not in got}
    for f in cf.as_completed(todo):
        r = got[f"rv{todo[f]}"] = f.result()
        print(f"rv{todo[f]} {r['site']}: " + ("certified, " + {True: "IDENTICAL", False: "DIFFERENT", None: "not compared"}[r["identical"]]
              if r["certified"] else "not certified") + f", {r['seconds']} s {r.get('why', '')}"[:200], flush=True)
        json.dump(got, open(RES, "w"), indent=0, sort_keys=True)
c = [r for r in got.values() if r["certified"]]
print(f"{len(got)} designs at X13_Y11, {len(c)} certified, {sum(r['identical'] is True for r in c)} identical, "
      f"{sum(r['identical'] is False for r in c)} DIFFERENT; seconds total {sum(r['seconds'] for r in got.values())}, "
      f"certified mean {sum(r['seconds'] for r in c) / max(len(c), 1):.0f}; wall {time.time() - t0:.0f} s; ready {ready}")
