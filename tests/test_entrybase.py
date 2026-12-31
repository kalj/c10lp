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

    def fits(t):                                          # True if check() accepts it
        try:
            return set(hops) <= E.check("entry9", t, td)
        except SystemExit:
            return False
    keys(hops)
    E.write("entry9", table, hops, td)
    check("the table it was built with fits, in any order", fits(table[::-1]))
    check("a table built with the entry on fits", fits(table + hops))
    check("a table with a switch missing is refused", not fits(table[1:]))
    check("a table built with the entry on but lacking one of its switches is refused", not fits(table + hops[:1]))
    check("a table with another switch is refused", not fits(table + ["x->y"]))
    E.record("entry9", table + hops + ["o->p", "p->q"], table, td)
    fits_all = lambda t: set(E.check("entry9", t, td)) == {*hops, "o->p", "p->q"}  # noqa: E731
    check("switches the entry opens: named, and part of what must be checked", fits_all(table + hops + ["o->p", "p->q"]))
    check("... the released table alone still fits", fits_all(table))
    check("... a table with only one of them is refused", not fits(table + hops + ["o->p"]))
    check("... a table with yet another switch is refused", not fits(table + hops + ["o->p", "p->q", "x->y"]))
    many = [f"u{i}->v{i}" for i in range(20)]
    keys(many)
    json.dump(dict.fromkeys(many[:15], []), open(td + "/entry9_codes.json", "w"))
    E.write("entry9", table, many, td)
    check("--usable takes out exactly the switches the table lacks", E.usable("entry9", table + many[1:], td) == many[:1]
          and set(json.load(open(td + "/entry9_keys.json"))["heldout"]) == set(many[1:])
          and set(json.load(open(td + "/entry9_codes.json"))) == set(many[1:15]) and E.check("entry9", table + many[1:], td) == set(many[1:]))
    try:
        E.usable("entry9", table, td)
        check("... and refuses a table built without the entry", False)
    except SystemExit:
        check("... and refuses a table built without the entry", True)
    E.write("entry9", table, hops, td)
    keys(hops[:1])
    check("an entry with a switch missing is refused", not fits(table))
if os.path.exists(os.path.join(E.OUT, "entry74_base.json")):
    b = json.load(open(os.path.join(E.OUT, "entry74_base.json")))
    check("the committed edge entry is the recorded one", b["entry"] == E.digest(json.load(open(os.path.join(E.OUT, "entry74_keys.json")))["heldout"]))
print("PASS" if ok else "FAIL")
sys.exit(0 if ok else 1)
