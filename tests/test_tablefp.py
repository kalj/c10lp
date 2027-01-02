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
           "entry74_codes.json", "entry74_keys.json", "entry74_seen.json",     # #74: likewise (C10LP_ENTRY74, default in goal D since 2026-12-31)
           "m9k_strict.json", "entry106_seen.json",           # #106: in the fingerprint when C10LP_ENTRY106=1 (nothing reads it otherwise)
           "m9kram_strict.json", "entry106ram_seen.json", "m9kram_we_routes.json",     # #106: in the fingerprint when C10LP_RAM106=1 (the same)
           "position_confirmed.json"}   # #102: in the fingerprint when C10LP_GOALD=1 (only certify reads it, in goal D)


# Settings the readers consult that need not be in the fingerprint, each with the reason
NOT_IN_KEY = {
    "C10LP_DEV_UNCERTIFIED": "certify stops when it is set", "C10LP_FUZZ_TARGET_EDGES": "certify stops when it is set",
    "C10LP_OWN": "a cache file of its own", "C10LP_OWN_SOLVED": "read with C10LP_OWN only",
    "C10LP_WALK_INCR": "how the walk is computed, not its result", "C10LP_DB_JOBS": "number of processes",
    "C10LP_CS_LONG": "solver only", "C10LP_CS_LONG_ONLY": "solver only", "C10LP_FEWPOS": "solver only",
    "C10LP_FUZZ": "solver only", "C10LP_FUZZ_EXTRA": "solver only", "C10LP_INDEX": "solver only",
    "C10LP_SIBLING_WINDOW": "solver only", "C10LP_SOLVE_SOURCE": "solver only"}
SETTING_READERS = READERS + ("lib/stwalk.py", "lib/rim.py", "mapping/classsolve.py", "mapping/muxanalyse.py")


def settings_covered() -> bool:
    """Every C10LP_* setting the readers consult changes tablefp.settings() when set, or is in NOT_IN_KEY (Kepler on
    #107: a walk made with C10LP_GUARD_ALL=0 was stored under the default's key)."""
    named = {}
    for f in SETTING_READERS:
        # any quoted name, not only a direct environ read: the entries' flags sit in a tuple (switchmodel.entries())
        for n in re.findall(r"""["'](C10LP_[A-Z0-9_]+)["']""", open(os.path.join(HERE, f)).read()):
            named.setdefault(n, set()).add(f)
    base = {"C10LP_GOALD": "1"}
    in_key = {n for n in named if any(tablefp.settings({**base, n: v}) != tablefp.settings(base) for v in ("0", "1"))}
    missing = sorted(set(named) - in_key - set(NOT_IN_KEY))
    both = sorted(in_key & set(NOT_IN_KEY))
    ok = not missing and not both and {"C10LP_GUARD_ALL", "C10LP_KEY_ROWPOOL", "C10LP_RIM_RULE"} <= in_key
    print(f"{len(named)} settings read by them, {len(in_key)} in the fingerprint; neither there nor exempt: {missing}; "
          f"exempt but there: {both} -> {'PASS' if ok else 'FAIL'}")
    return ok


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
    ok = settings_covered() and ok
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
