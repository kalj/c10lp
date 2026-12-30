# SPDX-License-Identifier: GPL-3.0-or-later
"""The far-span verdict of an aimed probe (#60's far cells; rule tightened by Kepler on #78, 2026-12-25).

fb: the far sets of the honoured builds, fc: those of the control builds (same source u, other targets), bg: background
cells (set in >= 95% of the run's reads), all as sets of cells.  A far cell set in every honoured build is
  - the code's missing cell if it is in no control;
  - u's (not the hop's) only if it is in EVERY control (a cell of u's use is set wherever u is used);
  - undecided if it is in some controls but not all: a context cell that is often set lands in one of two controls by
    chance (60% background: 0.84 for two controls), so "in some control" no longer refutes it.

A far flag is a SCREENING result, not a flaw (2026-12-29, #74).  One probe reads 13,000 to 24,000 far cells with 4 to 6
honoured builds and 2 controls; a context cell set in about half of all builds comes out "in every honoured build, in
no control" by chance in about 0.1% of the switches measured (22 in 21,815 over nine runs), more often at the corners
where the probe designs' routes are dense.  All 18 such flags that were re-tested failed to replicate (benny, research/74
rerun.md: their cells were set in 47% of honoured builds and 52% of controls).  So LACKS only nominates cells; a flaw
is recorded when replicate() confirms them in a fresh run (another seed) that tests those cells and no others, which
removes the multiple comparison.  The seeded power check (research/74 powercheck.txt): 36 of 37 truly missing cells
reach >= 90% of honoured builds and no control under that protocol.

A replicated far flag is a flaw CANDIDATE, not yet a flaw (Kepler on #74, 2026-12-30).  Replication shows that the
cell is reliably set in these builds, not that it belongs to this switch: 225 replicated C4 Y0 flags were cells of the
hop AFTER the switch (benny's next-hop test on 40 of them: set in 119 of 119 builds with the usual next hop, in 1 of
307 with another, that one explained by a context net on the same line).  attribute() decides: the switch is forced
with the path leaving by a different next hop (and a different previous hop where the path allows); a cell that is
still set there stays with the switch (a flaw), one that is clear there and set with the usual next hop is a companion
(it belongs to that hop: the switch is confirmed, and the cell is a lead for that hop's code).  Until attribute() has
run, a candidate on a certified switch is held and one on an uncertified switch blocks its entry.

With fewer than MIN_CONTROLS usable controls the far side is not measured, in both directions (X30 in two runs without
controls read 130 clock-tree cells as missing).  Used by mapping/tiersample.py and the #78 cut (mapping/entry71cut.py).
"""
from __future__ import annotations

MIN_CONTROLS = 2
# (the text is kept as it is in the stored records; read it as "far flag: to replicate")
LACKS = "far cell set in every honoured build, in no control: the code lacks it"
UNDECIDED = "far cell in every honoured build and in some, not all, controls: undecided"
REFUTED = "far cells not with the hop (refuted)"
USES = "far cell set with the hop and in every control (u's, not the hop's)"
NOCTL = "far side not measured (fewer than 2 controls)"


FLAG = "far flag (to replicate)"          # the main verdict of a screening hit; before 2026-12-29: "code lacks a far cell"

# replication of a far flag (a fresh seed; only the flagged cells are judged)
REP_BUILDS, REP_CONTROLS, REP_SHARE = 12, 6, 0.9
REPLICATED_OLD = "code lacks a far cell (replicated)"     # in records before 2026-12-30: read it as CANDIDATE
CANDIDATE = "far flag replicated: flaw candidate (attribution not tested)"
NOT_REPLICATED = "far flag not replicated"
REP_TOO_FEW = f"replication not measured (needs >= {REP_BUILDS} honoured builds and {REP_CONTROLS} controls)"


def replicate(flagged, fb: list[set], fc: list[set]) -> tuple[str, dict]:
    """The verdict on a far flag from a fresh run: flagged = the cells the screening run nominated, fb / fc = the far
    sets (or raw set cells) of the new run's honoured builds / controls.  A flagged cell is the code's missing cell
    when it is set in at least REP_SHARE of the honoured builds and in no control.  Returns (verdict, {cell: (honoured
    with it, honoured, controls with it, controls)}); CANDIDATE if any flagged cell qualifies (a flaw only after
    attribute())."""
    flagged = {tuple(c) for c in flagged}
    detail = {c: (sum(c in b for b in fb), len(fb), sum(c in k for k in fc), len(fc)) for c in sorted(flagged)}
    if len(fb) < REP_BUILDS or len(fc) < REP_CONTROLS:
        return REP_TOO_FEW, detail
    ok = [c for c, (h, n, k, _) in detail.items() if h >= REP_SHARE * n and k == 0]
    return (CANDIDATE if ok else NOT_REPLICATED), detail


# attribution of a flaw candidate (2026-12-30): whose cell is it?
ATTR_BUILDS, ATTR_STAYS, ATTR_MOVES = 3, 0.9, 0.2
FLAW = "code lacks a far cell (replicated, and it stays with the switch under another next hop)"
COMPANION = "companion: the far cell belongs to another hop of the path (switch confirmed)"
ATTR_UNDECIDED = "attribution undecided (the far cell is set in some builds with another next hop)"
ATTR_TOO_FEW = f"attribution not measured (needs >= {ATTR_BUILDS} honoured builds with a different next hop)"


def attribute(flagged, other: list[set], usual: list[set]) -> tuple[str, dict]:
    """The verdict on a flaw candidate: flagged = its replicated cells; other = the set cells of the honoured builds
    that force the switch with a DIFFERENT next hop (or previous hop), usual = those with the path of the probe runs.
    FLAW if any flagged cell is set in at least ATTR_STAYS of the other builds (it stays with the switch); COMPANION
    if every flagged cell is set in at most ATTR_MOVES of them and, where usual builds are given, in at least
    ATTR_STAYS of those (a cell that is not set with the usual path either was not reproduced: undecided).  A cell
    of a companion hop can be set in a few other builds when a context net drives the same line (1 of 307 in the
    C4 Y0 test), hence ATTR_MOVES > 0.  Returns (verdict, {cell: (other with it, other, usual with it, usual)})."""
    flagged = {tuple(c) for c in flagged}
    detail = {c: (sum(c in b for b in other), len(other), sum(c in b for b in usual), len(usual)) for c in sorted(flagged)}
    if len(other) < ATTR_BUILDS or not flagged:
        return ATTR_TOO_FEW, detail
    if any(o >= ATTR_STAYS * n for o, n, _u, _m in detail.values()):
        return FLAW, detail
    if all(o <= ATTR_MOVES * n and (m == 0 or u >= ATTR_STAYS * m) for o, n, u, m in detail.values()):
        return COMPANION, detail
    return ATTR_UNDECIDED, detail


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
    return {LACKS: FLAG, UNDECIDED: "far side undecided", NOCTL: "far side not measured"}.get(fv)
