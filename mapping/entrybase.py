#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""entrybase.py ENTRY [TABLE.json]: does this checkout have the entry (entry74, entry106) and the released table that belong
together? (#74, Kepler: one list, with the fingerprint of its table; scans refuse another one)

The entry's builder writes out/ENTRY_base.json: number and hash of the released switches it was built against, and of its own.
A scan of an entry calls check() first (or runs this script): SystemExit if either differs.  TABLE defaults to
out/strict_switches_goald.json; the entry's own switches are taken out of it, so a table built with the entry on fits too."""
import hashlib
import json
import os
import sys

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "out")


def digest(hops) -> dict:
    h = sorted(x for x in hops if "->" in x)
    return {"switches": len(h), "sha256": hashlib.sha256("\n".join(h).encode()).hexdigest()}


def write(entry: str, table, hops, out: str = OUT) -> None:
    json.dump({"table": digest(set(table) - set(hops)), "entry": digest(hops)}, open(os.path.join(out, entry + "_base.json"), "w"), indent=1)


def check(entry: str, table=None, out: str = OUT) -> set:
    """The entry's switches, if they and the table are the ones out/ENTRY_base.json names."""
    base = json.load(open(os.path.join(out, entry + "_base.json")))
    hops = set(json.load(open(os.path.join(out, entry + "_keys.json")))["heldout"])
    table = set(table if table is not None else json.load(open(os.path.join(out, "strict_switches_goald.json"))))
    for what, have in (("entry", digest(hops)), ("table", digest(table - hops))):
        if have != base[what]:
            raise SystemExit(f"{entry}: another {what}: {have['switches']} switches {have['sha256'][:16]}, "
                             f"expected {base[what]['switches']} {base[what]['sha256'][:16]}")
    return hops


if __name__ == "__main__":
    n = check(sys.argv[1], json.load(open(sys.argv[2])) if len(sys.argv) > 2 else None)
    print(f"{sys.argv[1]}: {len(n)} switches, entry and table as recorded")
