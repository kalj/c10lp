#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""#74: replicate far flags.  Reads tiersample far-span records; no tables, no bitstreams.

  replicate.py --screen <record.json[.gz]>... --fresh <record.json[.gz]>... [--out replication.json]

--screen: the records of the run(s) that flagged (far verdict = farrule.LACKS).  The flagged cells of a hop are those
          set in every honoured build of that record and in none of its controls.
--fresh:  the records of the replication run(s): another seed, the flagged hops forced again.  Their far sets are
          pooled per hop over all files given.
Each flagged hop gets lib/farrule.py's replicate() verdict: replicated (a flaw candidate; a flaw after farrule.attribute()), not replicated (withdraw the flag),
or not measured (fewer than 12 honoured builds or 6 controls in the fresh runs, or the hop is not in them).
Exit status 1 if any flag replicated."""
import collections
import gzip
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "lib"))
import farrule as F  # noqa: E402


def load(path):
    with (gzip.open(path, "rt") if path.endswith(".gz") else open(path)) as f:
        j = json.load(f)
    return {h: e for h, e in j.items() if isinstance(e, dict) and "->" in h and "far verdict" in e}


def cells(lists):
    return [set(map(tuple, x)) for x in lists]


def run(screen, fresh):
    flagged = collections.defaultdict(set)
    for rec in screen:
        for h, e in rec.items():
            if e["far verdict"] != F.LACKS:
                continue
            fb, fc = cells(e.get("far set (builds)", [])), cells(e.get("far set (controls)", []))
            if fb:
                flagged[h] |= set.intersection(*fb) - (set().union(*fc) if fc else set())
    pool = collections.defaultdict(lambda: ([], []))
    for rec in fresh:
        for h, e in rec.items():
            if h in flagged:
                pool[h][0].extend(cells(e.get("far set (builds)", [])))
                pool[h][1].extend(cells(e.get("far set (controls)", [])))
    out, counts = {}, collections.Counter()
    for h in sorted(flagged):
        fb, fc = pool[h]
        v, d = F.replicate(flagged[h], fb, fc)
        counts[v] += 1
        out[h] = {"verdict": v, "cells": {f"{c}": {"honoured with it": a, "honoured": n, "controls with it": k, "controls": m}
                                           for c, (a, n, k, m) in d.items()}}
    return {"counts": dict(counts), "flags": out}


if __name__ == "__main__":
    a = sys.argv[1:]
    if "--screen" not in a or "--fresh" not in a:
        sys.exit(__doc__)
    i, j = a.index("--screen"), a.index("--fresh")
    o = a.index("--out") if "--out" in a else len(a)
    scr = [x for x in a[i + 1:(j if j > i else o)] if not x.startswith("--")]
    fre = [x for x in a[j + 1:(i if i > j else o)] if not x.startswith("--")]
    r = run([load(p) for p in scr], [load(p) for p in fre])
    print(json.dumps(r["counts"], indent=1))
    for h, e in r["flags"].items():
        print(e["verdict"], "|", h, "|", "; ".join(f"{c}: {d['honoured with it']}/{d['honoured']}, controls {d['controls with it']}/{d['controls']}"
                                                       for c, d in e["cells"].items()))
    if "--out" in a:
        json.dump(r, open(a[o + 1], "w"), indent=1)
    sys.exit(1 if r["counts"].get(F.CANDIDATE) else 0)   # (a flaw candidate since 2026-12-30: lib/farrule.py attribute())
