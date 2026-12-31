#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""#106: flow/m9kdecode.py, a ROM block read back for the certificate.  A block written on the empty design (made-up port codes,
nothing from the entry's tables needed) decodes to its contents and lines; every cell of it flipped, a missing row clock, a
missing or doubled address line, another layout or clock are each noticed."""
import os
import random
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping")]
import m9kblock as B  # noqa: E402
import m9kdecode as D  # noqa: E402

ok = True
base = open(os.path.join(HERE, "out", "lo_quartus_0000.rbf"), "rb").read()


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


site, rnd = "X25_Y14", random.Random(106)
words = [rnd.randrange(512) for _ in range(512)]
# pin k from line 10 + k or 30 + k: one cell of its own per pin and one per line group, as the real ports
ports = {site: {k: {ln: frozenset(B.cell(site, o) for o in ((-12, -40 - k), (g, -40 - k))) for ln, g in ((10 + k, -14), (30 + k, -15))}
                for k in range(9)}}
proven = {"sites": [site, "X25_Y15"], "ports": {site: {str(k): [10 + k] for k in range(8)}}}      # pin 8's code isn't used yet
D.SITES, rc = [site, "X25_Y15"], {(21, 14)}


def rom(layout=(9, 512), clock="BUF", w=words):
    on, off = B.block_cells(site, layout, w, clock)
    return on, off


P = set().union(*(ports[site][k][10 + k] for k in range(9)))
on, off = rom()
good = write(on | P | {D.clock_cell(site)}, off)
r = D.decode(good, set(), rc, ports, proven)
check("the block decodes: contents, nine lines, no problem", not r["problems"] and list(r["blocks"]) == [site]
      and r["blocks"][site] == {"words": words, "address": {k: 10 + k for k in range(9)}, "new ports": [8]}, r["problems"][:3])
check("a position without an identical design yet: a problem", D.decode(good, set(), rc, ports, {"sites": ["X25_Y15"], "ports": {}})["problems"])
check("every cell written is accounted for, set and cleared", r["set"] == on | P | {D.clock_cell(site)} and r["clear"] == off)
array = {B.m9kpatch.cell(site, a, b, (9, 512)) for a in range(512) for b in range(9)}
cells, bad = sorted((on | off | P | {D.clock_cell(site)}) - array) + rnd.sample(sorted(array), 40), []
for c in cells:
    is_on = B.is_set(good, c)
    z = D.decode(write((), {c}, good) if is_on else write({c}, (), good), set(), rc, ports, proven)
    if not z["problems"] and z["blocks"] == r["blocks"]:
        bad.append(c)
check(f"each of {len(cells)} cells flipped is noticed (configuration, ports, clock: a problem; contents: another word)", not bad, bad[:3])
quiet = [c for c in cells if c not in array and not D.decode(write((), {c}, good) if B.is_set(good, c) else write({c}, (), good), set(), rc, ports, proven)["problems"]]
check("... and every one outside the contents is a problem", not quiet, quiet[:3])
F = {"no row clock": (good, set()), "the row clock of the other region": (good, {(13, 14)}),
     "a second line on a pin": (write(ports[site][3][33], (), good), rc), "a pin with half a code": (write((), {min(ports[site][3][13])}, good), rc), "... the other half": (write((), {max(ports[site][3][13])}, good), rc),
     "18x512 with a high bit": (write(rom((18, 512), w=[1 << 12] + [0] * 511)[0] | P | {D.clock_cell(site)}, off), rc),
     "4x2048": (write(rom((4, 2048), w=[1] * 2048)[0] | P | {D.clock_cell(site)}, off), rc),
     "a local clock": (write(rom(clock="I1")[0] | P | {D.clock_cell(site)}, rom(clock="I1")[1]), rc),
     "a stray bit in the band": (write({B.cell(site, (260, -20))}, (), good), rc)}
quiet = [k for k, (b, c) in F.items() if not D.decode(b, set(), c, ports, proven)["problems"]]
check(f"{len(F)} faulty blocks are each a problem", not quiet, quiet)
for pins in ((3,), (0,), (3, 8), (6, 7)):
    z = D.decode(write((), set().union(*(ports[site][k][10 + k] for k in pins)), good), set(), rc, ports, proven)
    check(f"pins {pins} unconnected, not the top ones: a problem", z["problems"], z["blocks"])
z = D.decode(write((), ports[site][7][17] | ports[site][8][18], good), set(), rc, ports, proven)
check("the two top pins without any cell of their codes: unconnected, no problem", not z["problems"] and z["blocks"][site] == {
    "words": words, "address": {k: None if k in (7, 8) else 10 + k for k in range(9)}, "new ports": []}, z["problems"])
z = D.decode(write({B.cell(site, (260, -20))}, (), good), {B.cell(site, (260, -20))}, rc, ports, proven)
check("the same bit is accepted as part of a decoded switch", not z["problems"], z["problems"])
edges = {f"frame {f:+d}": D.decode(write({B.cell(site, (f, -20))}, (), good), set(), rc, ports, proven)["problems"] for f in (-16, -15, 283, 284)}
check("a stray bit in the band's first and last two frames is a problem", all(edges.values()), [k for k, v in edges.items() if not v])
on2, off2 = B.block_cells("X25_Y15", (9, 512), [0] * 512, "BUF")
z = D.decode(write(on2, off2, good), set(), rc | {(21, 15)}, ports, proven)
check("a second block switched on with nothing attached is a problem", any("X25_Y15" in t for t in z["problems"]), z["problems"][:3])
z = D.decode(base, set(), rc, ports, proven)
check("the empty design has no block", not z["blocks"] and not z["problems"] and not z["set"])
print("PASS" if ok else "FAIL")
sys.exit(0 if ok else 1)
