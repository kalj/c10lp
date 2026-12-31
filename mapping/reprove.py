#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""reprove.py [--jobs J] [--res FILE] [--out DIR] [TOP ...]: the equivalence proof of finished builds once more, with today's flow/snetlist.py.

For every decompiled netlist DIR/decoded_TOP.v whose synthesised netlist DIR/TOP.json and accepted file DIR/ypnr_TOP.rbf are still
there (default: this checkout's out/, all of them).  Nothing is built or decoded again.  Exit 1 if one isn't proven; those are
listed.  Written when the proof got its base case (flow/eqproof.py, 2026-12-31)."""
import collections
import glob
import json
import os
import re
import sys
from concurrent.futures import ProcessPoolExecutor

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, "flow"), os.path.join(HERE, "lib")]


def one(job):
    import snetlist as S
    d, top = job
    try:
        # prove() reads out/TOP.json and the repository's models: a directory with links to both
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            for x in ("data", "yosys", "lib", "flow"):
                os.symlink(os.path.join(HERE, x), os.path.join(td, x))
            os.symlink(os.path.abspath(d), os.path.join(td, "out"))
            os.chdir(td)
            ok, how, p = S.prove(top, os.path.join("out", f"decoded_{top}.v"))
            if ok:                                       # and the synthesis against the source, where that is still there
                v = next((f for f in (os.path.join("out", f"{top}.v"), os.path.join(HERE, "examples", f"{top}.v")) if os.path.exists(f)), None)
                if v and "C10LP_M9K_ROM" not in open(os.path.join("out", f"{top}.json")).read():
                    s, _h, p = S.prove_source(v, top)
                    how += {True: "; source proven", None: "; source undecided", False: "; SOURCE DIFFERS"}[s]
                    ok = s is not False
            os.chdir(HERE)
        return top, bool(ok), how, "" if ok else (p.stderr.strip() or p.stdout.strip())[-300:]
    except Exception as e:                               # a build that can't be read is reported, not skipped
        os.chdir(HERE)
        return top, None, "error", repr(e)[-300:]


def main() -> int:
    a = sys.argv[1:]
    opt = {"--jobs": "8", "--res": "", "--out": os.path.join(HERE, "out")}
    for k in opt:
        if k in a:
            i = a.index(k)
            opt[k] = a[i + 1]
            del a[i:i + 2]
    d = opt["--out"]
    tops = a or sorted(re.match(r"decoded_(.*)\.v$", os.path.basename(f))[1] for f in glob.glob(os.path.join(d, "decoded_*.v")))
    have = [t for t in tops if all(os.path.exists(os.path.join(d, f)) for f in (f"{t}.json", f"ypnr_{t}.rbf"))]
    res = {}
    with ProcessPoolExecutor(int(opt["--jobs"])) as ex:
        for top, ok, how, err in ex.map(one, [(d, t) for t in have], chunksize=4):
            res[top] = {"proven": ok, "how": how, **({"error": err} if err else {})}
            if not ok:
                print(top, "NOT PROVEN" if ok is False else "ERROR", err.replace("\n", " ")[-200:], flush=True)
    if opt["--res"]:
        json.dump(res, open(opt["--res"], "w"), indent=0, sort_keys=True)
    bad = [t for t, r in res.items() if not r["proven"]]
    print(f"{len(tops)} decompiled netlists, {len(have)} with everything needed, {len(have) - len(bad)} proven, {len(bad)} not")
    print(dict(collections.Counter(re.sub(r"^\d+ ROMs.*depth", "ROMs, depth", r["how"])[-78:] for r in res.values() if r["proven"])))
    return 1 if bad or not have else 0


if __name__ == "__main__":
    sys.exit(main())
