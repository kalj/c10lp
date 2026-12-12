#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Issue #28: the one-cell solved codes.  (a) The alias test: two keys into one mux (same v kind, index, class) with
the same single cell can't both be right; count them in the merged table (and in each machine's solved table).
(b) The direct evidence: the one-cell keys among the directly measured random sample (mapping/tiersample.py,
out/tiersample_r3098.json): how many were measured and how many were found wrong, with the 95% upper bound.

  onecell.py                        -> out/onecell.json
"""
import collections
import json
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, "mapping")]
OUT = os.path.join(HERE, "out")


def alias(table: dict) -> dict:
    fam = collections.defaultdict(lambda: collections.defaultdict(list))
    one = 0
    for k, e in table.items():
        if len(e["code"]) == 1:
            one += 1
            f = k.split("|")
            fam[(f[4], f[5], f[6])][tuple(e["code"][0])].append(k)
    pairs = [ks for d in fam.values() for ks in d.values() if len(ks) > 1]
    return {"keys": len(table), "one-cell keys": one, "groups of one-cell keys sharing their cell in one mux": len(pairs),
            "examples": pairs[:5]}


def main() -> int:
    import tiersample as T
    res = {"merged table": alias(json.load(open(os.path.join(OUT, "measured_classsolve_accepted.json"))))}
    for name, f in (("coordinator solved", "measured_classsolve.json"), ("worker solved", "classsolve_worker.json")):
        p = os.path.join(OUT, f)
        if os.path.exists(p):
            res[name] = alias(json.load(open(p)))
    s = json.load(open(os.path.join(OUT, "tiersample_r3098.json")))
    one = {k: e for k, e in s.items() if len(e["code"]) == 1}
    meas = [e for e in one.values() if e["verdict"] in ("confirmed", "code cell not set", "possible extra cell")]
    wrong = sum(1 for e in meas if e["verdict"] == "code cell not set")
    extra = sum(1 for e in meas if e["verdict"] == "possible extra cell")
    res["tier sample, one-cell keys"] = {"sampled": len(one), "measured": len(meas), "code cell not set": wrong,
                                         "possible extra cell": extra,
                                         "95% upper bound on the share wrong (counting both)": T.upper95(wrong + extra, len(meas))}
    json.dump(res, open(os.path.join(OUT, "onecell.json"), "w"), indent=1)
    print(json.dumps(res, indent=1)[:1500])
    return 0


if __name__ == "__main__":
    sys.exit(main())
