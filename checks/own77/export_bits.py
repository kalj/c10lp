#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Export the feature-bit table under test (#77): one line per PIP Quartus is seen to use, with the bits the switch
model gives it and its certification status.  This file is the ONLY place checks/own77 touches the main flow: it
calls the model's public interface (switchmodel.Model.bits, certify.Strict.status) and writes plain data.  The
checker (own_static.py) reads that data and imports nothing from the main flow.

  C10LP_GOALD=1 python3 checks/own77/export_bits.py OUT.jsonl.gz
  line: {"pip": "u->v", "bits": [[frame, index, plane], ...], "status": "...", "tier": "..."}   (tier: status with
  the holds lifted, i.e. what the PIP was or would be certified under)
"""
import gzip
import json
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping")]
os.environ.setdefault("C10LP_GOALD", "1")
import certify  # noqa: E402
import switchmodel as S  # noqa: E402

m = S.Model()
st = certify.Strict(m)
free = certify.Strict(m)
free.assoc_held = set()
free.class_held = set()
VAL = certify.Strict.validated()          # identical-build evidence: own_design's calibration set
n = 0
with gzip.open(sys.argv[1], "wt") as f:
    for h in sorted(x if isinstance(x, str) else "->".join(x) for x in st.observed()):
        u, v = h.split("->")
        try:
            b = m.bits(u, v)
        except Exception as e:                                    # noqa: BLE001  (the export must not stop on one PIP)
            b = None
        f.write(json.dumps({"pip": h, "bits": sorted(map(list, b)) if b else None, "status": st.status(u, v),
                            "tier": free._status(u, v), "validated": h in VAL}) + "\n")
        n += 1
print(n, "PIPs exported")
