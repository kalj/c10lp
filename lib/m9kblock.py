# SPDX-License-Identifier: GPL-3.0-or-later
"""Read an M9K block back from a bitstream, every bit accounted for (F2 criterion 3, #106; Kepler's A2).

The block at (X, Y) is the band of its own row (70 plane-unrolled positions, lib/lutpos.py) in the frames F[X] - 16 up
to the LAB column X+1 (the frame checksum bytes 253 / 254 left out).  Raw bits are read, not a difference to the empty
design: an unused block has 30 bits SET, the same 30 at all 56 sites, and a used one clears some of them, so subtracting
the empty design would hide configuration.  A bit is
  contents  a cell of the 256 x 36 array (lib/m9kpatch.py), given as (word, bit) in the layout of the width code;
  config    a cell with a measured value for this layout (EMPTY, USED_*, WIDTH, X36_*): set or clear, it must have it;
  owned     a cell the caller names (the routes' cells, and LAB column X24's in the frames the two share);
  unknown   a set bit that is none of these.
read() drops nothing.  A caller that certifies must refuse when 'problems' is not empty.  Only the ROM mode measured
here (one clock, no enable, output unregistered) is known; any other mode shows as a config bit with the wrong value or
as an unknown bit.  9x512 has the x18 code and the x18 cells: it reads as 18x512 with bits 9..17 clear.

The clock's source is read, not assumed (CLOCK; benny over 17,248 builds at all 56 sites, 2026-12-30): control input I0 or
I1, or the block's own clock buffer.  It belongs to the clock PIP (PORT_A.CLK.<source wire>, docs/FASM_NAMES.md); a
caller that has the route compares the two.

Measured on 148 Quartus ROM builds (7 layouts at X13_Y4, X13_Y10, X25_Y12, X25_Y20) and the empty design at all 56 sites,
2026-12-30.  Frames F[X] - 16 to - 12 added 2026-12-31: they hold cells of the address ports and (-13, -29), set in an unused
block at all 56 sites and clear in 1,500 of 1,500 ROM builds of every layout (the first version, from F[X] - 11, missed it).
Offsets: (frame - F[X], plane-unrolled byte position - ROW[Y]'s)."""
from __future__ import annotations

import functools
import lutpos
import m9kpatch

HDR, FB, CRC = 32, 255, 253
END = {13: 802, 25: 1470}                              # the first frame of the LAB column to the right
EMPTY = frozenset({
    (-11, -32), (-11, -30), (-11, -29), (-10, -30), (-9, -31), (-8, -31), (-8, -30), (-8, -29), (-7, -30), (-3, -64),
    (-3, -60), (-3, -58), (-3, -55), (-3, -54), (-3, -7), (-3, -5), (-3, -2), (-3, -1), (-2, -64), (-1, -65), (-1, -64),
    (-1, -61), (-1, -55), (-1, -8), (-1, -2), (-1, 1), (-14, -34), (-13, -34), (-13, -30), (-13, -29)})
USED_SET, USED_CLEAR = frozenset({(-2, -52), (-2, 0)}), frozenset({(-13, -29)})
FIRST = -16                                            # the band's first frame, from F[X]
CLK_CELLS = ((-11, -32), (-10, -32))
CLOCK = {"BUF": frozenset({(-11, -32)}), "I0": frozenset(), "I1": frozenset({(-10, -32)})}     # both set: not a source
X36_CLEAR, X36_SET = frozenset({(-11, -30), (-3, -64), (-2, -64)}), frozenset({(-3, -51)})
NOT_X36 = (-1, -11)                                    # set in every layout but x36
WIDTH = {(1, 8192): (-1, -9), (2, 4096): (-2, -9), (4, 2048): (-3, -9), (9, 1024): (-1, -10), (18, 512): (-2, -10)}
X36 = (36, 256)


# What a 512x9 block's mode changes against the ROM: (set, clear) (#106; mapping/m9kram.py, 30 builds a mode at 6 sites, 2026-12-31).
# single: one address for reads and writes; dual: port A writes, port B reads; old / new / any: what a read of the word being written gives
MODES = {
    "rom": (frozenset(), frozenset()),
    "single old": (frozenset(), frozenset({(-8, -30), (-7, -30)})),
    "single new": (frozenset({(-1, 0)}), frozenset({(-8, -30), (-7, -30)})),
    "dual old": (frozenset({(-13, -29), (-2, -51)}), frozenset({(-11, -30), (-8, -30), (-7, -30), (-3, -64), (-2, -64), (-1, -11)})),
    "dual any": (frozenset({(-13, -29), (-9, -32), (-2, -51)}), frozenset({(-11, -30), (-8, -30), (-7, -30), (-1, -11)}))}
# The same for a block of 256 words or fewer: Quartus takes the 36x256 layout (1 Jan: 45 builds of 1-9 bits x 16-256 words at 3 sites, and the
# worker's 288, results/bench/ram-narrow/).  Address bit k of the memory is on pin k + 1; pin 0 and the pins above aren't connected.
X36_MODES = {"rom": MODES["rom"], "dual old": (frozenset({(-13, -29), (-3, -10)}), frozenset({(-8, -30), (-7, -30), (-1, -64)}))}


def config(layout: tuple[int, int] | None, clock: str | None = None, mode: str = "rom") -> frozenset:
    """The offsets set in a block's configuration: unused (None) or the layout with its clock from `clock`, a ROM or (512x9) a RAM mode."""
    if layout is None:
        return EMPTY
    s = (EMPTY - set(CLK_CELLS) - USED_CLEAR) | CLOCK[clock] | USED_SET
    if layout == X36:
        return ((s - X36_CLEAR) | X36_SET) - X36_MODES[mode][1] | X36_MODES[mode][0]
    return (s | {NOT_X36, WIDTH[layout]}) - MODES[mode][1] | MODES[mode][0]


NAMED = EMPTY | USED_SET | set(CLK_CELLS) | X36_SET | {NOT_X36} | set(WIDTH.values())
RAM_NAMED = NAMED.union(*(a | b for a, b in (*MODES.values(), *X36_MODES.values())))


def _site(site: str) -> tuple[int, int]:
    x, y = site[1:].split("_Y")
    return int(x), int(y)


def _origin(y: int) -> int:
    low, plane = lutpos.ROW[y]
    return low + lutpos.PLANE_START[plane]


@functools.lru_cache(maxsize=None)                     # read only: every caller shares the dict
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


def read(rbf: bytes, site: str, owned=frozenset(), ram: bool = False) -> dict:
    """ram: the RAM modes too ("mode" in the answer); without it every block is held to the ROM's configuration.
    {"used", "layout": (w, d) or None, "clock": "BUF" / "I0" / "I1" or None, "words", "unknown": [cells], "owned": n, "problems": [texts]}"""
    x, y = _site(site)
    f0, pos = m9kpatch.F[x], _positions(y)
    at = {(f - f0, u): (f, b, p) for f in range(f0 + FIRST, END[x]) for u, (b, p) in pos.items()}
    on = {o for o, c in at.items() if is_set(rbf, c)}
    back = {c: o for o, c in at.items()}
    array = {back[m9kpatch.cell(site, a, b, X36)] for a in range(256) for b in range(36)}
    own = {back[c] for c in owned if c in back}
    problems = []
    codes = [lay for lay, o in WIDTH.items() if o in on]
    used = bool(on & USED_SET) or not USED_CLEAR <= on or bool(codes) or on & set(CLK_CELLS) != CLOCK["BUF"] or bool(on & array)
    layout = clock = None
    if used:
        if len(codes) > 1:
            problems.append(f"more than one width code: {codes}")
        layout = codes[0] if codes else X36
        clock = next((k for k, v in CLOCK.items() if v == on & set(CLK_CELLS)), None)
        if clock is None:
            problems.append("both clock select cells are set: no measured clock source")
    named, mode = NAMED, "rom"
    if ram and used:                   # the mode whose cells fit; none does: judged as a ROM, which names what is off
        named = RAM_NAMED
        cells = named - set(CLK_CELLS)
        mode = next((m for m in (X36_MODES if layout == X36 else MODES) if on & cells == config(layout, "BUF", m) & cells), "rom")
    want = config(layout, clock or "BUF", mode) | (set(CLK_CELLS) if used and clock is None else set())
    for o in sorted(named):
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
    unknown = sorted(on - array - named - own)
    if unknown:
        problems.append(f"{len(unknown)} set bits without a name: {unknown[:3]}")
    return {"used": used, "mode": mode if used else None, "layout": layout, "clock": clock, "words": words, "unknown": [at[o] for o in unknown],
            "owned": len(on & own), "problems": problems}


# FASM (docs/FASM_NAMES.md): the block's own features; its routes are PIPs like any other
SOURCE_LAYOUTS = {(1, 8192), (2, 4096), (4, 2048), (9, 1024), (9, 512), (18, 512), (36, 256)}


def features(site: str, layout: tuple[int, int], words: list[int]) -> list[str]:
    """The FASM lines of a ROM in a source layout (9x512 is written as such; in the bits it is an 18x512)."""
    w, d = layout
    if layout not in SOURCE_LAYOUTS or len(words) != d or any(v >> w or v < 0 for v in words):
        raise ValueError(f"m9kblock: not the contents of a {w}x{d} ROM")
    init = sum(v << (a * w) for a, v in enumerate(words))
    m = f"M9K_{site}"
    return [f"{m}.MODE.ROM", f"{m}.PORT_A.WIDTH.X{w}", f"{m}.PORT_A.DEPTH.D{d}", f"{m}.INIT[9215:0] = 9216'h{init:X}"]


# the buffers a 512x9 block's data leaves through: data bit k at M4K_BUFFER I(first + k).  Port A for a ROM (and a single-port RAM), port B for
# a RAM with a read port of its own (#106, 1 Jan: all 34,614 uses in Quartus's builds; our first RAM design used port A's and was wrong)
FIRST_BUFFER = {"rom": 0, "ram": 18}


def data_bit(kind: str, buffer: int) -> int:
    """The data bit that leaves through M4K_BUFFER I(buffer), of 9 for a ROM, 36 for a RAM (a 256x36 one reads bits 18-35 through port A's
    buffers; #96, benny's 66 builds of 10 widths, 1 Jan).  Outside the block's width: not a data bit (the caller checks)."""
    return (buffer - FIRST_BUFFER[kind]) % 36


def buffer_of(kind: str, bit: int) -> int:
    return (bit + FIRST_BUFFER[kind]) % 36


def words512(words: list[int]) -> list[int]:
    """The contents of a 36x256 block that uses data pins 0-8 only, as 512 words of 9 bits with address pin 0 at 0: word i is word 2i (the same
    cells), the odd words are 0."""
    if any(w >> 9 for w in words):
        raise ValueError("m9kblock: contents in columns 9-35")
    return [v for w in words for v in (w, 0)]


def block_cells(site: str, layout: tuple[int, int], words: list[int], clock: str, mode: str = "rom") -> tuple[set, set]:
    """(set, clear): the cells a ROM (or a RAM of this mode, MODES) changes from the empty design, with its clock select, without its routes."""
    w, _d = layout
    want = config((18, 512) if layout == (9, 512) else layout, clock, mode)
    on = {cell(site, o) for o in want - EMPTY}
    on |= {m9kpatch.cell(site, a, b, layout) for a, v in enumerate(words) for b in range(w) if v >> b & 1}
    return on, {cell(site, o) for o in EMPTY - want}


def parse(lines: list[str]) -> dict:
    """{site: (layout, words)} from M9K_* lines (features()'s names only).  Raises on an unknown feature, a value given
    twice, a missing one, a layout that isn't one of the seven, or contents beyond it."""
    import re
    got: dict = {}
    for ln in lines:
        m = re.fullmatch(r"M9K_(X(?:13|25)_Y(?:[1-9]|1\d|2[0-8]))\.(MODE|PORT_A\.WIDTH|PORT_A\.DEPTH|INIT)"
                         r"(?:\.(ROM|X\d+|D\d+)|\[9215:0\] = 9216'h([0-9A-Fa-f]+))", ln.strip())
        if not m:
            raise ValueError(f"m9kblock: unknown M9K feature {ln[:80]!r}")
        site, key, val, init = m.groups()
        good = {"MODE": val == "ROM", "PORT_A.WIDTH": bool(val) and val[0] == "X", "PORT_A.DEPTH": bool(val) and val[0] == "D",
                "INIT": init is not None}[key]
        if not good or key in got.setdefault(site, {}):
            raise ValueError(f"m9kblock: {'bad' if not good else 'repeated'} feature {ln[:80]!r}")
        got[site][key] = int(init, 16) if init is not None else val
    out = {}
    for site, g in got.items():
        if len(g) != 4:
            raise ValueError(f"m9kblock: M9K_{site} needs MODE, WIDTH, DEPTH and INIT, has {sorted(g)}")
        w, d, init = int(g["PORT_A.WIDTH"][1:]), int(g["PORT_A.DEPTH"][1:]), g["INIT"]
        if (w, d) not in SOURCE_LAYOUTS or init >> (w * d):
            raise ValueError(f"m9kblock: M9K_{site}: {w}x{d} isn't a layout, or INIT goes beyond it")
        out[site] = ((w, d), [init >> (a * w) & ((1 << w) - 1) for a in range(d)])
    return out
