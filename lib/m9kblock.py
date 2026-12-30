# SPDX-License-Identifier: GPL-3.0-or-later
"""Read an M9K block back from a bitstream, every bit accounted for (F2 criterion 3, #106; Kepler's A2).

The block at (X, Y) is the band of its own row (70 plane-unrolled positions, lib/lutpos.py) in the frames F[X] - 11 up
to the LAB column X+1 (the frame checksum bytes 253 / 254 left out).  Raw bits are read, not a difference to the empty
design: an unused block has 26 bits SET, the same 26 at all 56 sites, and a used one clears some of them, so subtracting
the empty design would hide configuration.  A bit is
  contents  a cell of the 256 x 36 array (lib/m9kpatch.py), given as (word, bit) in the layout of the width code;
  config    a cell with a measured value for this layout (EMPTY, USED_*, WIDTH, X36_*): set or clear, it must have it;
  owned     a cell the caller names (the routes' cells, and LAB column X24's in the frames the two share);
  unknown   a set bit that is none of these.
read() drops nothing.  A caller that certifies must refuse when 'problems' is not empty.  Only the ROM mode measured
here (one clock, no enable, output unregistered) is known; any other mode shows as a config bit with the wrong value or
as an unknown bit.  9x512 has the x18 code and the x18 cells: it reads as 18x512 with bits 9..17 clear.

Measured on 148 Quartus ROM builds (7 layouts at X13_Y4, X13_Y10, X25_Y12, X25_Y20) and the empty design at all 56 sites,
2026-12-30.  Offsets: (frame - F[X], plane-unrolled byte position - ROW[Y]'s)."""
from __future__ import annotations

import lutpos
import m9kpatch

HDR, FB, CRC = 32, 255, 253
END = {13: 802, 25: 1470}                              # the first frame of the LAB column to the right
EMPTY = frozenset({
    (-11, -32), (-11, -30), (-11, -29), (-10, -30), (-9, -31), (-8, -31), (-8, -30), (-8, -29), (-7, -30), (-3, -64),
    (-3, -60), (-3, -58), (-3, -55), (-3, -54), (-3, -7), (-3, -5), (-3, -2), (-3, -1), (-2, -64), (-1, -65), (-1, -64),
    (-1, -61), (-1, -55), (-1, -8), (-1, -2), (-1, 1)})
USED_CLEAR, USED_SET = frozenset({(-11, -32)}), frozenset({(-10, -32), (-5, -17), (-2, -52), (-2, 0)})
X36_CLEAR, X36_SET = frozenset({(-11, -30), (-3, -64), (-2, -64)}), frozenset({(-3, -51)})
NOT_X36 = (-1, -11)                                    # set in every layout but x36
WIDTH = {(1, 8192): (-1, -9), (2, 4096): (-2, -9), (4, 2048): (-3, -9), (9, 1024): (-1, -10), (18, 512): (-2, -10)}
X36 = (36, 256)


def config(layout: tuple[int, int] | None) -> frozenset:
    """The offsets set in a block's configuration: unused (None) or a ROM of the layout."""
    if layout is None:
        return EMPTY
    s = (EMPTY - USED_CLEAR) | USED_SET
    return (s - X36_CLEAR) | X36_SET if layout == X36 else s | {NOT_X36, WIDTH[layout]}


NAMED = EMPTY | USED_SET | X36_SET | {NOT_X36} | set(WIDTH.values())


def _site(site: str) -> tuple[int, int]:
    x, y = site[1:].split("_Y")
    return int(x), int(y)


def _origin(y: int) -> int:
    low, plane = lutpos.ROW[y]
    return low + lutpos.PLANE_START[plane]


def _positions(y: int) -> dict:
    """{unrolled offset: (byte, plane)} of the row's band.  Where a byte position exists in two planes (the planes
    overlap by the checksum bytes) the one below the checksum is the stored bit."""
    o = _origin(y)
    return {b + lutpos.PLANE_START[p] - o: (b, p) for p in range(8) for b in range(CRC)
            if -65 <= b + lutpos.PLANE_START[p] - o < 5}


def cell(site: str, off: tuple[int, int]) -> tuple[int, int, int]:
    """The (frame, byte, plane) of an offset."""
    x, y = _site(site)
    return (m9kpatch.F[x] + off[0], *_positions(y)[off[1]])


def is_set(rbf: bytes, c) -> bool:
    return bool(rbf[HDR + c[0] * FB + c[1]] >> c[2] & 1)


def read(rbf: bytes, site: str, owned=frozenset()) -> dict:
    """{"used", "layout": (w, d) or None, "words", "unknown": [cells], "owned": n, "problems": [texts]}"""
    x, y = _site(site)
    f0, pos = m9kpatch.F[x], _positions(y)
    at = {(f - f0, u): (f, b, p) for f in range(f0 - 11, END[x]) for u, (b, p) in pos.items()}
    on = {o for o, c in at.items() if is_set(rbf, c)}
    back = {c: o for o, c in at.items()}
    array = {back[m9kpatch.cell(site, a, b, X36)] for a in range(256) for b in range(36)}
    own = {back[c] for c in owned if c in back}
    problems = []
    codes = [lay for lay, o in WIDTH.items() if o in on]
    used = bool(on & USED_SET) or bool(codes) or not USED_CLEAR <= on or bool(on & array)
    layout = None
    if used:
        if len(codes) > 1:
            problems.append(f"more than one width code: {codes}")
        layout = codes[0] if codes else X36
    want = config(layout)
    for o in sorted(NAMED):
        if (o in on) != (o in want) and not (len(codes) > 1 and o in WIDTH.values()):
            problems.append(f"config bit {o} is {'set' if o in on else 'clear'}, "
                            f"{'clear' if o in on else 'set'} expected for {layout or 'an unused block'}")
    words, addressed = [], set()
    if used:
        w, d = layout
        words = [0] * d
        for a in range(d):
            for b in range(w):
                o = back[m9kpatch.cell(site, a, b, layout)]
                addressed.add(o)
                if o in on:
                    words[a] |= 1 << b
    spare = sorted(on & array - addressed)
    if spare:
        problems.append(f"{len(spare)} array cells set that the layout doesn't address: {spare[:3]}")
    unknown = sorted(on - array - NAMED - own)
    if unknown:
        problems.append(f"{len(unknown)} set bits without a name: {unknown[:3]}")
    return {"used": used, "layout": layout, "words": words, "unknown": [at[o] for o in unknown],
            "owned": len(on & own), "problems": problems}
