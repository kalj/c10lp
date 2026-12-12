#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Which switches and class keys the validation record has exercised (issue #5).

Every certified, Quartus-identical validation design (out/strictval_<batch>.json, `identical` true) whose file is still
on this machine (out/sv/<batch>/ypnr_<design>.rbf) is decoded with the strict decoder; each decoded switch is counted
with what certifies it today (certify.Strict.status), its goal-C class key and its goal-D solved key.  Batches run on
the worker keep their files there and are listed as missing.

  valswitches.py                 -> out/validated_switches.json and a summary
"""
from __future__ import annotations

import collections
import glob
import json
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping")]
OUT = os.path.join(HERE, "out")


def main() -> int:
    import certify
    import classsolve as CS
    import muxanalyse as MA
    import sdecode
    import switchmodel as S
    st = certify.Strict(S.Model())
    dec = sdecode.Decoder()
    sw, ck, dk, status = collections.Counter(), collections.Counter(), collections.Counter(), collections.Counter()
    designs, missing, incomplete = [], collections.Counter(), []
    for f in sorted(glob.glob(os.path.join(OUT, "strictval_*.json"))):
        batch = os.path.basename(f)[len("strictval_"):-len(".json")]
        for name, rec in json.load(open(f)).items():
            if not (rec.get("certified") and rec.get("identical")):
                continue
            rbf = os.path.join(OUT, "sv", batch, f"ypnr_{name}.rbf")
            if not os.path.exists(rbf):
                missing[batch] += 1
                continue
            r = dec.decode(open(rbf, "rb").read())
            if r.get("unknown") or r.get("ambiguous"):
                incomplete.append(f"{batch}/{name}")   # decoded with today's tables; counted with what decodes
            designs.append(f"{batch}/{name}")
            for u, v in r["switches"]:
                if not (isinstance(u, str) and isinstance(v, str)):
                    continue
                h = f"{u}->{v}"
                sw[h] += 1
                status[st.status(u, v)] += 1
                c = st.class_key(u, v)[0]
                if c:
                    ck[c] += 1
                d = CS.key_of(u, v, st.anc, MA)
                if d:
                    dk["|".join(map(str, d))] += 1
    json.dump({"designs": designs, "missing (files on the worker)": dict(missing), "decoded incompletely": incomplete,
               "switches": dict(sw), "class keys": dict(ck), "solved keys": dict(dk), "uses by status": dict(status)},
              open(os.path.join(OUT, "validated_switches.json"), "w"), indent=0, sort_keys=True)
    acc = json.load(open(os.path.join(OUT, "measured_classsolve_accepted.json")))
    print(f"{len(designs)} validated designs decoded ({sum(missing.values())} with files on the worker, "
          f"{len(incomplete)} decoded incompletely with today's tables)")
    print(f"distinct switches used {len(sw)}; goal-C class keys {len(ck)}; goal-D solved keys {len(dk)} "
          f"(of which accepted today: {sum(1 for k in dk if k in acc)} of {len(acc)})")
    print(f"uses by status: {dict(status.most_common())}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
