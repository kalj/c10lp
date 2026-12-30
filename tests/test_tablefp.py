#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Issue #15: every tracked table that the readers of a guarded artifact name is in lib/tablefp.TABLES (or covered by
its rules: the localfb oracles, the accepted solved table with C10LP_GOALD=1), so a changed table makes the chip
database or decoder cache stale.

  python3 tests/test_tablefp.py        (exit 0 on pass)
"""
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "lib"))
import tablefp  # noqa: E402

READERS = ("flow/certify.py", "flow/sdecode.py", "flow/asm.py", "flow/router.py", "nextpnr/c10lp_arch_gen.py",
           "lib/switchmodel.py", "lib/routegraph.py", "lib/routemap.py", "lib/lutpos.py", "mapping/basegen.py")
COVERED = {"measured_classsolve_accepted.json", "measured_classsolve_accepted_pooled.json", "measured_goald_direct.json",
           "goald_exists.json", "assoc_hold.json", "mux_outliers.json", "overclaim_fix.json", "superseded_goald.json",
           "longcodes_goald.json", "longcodes_goald_keys.json",   # in the fingerprint when C10LP_GOALD=1 (these two: and C10LP_GOALD_LONG=1)
           "entry71_codes.json", "entry71_keys.json",             # #71: in the fingerprint when C10LP_ENTRY71=1 (default in goal D since 2026-12-23)
           "entry78_codes.json", "entry78_keys.json",             # #78: likewise (C10LP_ENTRY78, default in goal D since 2026-12-26)
           "entry71_candidates.json",   # #69 Part B: read only by sdecode's ownership mode (C10LP_OWN=1), a cache never used for strict
           "exists_hops.json.gz",        # #77: exact hops routed or honoured (existence per hop, 30 Dec)
           "corpus_swept.json",          # #102 / #77: corpus sweep passes (Karl 2026-12-29)
           "carry_links.json",          # F1 (#98): in the fingerprint unless C10LP_CARRY=0 (the only setting arch_gen reads it in)
           "position_confirmed.json"}   # #102: in the fingerprint when C10LP_GOALD=1 (only certify reads it, in goal D)


def main() -> int:
    tracked = {f.split("/")[-1] for f in subprocess.run(["git", "ls-files", "out/"], cwd=HERE, capture_output=True,
                                                         text=True).stdout.split()}
    named = {}
    for f in READERS:
        p = os.path.join(HERE, f)
        if os.path.exists(p):
            for n in re.findall(r'"([a-zA-Z0-9_]+\.(?:json|rbf))"', open(p).read()):
                if n in tracked:
                    named.setdefault(n, set()).add(f)
    missing = sorted(n for n in named if n not in tablefp.TABLES and n not in COVERED and not n.startswith("localfb_oracle"))
    ok = not missing
    print(f"{len(named)} tracked tables named by the readers; not fingerprinted: {missing} -> {'PASS' if ok else 'FAIL'}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
