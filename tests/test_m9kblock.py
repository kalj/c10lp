#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""lib/m9kblock.py (#106 criterion 3): a block written into the empty design by the layout table reads back word for
word, and every bit that isn't as measured is reported.  Synthetic (no Quartus bitstream); the agreement with Quartus
was shown on 148 local ROM builds (RESEARCH_LOG, 2026-12-30).
  1. the empty design: all 56 blocks read as unused, without a problem;
  2. random contents, 6 layouts, at a plain site, the two wrap rows and both edges: read back exactly, no problem;
  3. seeded faults, each must be reported: every named config bit flipped, one at a time; an unnamed bit (accepted when
     the caller names it); an array cell the x4 layout doesn't address; a contents bit in an unused block; a flipped
 contents bit reads back as that word only; both clock select cells set;
  4. FASM: 7 source layouts, words -> features -> parse -> cells -> bitstream -> read gives the words back; malformed
     features (unknown name, repeated, missing, not a layout, contents beyond it, a site without a block) are refused."""
import os
import random
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping", "hwtests")]
import m9kblock as M  # noqa: E402
import m9kpatch  # noqa: E402

base = open(os.path.join(HERE, "out", "lo_quartus_0000.rbf"), "rb").read()
ok = True


def check(name, cond, got=""):
    global ok
    print(("ok: " if cond else "FAIL: ") + name + ("" if cond else f" ({got})"))
    ok &= bool(cond)


def flip(buf, *cells):
    b = bytearray(buf)
    for f, p, pl in cells:
        b[M.HDR + f * M.FB + p] ^= 1 << pl
    return bytes(b)


def block(site, layout, words, clock="I1"):
    w, d = layout
    diff = [M.cell(site, o) for o in M.config(layout, clock) ^ M.EMPTY]
    return flip(base, *diff, *(m9kpatch.cell(site, a, b, layout) for a in range(d) for b in range(w) if words[a] >> b & 1))


bad = [s for x in (13, 25) for y in range(1, 29) if (r := M.read(base, s := f"X{x}_Y{y}"))["used"] or r["problems"]]
check("the empty design: 56 unused blocks, no problem", not bad, bad[:3])
# against cells measured earlier and by another tool (out/m9k_fixed.json, m9kclk.py), not this module's own table: the first
# version of the band ended two frames short of one of them
import basegen  # noqa: E402
import json  # noqa: E402
import routegraph as G  # noqa: E402
import routemap as R  # noqa: E402
fixed, bad = json.load(open(os.path.join(HERE, "out", "m9k_fixed.json")))["rom512x9"], []
for s in (f"X{x}_Y{y}" for x in (13, 25) for y in range(1, 29)):
    x, y = M._site(s)
    row = next(l0 for (_x, y_), _f, l0 in basegen.labs() if y_ == y)
    on, off = M.block_cells(s, (9, 512), [0] * 512, "BUF")
    for f, r, v in fixed:
        c = G.cell_of(R._col_frame(x + 1) - 300 + f, row + r)
        if c not in (on if v else off):
            bad.append((s, f, r, v))
check(f"block_cells() writes the {len(fixed)} cells measured by m9kclk.py, at all 56 sites", fixed and not bad, bad[:3])
rnd, bad, n = random.Random(106), [], 0
for site in ("X13_Y10", "X13_Y11", "X25_Y18", "X25_Y1", "X13_Y28"):
    for lay in [*M.WIDTH, M.X36]:
        words = [rnd.randrange(1 << lay[0]) for _ in range(lay[1])]
        clk = sorted(M.CLOCK)[n % 3]
        r = M.read(block(site, lay, words, clk), site)
        n += 1
        if r["words"] != words or r["clock"] != clk or r["layout"] != lay or r["problems"]:
            bad.append((site, lay, r["problems"]))
check(f"{n} synthetic blocks (5 sites x 6 layouts) read back exactly", n == 30 and not bad, bad[:3])

site, x4 = "X25_Y20", (4, 2048)
words = [rnd.randrange(16) for _ in range(2048)]
b = block(site, x4, words)
faulty = {o: M.read(flip(b, M.cell(site, o)), site) for o in M.NAMED}
quiet = {o: v["clock"] for o, v in faulty.items() if not v["problems"]}
check(f"each of the {len(M.NAMED)} named config bits flipped is reported; the I1 clock cell reads as another source",
      quiet == {(-10, -32): "I0"}, quiet)
quiet = [o for o in M.NAMED if not M.read(flip(base, M.cell(site, o)), site)["problems"]]
check("the same in an unused block", not quiet, quiet)
free = M.cell(site, (260, -20))
r = M.read(flip(b, free), site)
check("an unnamed bit in the band is reported", r["unknown"] == [free] and r["problems"], r["problems"])
r = M.read(flip(b, free), site, owned={free})
check("the same bit named by the caller is accepted", not r["problems"] and r["owned"] == 1, r["problems"])
used4 = {m9kpatch.cell(site, a, q, x4) for a in range(2048) for q in range(4)}
spare = next(c for a in range(256) for q in range(36) if (c := m9kpatch.cell(site, a, q, M.X36)) not in used4)
r = M.read(flip(b, spare), site)
check("an array cell the layout doesn't address is reported", len(r["problems"]) == 1, r["problems"])
r = M.read(flip(base, spare), site)
check("a contents bit in an unused block is reported", bool(r["problems"]), r["problems"])
r = M.read(flip(b, m9kpatch.cell(site, 77, 2, x4)), site)
check("a flipped contents bit changes that word only", [i for i in range(2048) if r["words"][i] != words[i]] == [77]
      and r["words"][77] == words[77] ^ 4 and not r["problems"], r["problems"])
bad = []
for i, lay in enumerate(sorted(M.SOURCE_LAYOUTS)):
    w, d = lay
    st = ("X13_Y1", "X13_Y18", "X25_Y11", "X25_Y28")[i % 4]
    words = [rnd.randrange(1 << w) for _ in range(d)]
    got = M.parse(M.features(st, lay, words))
    on, off = M.block_cells(st, *got[st], ("BUF", "I0", "I1")[i % 3])
    clash = [c for c in on if M.is_set(base, c)] + [c for c in off if not M.is_set(base, c)]
    r = M.read(flip(base, *on, *off), st)
    if got != {st: (lay, words)} or clash or r["words"] != words or r["problems"]:
        bad.append((st, lay, clash[:2], r["problems"]))
check("7 source layouts: words -> FASM -> bits -> words", not bad, bad)
good = M.features("X13_Y5", (9, 512), [1] * 512)


def refused(lines):
    try:
        M.parse(lines)
    except ValueError:
        return True
    return False


faults = {"unknown feature": good + ["M9K_X13_Y5.DOUT0.REGISTERED"], "another mode": ["M9K_X13_Y5.MODE.SP"] + good[1:],
          "repeated": good + good[:1], "missing width": good[:1] + good[2:],
          "not a layout": [good[0], good[1], "M9K_X13_Y5.PORT_A.DEPTH.D256", good[3]],
          "contents beyond the layout": good[:3] + ["M9K_X13_Y5.INIT[9215:0] = 9216'h1" + "0" * 1200],
          "no block at the site": [ln.replace("X13", "X14") for ln in good], "row 29": [ln.replace("Y5", "Y29") for ln in good]}
quiet = [k for k, v in faults.items() if not refused(v)]
check(f"{len(faults)} malformed FASM blocks are refused, the good one isn't", not quiet and not refused(good), quiet)
print("PASS" if ok else "FAIL")
sys.exit(0 if ok else 1)
