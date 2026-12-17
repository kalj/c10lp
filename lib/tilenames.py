# SPDX-License-Identifier: GPL-3.0-or-later
"""Tile wire names (nextpnr/c10lp_arch_gen.py's LAB tile) made absolute, without side effects (importing
mapping/strictgap.py builds a switch model and clears C10LP_STRICT from the environment, which broke the database
generator's fingerprint when it imported strictgap for this, 2026-12-13)."""
import functools
import re

_BUF, _LINE, _NB = re.compile(r'BUF(\d+)'), re.compile(r'LINE(\d+)'), re.compile(r'NB([WE])(\d+)')
_R4, _C4 = re.compile(r'R4_(\d+)_(-?\d+)'), re.compile(r'C4_(\d+)_(-?\d+)_(-?\d+)')
_R24, _C16 = re.compile(r'R24_(\d+)_(-?\d+)'), re.compile(r'C16_(\d+)_(-?\d+)_(-?\d+)')


@functools.lru_cache(maxsize=None)                       # (#61: 5 million calls building the fuzz planner's graph)
def absn(t: str, x: int, y: int):
    if m_ := _BUF.fullmatch(t): return f"LE_BUFFER_X{x}_Y{y}_N0_I{m_[1]}"
    if m_ := _LINE.fullmatch(t): return f"LOCAL_INTERCONNECT_X{x}_Y{y}_N0_I{m_[1]}"
    if m_ := _NB.fullmatch(t): return f"LE_BUFFER_X{x - 1 if m_[1] == 'W' else x + 1}_Y{y}_N0_I{m_[2]}"
    if m_ := _R4.fullmatch(t): return f"R4_X{x - int(m_[2])}_Y{y}_N0_I{m_[1]}"
    if m_ := _C4.fullmatch(t): return f"C4_X{x - int(m_[2])}_Y{y - int(m_[3])}_N0_I{m_[1]}"
    # long wires (the database generator's tw(): R24_<i>_<k>, k = tile - start column; C16_<i>_<a>_<r>, a / r = tile -
    # start column / row).  Missing, the decoder's cache dropped every long-wire pip a strict database offered, and a
    # design using one was refused by the independent check (rd111010, #59 step 4, 2026-12-17)
    if m_ := _R24.fullmatch(t): return f"R24_X{x - int(m_[2])}_Y{y}_N0_I{m_[1]}"
    if m_ := _C16.fullmatch(t): return f"C16_X{x - int(m_[2])}_Y{y - int(m_[3])}_N0_I{m_[1]}"
    return None
