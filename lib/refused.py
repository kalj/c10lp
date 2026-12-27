# SPDX-License-Identifier: GPL-3.0-or-later
"""#94: the PIPs Quartus is recorded refusing, as one shared list.

Two sources, read exactly as flow/certify.py reads them (tests/test_refused.py checks that the list equals certify's
own sets, so the two can't drift):
  - out/d1_excluded.json "excluded": Quartus refused a forced route at that hop in >= 2 attempts and never routes it
    (#54; certify: "not: Quartus refuses it in forced routes and never routes it");
  - out/hopfix.json entries with "refused": refused in a cross-check (certify: "not: refused by Quartus in a
    cross-check").

Certify never uses these PIPs. The list keeps them out of the model chip database (lib/switchmodel.py gives them no
code), of the database generator's shared tile types (nextpnr/c10lp_arch_gen.py) and of the fuzz / probe planners
(mapping/rcffuzz.py): each build routed through one is wasted ("no path", "not honoured"); on 26 Dec 44 of 52
standard-mode designs with wrong bits had an unhonoured branch through one (#89).
"""
from __future__ import annotations

import functools
import json
import os

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "out")


def _load(name: str):
    # missing, the list would be quietly empty and the planners would offer every refused PIP again (Kepler on #93,
    # 2026-12-27: the "tested nothing" failure): stop instead
    p = os.path.join(OUT, name)
    if not os.path.exists(p):
        raise SystemExit(f"lib/refused.py: out/{name} is missing (the shared refusal list needs it)")
    return json.load(open(p))


@functools.lru_cache(maxsize=1)
def excluded() -> frozenset:
    """d1_excluded.json: refused in forced routes and never routed."""
    return frozenset((_load("d1_excluded.json") or {}).get("excluded", []))


@functools.lru_cache(maxsize=1)
def crosscheck_refused() -> frozenset:
    """hopfix.json entries marked refused (a Quartus cross-check)."""
    return frozenset(h for h, e in _load("hopfix.json").items() if isinstance(e, dict) and e.get("refused"))


@functools.lru_cache(maxsize=1)
def pips() -> frozenset:
    """Every PIP Quartus is recorded refusing ("u->v")."""
    return excluded() | crosscheck_refused()
