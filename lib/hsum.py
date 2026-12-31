# SPDX-License-Identifier: GPL-3.0-or-later
"""The RBF header sum from the file's own bits (#101, from Discussion #81).

The header sum (bit 0 of header bytes 0x29..0x48, lutpatch.header_sum) is exactly the weighted sum of the file's set
configuration bits, residual 0 on 40,055 of 40,055 Quartus builds of the corpus (2026-12-28):
  - core: every set data bit of frames 37..2002, not the two CRC bytes of a frame: lutpos.header_weight(frame, byte, plane),
    except in the 256 contents frames of the two M9K columns: m9kpatch.header_weight (the frame's sign is reversed there;
    2026-12-31, #106: 400 of 400 Quartus ROM builds, and one frame more or less at either end fails; the corpus figure
    above has no M9K contents);
  - periphery: every set bit of the I/O stream (frames 1..36, each logical byte stored 4 times, counted once):
    periph.header_weight(logical frame, byte, plane), not the logical frames' two CRC bytes.
What Quartus called a per-project constant (133,509 on the Vidor project) is the periphery's part.

  computed(buf) -> the sum the bits imply (mod 2**32);  check(buf) -> [] or a list of problems."""
from __future__ import annotations

import functools

import numpy as np

import lutpatch
import lutpos
import m9kpatch
import periph
import rbfgeom

CORE_FRAMES = range(37, 2003)
M9K_FRAMES = frozenset(f for first in m9kpatch.F.values() for f in range(first, first + 256))


@functools.lru_cache(maxsize=4)
def _weights(n: int, preamble: int, frame: int, nframes: int) -> np.ndarray:
    """Per bit of a file of n bytes (bit order: byte-major, bit 0 first): its weight in the header sum (0 if none)."""
    w = np.zeros(n * 8, dtype=np.int64)
    for f in CORE_FRAMES:
        if f >= nframes:
            break
        base = preamble + f * frame
        weight = m9kpatch.header_weight if f in M9K_FRAMES else lutpos.header_weight
        for byte in range(frame - 2):
            for bit in range(8):
                w[(base + byte) * 8 + bit] = weight(f, byte, bit)
    s = preamble + periph.FIRST * frame
    for k in range(periph.NFRAMES * frame // (periph.REP * periph.LOGICAL)):
        for p in range(periph.LOGICAL - 2):
            for bit in range(8):
                w[(s + periph.REP * (k * periph.LOGICAL + p)) * 8 + bit] = periph.header_weight(k, p, bit)
    w.setflags(write=False)
    return w


def computed(buf: bytes, g: rbfgeom.Geometry | None = None) -> int:
    g = g or rbfgeom.infer(buf)
    w = _weights(len(buf), g.preamble, g.frame, g.nframes)
    bits = np.unpackbits(np.frombuffer(bytes(buf), dtype=np.uint8), bitorder="little")
    return int((bits.astype(np.int64) * w).sum()) % (1 << 32)


def check(buf: bytes, g: rbfgeom.Geometry | None = None) -> list[str]:
    stored, want = lutpatch.header_sum(buf), computed(buf, g)
    return [] if stored == want else [f"header sum 0x{stored:08X} is not what the file's bits imply (0x{want:08X}) (#101)"]
