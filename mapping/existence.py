#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Switch existence per position from forced routes (the user's OK, 2026-12-14: Quartus's RCF errors as an existence
oracle; derived facts only).

Reads the fuzz builds' route records (mapping/rcffuzz.py since 798cec4: "forced_msg" and "forced_path" per probe):
  honoured                 -> every hop of the forced path exists at its position
  "rcf error at hop K"     -> the hop into the path's resource K was refused (it doesn't exist there, or conflicts)
  rerouted                 -> nothing
and every hop of the corpus index's routes (Quartus routed it) counts as existing.  A hop with refusals and no
existence evidence is "refused"; one with both is "conflicting" (a context-dependent refusal: re-test).

  existence.py [DIR ...] [--only FILE] [--jobs J]   (default: $C10LP_FUZZ or out/fuzz_corpus)  -> out/existence.json
      --only FILE: report only the hops of FILE (a JSON list of "u->v", e.g. out/exist_targets.json)
      {"exists": [...], "refused": {hop: n}, "conflicting": {hop: [n_exists, n_refused]}} and counts on stdout
"""
from __future__ import annotations

import collections
import glob
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(HERE, "out")


def _scan(files):
    yes, no, n = collections.Counter(), collections.Counter(), collections.Counter()
    for p in files:
        try:
            r = json.load(open(p))
        except (OSError, ValueError):
            continue
        for path in r.get("paths", {}).values():           # what Quartus routed: exists
            ns = [x[0] for x in path if isinstance(x, list) and x and isinstance(x[0], str)]
            for u, v in zip(ns, ns[1:]):
                yes[f"{u}->{v}"] += 1
        msgs, fps = r.get("forced_msg"), r.get("forced_path")
        if not (msgs and fps):
            n["builds without messages (before 798cec4)"] += 1
            continue
        n["builds with messages"] += 1
        for tag, m in msgs.items():
            fp = fps.get(tag) or []
            mm = re.match(r"rcf error at hop (\d+)", m or "")
            if mm and 0 < int(mm[1]) < len(fp):
                k = int(mm[1])
                no[f"{fp[k - 1]}->{fp[k]}"] += 1
                n["refusals"] += 1
            elif m == "honoured":
                n["honoured probes"] += 1
            else:
                n[m or "?"] += 1
    return yes, no, n


def main() -> int:
    args = sys.argv[1:]
    only = None
    if "--only" in args:
        i = args.index("--only")
        only = set(json.load(open(args[i + 1])))
        del args[i:i + 2]
    jobs = 1
    if "--jobs" in args:
        i = args.index("--jobs")
        jobs = int(args[i + 1])
        del args[i:i + 2]
    dirs = [a for a in args if not a.startswith("--")] or [os.environ.get("C10LP_FUZZ", os.path.join(OUT, "fuzz_corpus"))]
    files = [p for d in dirs for p in glob.glob(os.path.join(d, "*.route.json"))]
    yes, no, n = collections.Counter(), collections.Counter(), collections.Counter()
    chunks = [files[i:i + 500] for i in range(0, len(files), 500)]
    if jobs > 1:
        import multiprocessing as mp
        with mp.Pool(jobs) as pool:
            parts = pool.map(_scan, chunks, chunksize=1)
    else:
        parts = map(_scan, chunks)
    for y_, n_, c_ in parts:                             # (counts: the merge order doesn't matter)
        yes.update(y_); no.update(n_); n.update(c_)
    if only is not None:
        yes = collections.Counter({h: c for h, c in yes.items() if h in only})
        no = collections.Counter({h: c for h, c in no.items() if h in only})
        n["targets"] = len(only)
        n["targets never forced or seen"] = len(only - set(yes) - set(no))
    refused = {h: c for h, c in no.items() if h not in yes}
    conflicting = {h: [yes[h], c] for h, c in no.items() if h in yes}
    json.dump({"exists": sorted(yes), "refused": dict(sorted(refused.items())), "conflicting": dict(sorted(conflicting.items()))},
              open(os.path.join(OUT, "existence.json"), "w"), separators=(",", ":"))
    print(dict(n), f"| hops seen existing {len(yes)}, refused {len(refused)}, conflicting {len(conflicting)} -> out/existence.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
