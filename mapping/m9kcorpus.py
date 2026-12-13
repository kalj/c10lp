#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""M8 (a): routing corpus around the M9K blocks.  romx: builds (xdev.py: a ROM at an M9K site, its address counter in
one LAB, its data read by one LUT in another) at random sites and positions; per build Quartus's routing
back-annotation (.rcf) is reduced to each net's hop list and destinations, saved as out/<job>.rcfroutes.json beside
the cached RBF (both stay in out/, not committed; the learners keep derived cells only).  No board runs.

  m9kcorpus.py [N] [SEED] [romx|romxk|mulx]   (NPAR parallel builds, default 8; romxk: the clock on the global pin E2;
                                               mulx: an 18 x 18 multiplier in column X18 / X34, M10)
"""
from __future__ import annotations

import concurrent.futures as cf
import json
import os
import random
import re
import shutil
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # the repo root
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping", "hwtests")]
import rcfforce as F  # noqa: E402
import xdev  # noqa: E402

OUT = os.path.join(HERE, "out")
LABCOLS = [x for x in range(1, 41) if x not in (13, 18, 25, 34)]   # LAB columns (13 / 25 M9K, 18 / 34 multipliers)


def jobs(n: int, seed: int, head: str = "romx") -> list[xdev.Job]:
    rnd = random.Random(seed)
    out = []
    while len(out) < n:
        sx = rnd.choice((18, 34) if head == "mulx" else (13, 25))   # M10: the multiplier columns
        sy = rnd.randint(1, 28)
        near = lambda: (rnd.choice([x for x in LABCOLS if abs(x - sx) <= 6]),  # noqa: E731
                        min(28, max(1, sy + rnd.randint(-6, 6))))
        a, q = near(), near()
        if a == q:
            continue
        out.append(xdev.Job("c10_016", f"{head}:X{sx}_Y{sy}:{a[0]}_{a[1]}:{q[0]}_{q[1]}", (0, 0, 0)))
    return out


def one(job: xdev.Job):
    rp = xdev.bfile(OUT, job.name, ".rcfroutes.json")       # the build cache (issue #39)
    os.makedirs(os.path.dirname(rp), exist_ok=True)
    if os.path.exists(rp):
        return job.name, "cached"
    work = os.path.join(OUT, "work", job.name)
    if not os.path.isdir(work):                            # an interrupted run: cached RBF but no work directory
        for ext in (".rbf", ".json"):
            if os.path.exists(os.path.join(OUT, job.name + ext)):
                os.remove(os.path.join(OUT, job.name + ext))
    m = xdev.build_one(job, OUT, True)
    if not m.get("ok"):
        shutil.rmtree(work, ignore_errors=True)
        return job.name, "build failed"
    rc, out = F.run(work, "--back_annotate=routing")
    if rc:
        shutil.rmtree(work, ignore_errors=True)
        return job.name, "back-annotation failed"
    nets = {sig: [{"path": p, "dest": list(d)} for p, d in bl]
            for sig, bl in F.branches(open(os.path.join(work, "fuzz.rcf")).read()).items()}
    json.dump({"job": job.name, "nets": nets}, open(rp, "w"), indent=0)
    shutil.rmtree(work, ignore_errors=True)
    return job.name, "ok"


def main() -> int:
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 200
    seed = int(sys.argv[2]) if len(sys.argv) > 2 else 1
    head = sys.argv[3] if len(sys.argv) > 3 else "romx"
    js = jobs(n, seed, head)
    json.dump([j.name for j in js], open(os.path.join(OUT, f"m9kcorpus_{head}{seed}_jobs.json" if head != "romx" else
                                                       f"m9kcorpus_{seed}_jobs.json"), "w"), indent=0)
    st = {}
    with cf.ThreadPoolExecutor(int(os.environ.get("NPAR", "8"))) as ex:
        for name, s in ex.map(one, js):
            st[s] = st.get(s, 0) + 1
            if s not in ("ok", "cached"):
                print(name, s, flush=True)
    print(st)
    return 0


if __name__ == "__main__":
    sys.exit(main())
