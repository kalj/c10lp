#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""#106: a RAM block read back (flow/m9kdecode.py, C10LP_RAM106=1, in development).  A block written on the empty design with the measured pin
codes decodes to its contents, mode and 28 lines; every cell of it flipped, another RAM mode, a missing row clock, two pins on one line and a
cell of a code nothing uses are each noticed; with the switch off the same bits are refused as a ROM."""
import json
import os
import random
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping")]
os.environ.update(C10LP_GOALD="1", C10LP_ENTRY106="1", C10LP_RAM106="1", C10LP_RAM_TRIAL="1")
import m9kblock as B  # noqa: E402
import m9kdecode as D  # noqa: E402

ok, base = True, open(os.path.join(HERE, "out", "lo_quartus_0000.rbf"), "rb").read()


def check(name, cond, info=""):
    global ok
    ok &= bool(cond)
    print(("ok:   " if cond else "FAIL: ") + name + ("" if cond else f"  {info}"))


def write(on, off=(), buf=base):
    b = bytearray(buf)
    for cells, v in ((on, 1), (off, 0)):
        for f, p, pl in cells:
            at = B.HDR + f * B.FB + p
            b[at] = b[at] | 1 << pl if v else b[at] & ~(1 << pl)
    return bytes(b)


T = json.load(open(os.path.join(HERE, "out", "m9kram_ports.json")))
rnd = random.Random(1063)
for site, rc in (("X25_Y10", (21, 10)), ("X13_Y15", (13, 15))):
    D.SITES = [site]
    words = [rnd.randrange(512) for _ in range(512)]
    own = {}

    def place(pin, tried):
        for ln in rnd.sample(sorted(T["ports"][pin]), len(T["ports"][pin])):
            if ln not in tried:
                tried.add(ln)
                if ln not in own or place(own[ln], tried):
                    own[ln] = pin
                    return True
        return False
    assert all(place(p, set()) for p in T["ports"])
    pins = {p: int(ln) for ln, p in own.items()}

    def code(at):
        return {B.cell(site, tuple(o)) for p, ln in at.items() for o in T["ports"][p][str(ln)]} | {B.cell(site, tuple(o)) for o in T["write enable"]}

    def block(mode="dual old", at=pins):
        on, off = B.block_cells(site, (9, 512), words, "BUF", mode)
        return on | code(at) | {D.clock_cell(site)}, off - code(at)

    def decode(rbf, rows=None):
        return D.decode(rbf, set(), {rc} if rows is None else rows, {}, {"sites": [], "ports": {}})
    on, off = block()
    good = write(on, off)
    r = decode(good)
    check(f"{site}: contents and 28 lines, no problem", not r["problems"] and r["blocks"].get(site) == {"kind": "ram", "words": words, "pins": pins, "trial": True}, r["problems"][:3])
    os.environ["C10LP_RAM_TRIAL"] = "0"
    check(f"{site}: without an identical design at the position, refused", any("no certified RAM identical" in p for p in decode(good)["problems"]))
    os.environ["C10LP_RAM_TRIAL"] = "1"
    check(f"{site}: every cell written is accounted for", r["set"] == on and off <= r["clear"], (sorted(r["set"] ^ on)[:3], sorted(off - r["clear"])[:3]))
    array = {B.m9kpatch.cell(site, a, b, (9, 512)) for a in range(512) for b in range(9)}
    missed, cells = [], sorted((on | off) - array) + rnd.sample(sorted(array), 40)
    for c in cells:
        z = decode(write((), {c}, good) if B.is_set(good, c) else write({c}, (), good))
        if not z["problems"] and (z["blocks"].get(site) or {}).get("words") == words:
            missed.append(c)
    check(f"{site}: each of {len(cells)} cells flipped is noticed", not missed, missed[:4])
    for mode in ("single old", "single new", "dual any"):
        check(f"{site}: mode {mode} refused", decode(write(*block(mode)))["problems"])
    check(f"{site}: no row clock refused", decode(good, set())["problems"])
    a, b = next((p, q) for p in T["ports"] for q in T["ports"] if p < q and str(pins[p]) in T["ports"][q])
    check(f"{site}: {a} and {b} on one line refused", decode(write(*block(at={**pins, b: pins[a]})))["problems"])
    spare = next(ln for ln in T["ports"]["D3"] if int(ln) != pins["D3"])
    check(f"{site}: a second line on one pin refused", decode(write({B.cell(site, tuple(o)) for o in T["ports"]["D3"][spare]}, (), good))["problems"])
    os.environ["C10LP_RAM106"] = "0"
    check(f"{site}: with RAM off, refused", decode(good)["problems"])
    os.environ["C10LP_RAM106"] = "1"
print("PASS" if ok else "FAIL")
sys.exit(0 if ok else 1)
