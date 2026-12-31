# SPDX-License-Identifier: GPL-3.0-or-later
"""Yosys commands that prove two modules `gold` and `gate` equivalent from power-up.

equiv_induct alone proves only that two circuits which have agreed at every compared point for DEPTH cycles never diverge.  A wrong
circuit can pass: with an output stuck at 1 where the source has a bit of a shift register whose all-ones state repeats, DEPTH
cycles of agreement force that state (found 2026-12-31 by mapping/ptcontrol.py, #106).  So the base case is proven too: with
every register 0, as the device powers up, all compared points agree in the first DEPTH cycles for every input."""
import os

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_MAKE = "equiv_make gold gate equiv; hierarchy -top equiv; async2sync; "


def commands(depth: int) -> str:
    """The proof, after the two modules are loaded; Yosys exits with an error unless both halves hold."""
    return (f"design -save loaded; {_MAKE}equiv_simple -seq {depth}; equiv_induct -seq {depth}; equiv_status -assert; "
            f"design -load loaded; {base(depth)}")


def base(depth: int) -> str:
    """Only the base case: each $equiv cell becomes an assertion; DEPTH cycles (at least 1) from all-zero registers."""
    return (f"{_MAKE}techmap -map {os.path.join(HERE, 'data', 'equiv_assert.v')} t:$equiv; opt_clean; select -assert-none t:$equiv; "
            f"select -assert-min 1 t:$assert; sat -verify -tempinduct-baseonly -prove-asserts -set-init-zero -maxsteps {depth + 1} equiv")
