#!/usr/bin/env python3
"""Resume a stopped tiersample run (benny, 30 Dec 21:15): runs mapping/tiersample.py with the same arguments, but a
build whose .route.json already exists in C10LP_FUZZ is not made again. Planning is deterministic for a seed, so the
job names match the stopped run's; tiersample reads each build's records from disk by job name either way.
Run from the worktree: python3 resume.py <tiersample arguments>"""
import os, sys, runpy
sys.path[:0] = ["mapping", "lib", "flow"]
import rcffuzz, xdev
_orig = rcffuzz.build
N = {"cached": 0, "built": 0}
def build(plan, seed):
    if plan and all(len(p_) <= 7 for p_ in plan):
        spec = "-".join(f"{p_[3][0]}_{p_[3][1]}_{p_[3][2]}_{p_[4][0]}_{p_[4][1]}_{p_[4][2]}" for p_ in plan)
        nm = xdev.Job("c10_016", f"fz:{seed}:{spec}", (10, 10, 0), "vidor").name
        if os.path.exists(os.path.join(os.environ["C10LP_FUZZ"], nm + ".route.json")):
            N["cached"] += 1
            return {"seed": seed, "cached": True}
    N["built"] += 1
    return _orig(plan, seed)
rcffuzz.build = build
sys.argv = ["mapping/tiersample.py"] + sys.argv[1:]
try:
    runpy.run_path("mapping/tiersample.py", run_name="__main__")
finally:
    print(f"resume: {N['cached']} builds reused, {N['built']} made", flush=True)
