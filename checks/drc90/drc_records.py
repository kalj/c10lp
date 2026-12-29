#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""The routing rules of drc.py (E1 two-drivers, E2 floating-source, E3 driven-driver) over the committed validation
records (#90).  A record lists, per design, the PIPs its routing used ("switches": "u->v"), not its LE features, so
only the routing rules apply here; the LE rules need the design's FASM (run drc.py where the files are).

  drc_records.py [out/strictval*.json ...]     default: every out/strictval*.json
  --seed   also run the control: each design with one PIP's driver swapped must be flagged
"""
import collections
import glob
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import drc  # noqa: E402

ROOT = os.path.join(HERE, "..", "..")


def fasm_of(sw):
    out = []
    for h in sw:
        p = re.split(r"\s*->\s*", h)
        if len(p) == 2:
            out.append(f"{p[1]}.{p[0]}")
    return "\n".join(out)


def main() -> int:
    seed = "--seed" in sys.argv
    files = [a for a in sys.argv[1:] if a != "--seed"] or sorted(glob.glob(os.path.join(ROOT, "out", "strictval*.json")))
    tot = collections.Counter()
    found = []
    for f in files:
        try:
            d = json.load(open(f))
        except (ValueError, OSError):
            tot["unreadable files"] += 1
            continue
        for name, e in d.items():
            if not (isinstance(e, dict) and e.get("switches")):
                continue
            tot["designs with a PIP list"] += 1
            tot["certified"] += bool(e.get("certified"))
            tot["PIPs"] += len(e["switches"])
            t = fasm_of(e["switches"])
            fs = [x for x in drc.check(t) if x["rule"][:2] in ("E1", "E2", "E3", "E8")]
            if fs:
                tot["designs with findings"] += 1
                tot["certified designs with findings"] += bool(e.get("certified"))
                for x in fs:
                    tot[x["rule"]] += 1
                found.append({"file": os.path.basename(f), "design": name, "certified": bool(e.get("certified")),
                              "identical": e.get("identical"), "findings": fs[:5]})
            if seed and not fs:
                ls = t.splitlines()
                # control: give one routed wire a second driver
                d0 = next((l.split(".")[0] for l in ls if l.startswith(("R4_", "C4_"))), None)
                if d0:
                    tot["seeded"] += 1
                    bad = drc.check(t + f"\n{d0}.LE_BUFFER_X1_Y1_N0_I0\n")
                    tot["seeded caught"] += any(x["rule"].startswith("E1") for x in bad)
    for k, v in sorted(tot.items()):
        print(f"{k}: {v}")
    json.dump(found, open(os.path.join(HERE, "records_findings.json"), "w"), indent=1)
    print(f"findings written to checks/drc90/records_findings.json ({len(found)} designs)")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
