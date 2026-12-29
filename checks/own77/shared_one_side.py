#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""#77, Tycho's request of 2026-12-29: the bits claimed from two destinations where exactly one destination has a
certified PIP on the bit (own_static.py's S1 note), listed by the certified side's tier.  Reads the exported table
only (export_bits.py), with the tier column (the status with the holds lifted).

  shared_one_side.py TABLE.jsonl.gz OUT.json
"""
import collections
import gzip
import json
import re
import sys

K = lambda w: re.sub(r"_X\d+_Y\d+_N\d+_I\d+$", "", w)


def main() -> int:
    own = collections.defaultdict(list)
    with gzip.open(sys.argv[1], "rt") as f:
        for line in f:
            e = json.loads(line)
            if e.get("bits"):
                c = not e["status"].startswith("not")
                for b in e["bits"]:
                    own[tuple(b)].append((e["pip"], c, e["status"] if c else e["tier"]))
    rows = []
    by_tier, by_kind, by_other = collections.Counter(), collections.Counter(), collections.Counter()
    for bit, lst in sorted(own.items()):
        cd = {p.split("->")[1] for p, c, _ in lst if c}
        dests = {p.split("->")[1] for p, _, _ in lst}
        if len(dests) < 2 or len(cd) != 1:
            continue
        cert = [(p, t) for p, c, t in lst if c]
        other = [(p, t) for p, c, t in lst if not c and p.split("->")[1] not in cd]
        tiers = sorted({re.sub(r" \(.*", "", t) for _, t in cert})
        by_tier[" + ".join(tiers)] += 1
        for p, _ in cert[:1]:
            by_kind[f"{K(p.split('->')[0])} -> {K(p.split('->')[1])}"] += 1
        for t in sorted({t[:60] for _, t in other}):
            by_other[t] += 1
        rows.append({"bit": list(bit), "certified": [{"pip": p, "tier": t} for p, t in cert],
                     "other claimants": [{"pip": p, "status": t} for p, t in other]})
    out = {"_what": "bits claimed from two destinations with exactly one certified side (own_static S1 note)",
           "bits": len(rows), "by tier of the certified side": dict(by_tier.most_common()),
           "by kind of the certified PIP": dict(by_kind.most_common()),
           "by status of the other claimants": dict(by_other.most_common()), "rows": rows}
    json.dump(out, open(sys.argv[2], "w"), indent=0)
    for k in ("bits", "by tier of the certified side", "by kind of the certified PIP", "by status of the other claimants"):
        print(k, out[k])
    return 0


if __name__ == "__main__":
    sys.exit(main())
