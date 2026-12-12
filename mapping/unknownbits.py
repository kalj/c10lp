#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Goal C (R5): the unknown-bit measure, Project X-Ray style: decode Quartus's own builds (a random sample of corpus
RBFs) with the strict decoder (flow/sdecode.py: strictly accepted switches, proven rules, LUT and LE configuration) and
count the set cells nothing explains.  Not a held-out test: the same corpus also fed peeling, correlation, the solver
and the switch model (issue #21), so this measures how much of what Quartus uses the tables cover, not an
independent error rate (that is mapping/holdout.py's evaluation half and the direct measurements).

The fraction of a vendor build's set cells the strict database explains says how much of what Quartus actually uses
is covered; the unexplained ones, grouped by area (routing / LE / other), point at what is still unmeasured.
  unknownbits.py [N] [--seed S] [--jobs J]       (default 200 builds) -> out/unknownbits.json
"""
import collections
import json
import os
import random
import sys
from concurrent.futures import ProcessPoolExecutor

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping", "nextpnr")]
OUT = os.path.join(HERE, "out")
CORPUS = os.path.expanduser(os.environ.get("C10LP_CORPUS", "~/.cache/c10lp-corpus"))
_D = None


def one(path):
    global _D
    import sdecode as SD
    if _D is None:
        _D = SD.Decoder()
    rbf = open(path, "rb").read()
    try:
        r = _D.decode(rbf)
    except Exception as e:                               # noqa: BLE001
        return os.path.basename(path), {"error": str(e)[:120]}
    unk = r.get("unknown") or []
    cells = r.get("cells") or {}
    return os.path.basename(path), {"cells": {k: (len(v) if hasattr(v, "__len__") else v) for k, v in cells.items()},
                                    "unknown": len(unk), "unknown_sample": [list(c) for c in list(unk)[:20]]}


def main() -> int:
    a = sys.argv[1:]
    n = int(a[0]) if a and not a[0].startswith("--") else 200
    seed = int(a[a.index("--seed") + 1]) if "--seed" in a else 1
    jobs = int(a[a.index("--jobs") + 1]) if "--jobs" in a else 8
    fs = sorted(os.path.join(CORPUS, e.name) for e in os.scandir(CORPUS) if e.name.endswith(".rbf"))
    fs = random.Random(seed).sample(fs, min(n, len(fs)))
    res = {}
    with ProcessPoolExecutor(jobs) as ex:
        for name, rec in ex.map(one, fs, chunksize=4):
            res[name] = rec
    json.dump(res, open(os.path.join(OUT, "unknownbits.json"), "w"), indent=0)
    ok = [r for r in res.values() if "error" not in r]
    tot = collections.Counter()
    for r in ok:
        for k, v in r["cells"].items():                  # categories, the unexplained ones as "unknown (...)"
            tot[k] += v if isinstance(v, int) else 0
    allc = sum(tot.values())
    unk = sum(v for k, v in tot.items() if k.startswith("unknown"))
    print(f"{len(ok)} Quartus builds decoded ({len(res) - len(ok)} errors): set cells by category {dict(tot)}; "
          f"unexplained {unk} of {allc} ({100 * unk / max(allc, 1):.1f}%) -> out/unknownbits.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
