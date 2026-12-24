#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""#71 entry, Kepler's condition 4: aimed probes through every newly entered class key, with the entry flag on,
compared with Quartus end to end.  Per key, one probe position per position class the key has (interior, die edge, next
to the LAB grid's hole, next to a memory / multiplier column): #72 showed that an interior code can be wrong where the
wire set differs, so a key is not probed in the interior only when it has positions elsewhere.

  entryprobe.py [KEYS.json]   (default out/entry71_keys.json: {"keys": {key: {"die_positions_routed": [[x, y], ...]}}}
                               and out/entry71_codes.json for the switches)
      -> out/entry71_probes.json: a list of switches "u->v" for tiersample.py --at, and a summary by class
  entryprobe.py KEYS.json --avoid FILE   (re-probe: another position for each listed switch, out/entry71_reprobe2_<class>.json)
"""
from __future__ import annotations

import collections
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping")]
OUT = os.path.join(HERE, "out")


def main() -> int:
    import basegen as B
    import classsolve as CS
    import muxanalyse as MA
    from indegree import pclass
    anc = {(x, y): (f0, l0) for (x, y), f0, l0 in B.labs()}
    nm = sys.argv[sys.argv.index("--name") + 1] if "--name" in sys.argv else "entry71"     # #78: --name entry78
    codes = json.load(open(os.path.join(OUT, f"{nm}_codes.json")))
    keys = json.load(open(sys.argv[1] if len(sys.argv) > 1 and not sys.argv[1].startswith("--") else os.path.join(OUT, f"{nm}_keys.json")))["keys"]
    by_key = collections.defaultdict(lambda: collections.defaultdict(list))
    N = re.compile(r"_X(\d+)_Y(\d+)_")
    for h in codes:
        if h.startswith("_"):
            continue
        u, v = h.split("->")
        k = CS.key_of(u, v, anc, MA)
        ks = "|".join(map(str, k)) if k else None
        if ks not in keys:
            continue
        m = N.search(v + "_")
        by_key[ks][pclass(int(m[1]), int(m[2]))].append(h)
    if "--avoid" in sys.argv:
        # #71 re-probe: switches where a probe found no path ("not measured"): for each, the next position of the same
        # key in the same class instead (None where the class has no other position); written per class to
        # out/entry71_reprobe2_<class>.json
        avoid = set(json.load(open(sys.argv[sys.argv.index("--avoid") + 1])))
        alt, none_ = collections.defaultdict(list), collections.Counter()
        for ks, cls in sorted(by_key.items()):
            for cl, hs in sorted(cls.items()):
                hs = sorted(hs)
                if hs[len(hs) // 2] not in avoid:
                    continue
                rest = [h for h in hs if h not in avoid]
                if rest:
                    alt[cl.split()[0]].append(rest[len(rest) // 2])
                else:
                    none_[cl.split()[0]] += 1
        for cl, hs in alt.items():
            json.dump(sorted(hs), open(os.path.join(OUT, f"{nm}_reprobe2_{cl}.json"), "w"), indent=0)
        print(f"other positions: { {c: len(h) for c, h in alt.items()} }; no other position in the class: {dict(none_)}")
        return 0
    probes, per = [], collections.Counter()
    for ks, cls in sorted(by_key.items()):
        for cl, hs in sorted(cls.items()):
            probes.append(sorted(hs)[len(hs) // 2])       # a deterministic, middle-of-the-list position per class
            per[cl] += 1
    # tiersample --at measures one position per key per run: one file per position class, each run separately
    files = collections.defaultdict(list)
    for ks, cls in sorted(by_key.items()):
        for cl, hs in sorted(cls.items()):
            files[cl.split()[0]].append(sorted(hs)[len(hs) // 2])
    for cl, hs in files.items():
        json.dump(sorted(hs), open(os.path.join(OUT, f"{nm}_probes_{cl}.json"), "w"), indent=0)
    print(f"{len(by_key)} keys, {len(probes)} probe positions: {dict(per)} -> out/{nm}_probes_<class>.json "
          f"({', '.join(sorted(files))}): one tiersample --at run per file, C10LP_ENTRY71=1")
    return 0


if __name__ == "__main__":
    sys.exit(main())
