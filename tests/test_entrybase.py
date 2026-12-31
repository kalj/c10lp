#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""mapping/entrybase.py: an entry with another released table, or another entry, is refused."""
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "mapping"))
import entrybase as E  # noqa: E402

ok = True


def check(what, cond):
    global ok
    ok &= bool(cond)
    print(("ok:   " if cond else "FAIL: ") + what)


table, hops = ["a->b", "b->c", "('osel', 1)"], ["c->d", "d->e"]
with tempfile.TemporaryDirectory() as td:
    def keys(h):
        json.dump({"_about": "", "keys": {}, "heldout": dict.fromkeys(h, {})}, open(td + "/entry9_keys.json", "w"))

    def fits(t):
        try:
            return E.check("entry9", t, td) == set(hops)
        except SystemExit:
            return False
    keys(hops)
    E.write("entry9", table, hops, td)
    check("the table it was built with fits, in any order", fits(table[::-1]))
    check("a table built with the entry on fits", fits(table + hops))
    check("a table with a switch missing is refused", not fits(table[1:]))
    check("a table with another switch is refused", not fits(table + ["x->y"]))
    keys(hops[:1])
    check("an entry with a switch missing is refused", not fits(table))
if os.path.exists(os.path.join(E.OUT, "entry74_base.json")):
    b = json.load(open(os.path.join(E.OUT, "entry74_base.json")))
    check("the committed edge entry is the recorded one", b["entry"] == E.digest(json.load(open(os.path.join(E.OUT, "entry74_keys.json")))["heldout"]))
print("PASS" if ok else "FAIL")
sys.exit(0 if ok else 1)
