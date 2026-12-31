#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""entrybase.py ENTRY [TABLE.json] [--record]: does this checkout have the entry (entry74, entry106) and the released table that belong
together? (#74, Kepler: one list, with the fingerprint of its table; scans refuse another one)

The entry's builder writes out/ENTRY_base.json: number and hash of the released switches it was built against, and of its own.
A scan of an entry calls check() first (or runs this script): SystemExit if either differs.  TABLE defaults to
out/strict_switches_goald.json; the entry's own switches are taken out of it, so a table built with the entry on fits too.

Such a table also lists switches the certifier accepts without the entry, but whose wires the router's graph has only with it
("opened").  They come into use with the entry, so they are named in the record and need the entry's checks.  --record: TABLE was
built with the entry on; whatever it has beyond the released table and the entry is recorded as opened (read the list!)."""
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


def record(entry: str, table, released, out: str = OUT) -> list:
    """Name the switches the entry opens, from a table built with it and the released one."""
    path = os.path.join(out, entry + "_base.json")
    base, table, released = json.load(open(path)), set(table), set(released)
    hops = set(json.load(open(os.path.join(out, entry + "_keys.json")))["heldout"])
    if digest(released) != base["table"] or released - table or hops - table:
        raise SystemExit(f"{entry}: not the recorded released table, or the table lacks released or entry switches")
    base["opened"] = sorted(h for h in table - released - hops if "->" in h)
    json.dump(base, open(path, "w"), indent=1)
    return base["opened"]


def check(entry: str, table=None, out: str = OUT) -> set:
    """The entry's switches and those it opens, if they and the table are the ones out/ENTRY_base.json names."""
    base = json.load(open(os.path.join(out, entry + "_base.json")))
    hops = set(json.load(open(os.path.join(out, entry + "_keys.json")))["heldout"])
    table = set(table if table is not None else json.load(open(os.path.join(out, "strict_switches_goald.json"))))
    opened, rest = set(base.get("opened", ())), table - hops
    if opened and opened <= rest:                        # all of them (entry on) or none (entry off)
        rest -= opened
    for what, have in (("entry", digest(hops)), ("table", digest(rest))):
        if have != base[what]:
            raise SystemExit(f"{entry}: another {what}: {have['switches']} switches {have['sha256'][:16]}, "
                             f"expected {base[what]['switches']} {base[what]['sha256'][:16]}")
    return hops | opened


if __name__ == "__main__":
    a = [x for x in sys.argv[1:] if x != "--record"]
    if "--record" in sys.argv:                           # ENTRY TABLE.json RELEASED.json --record
        print("\n".join(record(a[0], json.load(open(a[1])), json.load(open(a[2])))))
    n = check(a[0], json.load(open(a[1])) if len(a) > 1 else None)
    print(f"{a[0]}: {len(n)} switches to check (with those it opens), entry and table as recorded")
