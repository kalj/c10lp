#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Is this checkout's setup what its tables say?  Run first by `make test`, and by `make strict-db` for the nextpnr binary (retro, 1 Jan 2027: stale caches
showed up as test failures, and a patched nextpnr was silently replaced).

    precheck.py            the decoder's switch cache and the strict chip database match the tables, the installed database is the one built
                           from them, and the nextpnr in build/ and build-strict/ is the recorded one
    precheck.py --binary   only NEXTPNR_DIR/build/nextpnr-himbaechel: recorded in NEXTPNR_DIR/binary.sha256 the first time; another one stops
                           the build until NEW_BINARY=1 records it
"""
import hashlib
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "lib"))


def sha(path: str) -> str:
    with open(path, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def binary(npnr: str, new: bool = False, record: bool = True) -> str | None:
    """What is wrong with build/'s nextpnr, or None."""
    b, rec = os.path.join(npnr, "build", "nextpnr-himbaechel"), os.path.join(npnr, "binary.sha256")
    if not os.path.exists(b):
        return f"no nextpnr at {b}"
    have = sha(b)
    if os.path.exists(rec) and not new:
        want = open(rec).read().split()[0]
        return None if want == have else (f"{b} is {have[:16]}, not the recorded {want[:16]} ({rec}): restore it, or run `NEW_BINARY=1 make strict-db` "
                                          f"if the change is meant")
    if record:
        open(rec, "w").write(have + "\n")
        print(f"nextpnr binary {have[:16]} recorded in {rec}")
    return None


def problems(npnr: str) -> list:
    import tablefp
    goald = tablefp.goald()
    out = []
    for path, how, env in ((os.path.join(HERE, "out", "strict_switches_goald.json" if goald else "strict_switches.json"), "python3 flow/sdecode.py build", None),
                           (os.path.join(HERE, "out", "chipdb-strict.bba"), "make strict-db", {**os.environ, "C10LP_STRICT": "1"})):
        try:
            tablefp.require(path, how, **({"env": env} if env else {}))
        except SystemExit as e:
            out.append(str(e))
    wrong = binary(npnr, record=False)
    if wrong:
        out.append(wrong)
    a, b = (os.path.join(npnr, d, "nextpnr-himbaechel") for d in ("build", "build-strict"))
    if os.path.exists(a) and not (os.path.exists(b) and sha(a) == sha(b)):
        out.append(f"{b} is missing or differs from build/'s: make strict-db")
    db, src = os.path.join(npnr, "build-strict/share/himbaechel/c10lp/chipdb-10CL016.bin"), os.path.join(HERE, "out", "chipdb-strict.bba")
    if not os.path.exists(db) or os.path.exists(src) and os.path.getmtime(db) < os.path.getmtime(src):
        out.append(f"{db} is missing or older than out/chipdb-strict.bba: make strict-db")
    return out


def main() -> int:
    npnr = os.environ.get("NEXTPNR_DIR") or os.path.join(HERE, "..", "nextpnr")
    bad = [binary(npnr, os.environ.get("NEW_BINARY") == "1")] if "--binary" in sys.argv else problems(npnr)
    bad = [x for x in bad if x]
    for x in bad:
        print("SETUP:", x)
    if not bad and "--binary" not in sys.argv:
        print("setup: caches, chip database and nextpnr match")
    return bool(bad)


if __name__ == "__main__":
    sys.exit(main())
