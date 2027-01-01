#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""The certificate's note on switches without evidence at their own position (#56, #106): which statuses count, and that the count and names are right."""
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping")]
os.chdir(HERE)
import certify as C  # noqa: E402

ram, edge = ("measured in the corpus, held out; sweep, dual; not yet used in an identical design (goal D)",
             "measured in the corpus, held out; sweep, dual, rate, block, companion; not yet used in an identical design (goal D)")
hops = {("a", "1"): "rule", ("a", "2"): "solved for its class (corpus)", ("a", "3"): "measured for its class", ("a", "4"): "measured here",
        ("a", "5"): "measured directly (goal D)", ("a", "6"): ram, ("a", "7"): edge, ("b", "1"): "solved for its class (corpus)", ("b", "2"): "rule",
        ("b", "3"): ram, ("c", "1"): "not measured", ("c", "2"): "measured (pooled corner)"}
got = C.carried(hops, {"b->1", "b->3"}, {"b->2"})
src = open("flow/certify.py").read()
checks = {"named: rule, solved, class-measured and unused memory switches": got == ["a->1", "a->2", "a->3", "a->6", "c->2"],
          "the statuses are the certifier's own words": ram in src and '"measured in the corpus, held out; sweep, dual, rate, block, companion; not yet used in an identical "' in src,
          "the note counts all and names some": C.carried_note(got, 2).startswith("NOTE: 5 switches") and C.carried_note(got, 2).endswith("a->1, a->2 ... and 3 more"),
          "nothing to name": C.carried_note([]).startswith("evidence: every switch"),
          "#56's probes are read": len(C.own_probe()) > 5000}
for k, v in checks.items():
    print("ok:  " if v else "FAIL:", k)
print("PASS" if all(checks.values()) else "FAIL")
sys.exit(not all(checks.values()))
