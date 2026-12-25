# SPDX-License-Identifier: GPL-3.0-or-later
"""The far-span verdict of an aimed probe (#60's far cells; rule tightened by Kepler on #78, 2026-12-25).

fb: the far sets of the honoured builds, fc: those of the control builds (same source u, other targets), bg: background
cells (set in >= 95% of the run's reads), all as sets of cells.  A far cell set in every honoured build is
  - the code's missing cell if it is in no control;
  - u's (not the hop's) only if it is in EVERY control (a cell of u's use is set wherever u is used);
  - undecided if it is in some controls but not all: a context cell that is often set lands in one of two controls by
    chance (60% background: 0.84 for two controls), so "in some control" no longer refutes it.
With fewer than MIN_CONTROLS usable controls the far side is not measured, in both directions (X30 in two runs without
controls read 130 clock-tree cells as missing).  Used by mapping/tiersample.py and the #78 cut (mapping/entry71cut.py).
"""
from __future__ import annotations

MIN_CONTROLS = 2
LACKS = "far cell set in every honoured build, in no control: the code lacks it"
UNDECIDED = "far cell in every honoured build and in some, not all, controls: undecided"
REFUTED = "far cells not with the hop (refuted)"
USES = "far cell set with the hop and in every control (u's, not the hop's)"
NOCTL = "far side not measured (fewer than 2 controls)"


def verdict(fb: list[set], fc: list[set], bg: set) -> str:
    if len(fc) < MIN_CONTROLS:
        return NOCTL
    always = (set.intersection(*fb) if fb else set()) - bg
    if not always:
        return REFUTED
    anyc, allc = set().union(*fc), set.intersection(*fc)
    if always - anyc:
        return LACKS
    if always - allc:
        return UNDECIDED
    return USES


def blocks_confirmation(fv: str) -> str | None:
    """The main verdict a far verdict turns a near "confirmed" into, or None if it stands."""
    return {LACKS: "code lacks a far cell", UNDECIDED: "far side undecided", NOCTL: "far side not measured"}.get(fv)
