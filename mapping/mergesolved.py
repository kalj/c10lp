#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Merge the machines' accepted solved tables (mapping/holdout.py on each) into out/measured_classsolve_accepted.json.

A key enters if any machine accepted it, unless two machines accepted different codes (then neither); each entry
records `accepted_by`.  Keys accepted by two machines have had two independent tests (different specimen sets); keys
accepted by one are provisional (external review, PR #1).
  mergesolved.py NAME=FILE [NAME=FILE ...]      e.g. coordinator=out/classsolve_accepted_coordinator.json
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main() -> int:
    tabs, reject = {}, {}
    args = sys.argv[1:]
    while "--reject" in args:                            # a mapping/wwcheck.py report: keys contradicted on Quartus's
        i = args.index("--reject")                       # own bitstreams are out (contradicted nowhere)
        r_ = json.load(open(os.path.join(HERE, args[i + 1])))
        # a wwcheck report ("fails") or a holdout report ("eval_failures": once the rate is taken, a key seen failing on
        # Quartus-routed data leaves the table; the quoted rate, measured before removal, is conservative for the rest)
        reject |= r_.get("fails", {}) | r_.get("eval_failures", {})
        del args[i:i + 2]
    for a in args:
        name, f = a.split("=", 1)
        tabs[name] = json.load(open(os.path.join(HERE, f)))
    keys = set().union(*tabs.values())
    merged, dropped, rejected = {}, 0, 0
    for k in sorted(keys):
        if k in reject:
            rejected += 1
            continue
        by = {n: t[k] for n, t in tabs.items() if k in t}
        codes = {json.dumps(sorted(map(tuple, e["code"]))) for e in by.values()}
        if len(codes) > 1:
            dropped += 1
            continue
        e = dict(next(iter(by.values())))
        e["accepted_by"] = sorted(by)
        e["heldout_uses_by"] = {n: by[n].get("heldout_uses") for n in sorted(by)}
        merged[k] = e
    json.dump(merged, open(os.path.join(HERE, "out", "measured_classsolve_accepted.json"), "w"), separators=(",", ":"))
    two = sum(1 for e in merged.values() if len(e["accepted_by"]) >= 2)
    print(f"merged {len(merged)} keys: {two} accepted by two or more machines, {len(merged) - two} by one (provisional); "
          f"{dropped} dropped (the machines' codes differ), {rejected} rejected (failed the whole-window check or an evaluation half)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
