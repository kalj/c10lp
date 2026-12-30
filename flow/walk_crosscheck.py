#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""#107 step 2: the cross-check of the incremental strict walk.  Takes the strict walk as the cache gives it (kept
LABs from the previous table state plus the re-walked ones: lib/stwalk.py), walks every LAB afresh without the cache,
and compares the two LAB by LAB: the PIPs and the hops asked about.  Exit 0 only when all are identical.
  C10LP_GOALD=1 python3 flow/walk_crosscheck.py [--jobs N]
The table tripwire runs it once a day; a difference means the incremental walk kept a LAB it should not have."""
import multiprocessing as mp
import os
import sys
import time

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping", "nextpnr")]
import stwalk  # noqa: E402


def main() -> int:
    import basegen as B
    jobs = int(sys.argv[sys.argv.index("--jobs") + 1]) if "--jobs" in sys.argv else 8
    labs = sorted(xy for xy, _f, _l in B.labs())
    t = time.time()
    cached = stwalk.fill(labs, True, jobs)
    inc = stwalk.last_incremental
    t1 = time.time() - t
    q = stwalk._q[stwalk._variant(True)]
    t = time.time()
    with mp.get_context("fork").Pool(jobs) as pool:
        got = pool.map(stwalk._compute_strict, labs, chunksize=4)
    bad = [xy for xy, r, a in got if cached[xy] != r or xy not in q or list(q[xy]) != list(a)]
    print(f"walk cross-check: {len(labs)} LABs, {sum(len(v) for v in cached.values())} PIPs; cache "
          f"{'incremental ' + str(inc) if inc else 'as stored or full'} in {t1:.0f} s, fresh walk {time.time() - t:.0f} s; "
          f"{len(bad)} LABs differ {bad[:5] if bad else ''} -> {'PASS' if not bad else 'FAIL'}")
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())
