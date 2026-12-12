#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Issue #23: the shared walk (lib/stwalk.py) gives what tile_pips gives, in both variants, and a cache written under
another key is not used.
  python3 tests/test_stwalk.py        (exit 0 on pass)
"""
import json
import os
import pickle
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping", "nextpnr")]
import stwalk  # noqa: E402


def main() -> int:
    import c10lp_arch_gen as A
    import certify
    import router
    import switchmodel as S
    m = S.Model()
    dw = json.load(open(os.path.join(HERE, "out", "limux_dw.json")))
    nb = router.seen_neighbour_pairs()
    xy = (6, 10)
    ok = True
    for strict in (False, True):
        direct = A.tile_pips(m, dw, nb, *xy, st=certify.Strict(m) if strict else None)
        cached = stwalk.fill([xy], strict, jobs=1)[xy]
        same = direct == cached
        ok &= same
        print(f"{'strict' if strict else 'all'}: {len(direct)} pips, cached walk identical: {same}")
    # a file under another key is ignored
    p = stwalk._path(False)
    keep = open(p, "rb").read()
    try:
        pickle.dump({"key": "other", "tiles": {xy: [("X", "Y")]}}, open(p, "wb"))
        stwalk._mem.clear()
        fresh = stwalk.tile(*xy) != [("X", "Y")]
    finally:
        open(p, "wb").write(keep)
        stwalk._mem.clear()
        stwalk._dirty.clear()
    ok &= fresh
    print(f"a cache under another key ignored: {fresh} -> {'PASS' if ok else 'FAIL'}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
