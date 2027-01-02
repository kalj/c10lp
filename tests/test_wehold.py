#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""#106 (Kepler): a register's route to a RAM's write enable that Quartus would replace (internal hold time) isn't certified: certify.we_hold."""
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping")]
os.chdir(HERE)
import certify as C  # noqa: E402

R = json.load(open("out/m9kram_we_routes.json"))


def ram(site: str, driver: str | None, bit: int = 7, typ: str = "M9K_RAM", we: bool = True) -> dict:
    d = {} if driver is None else {f"d{bit}": {"type": driver, "port_directions": {"Q": "output"}, "connections": {"Q": [bit]}}}
    return d | {f"m{site}_{bit}": {"type": typ, "attributes": {"BEL": site.replace("_", "") + "/RAM"}, "port_directions": {"WE": "input"}, "connections": {"WE": [bit]} if we else {}}}


def site_of(path: list) -> str:
    return path[-1].split("LOCAL_INTERCONNECT_")[1].rsplit("_N0", 1)[0]


def run(paths: list, cells: dict, pin: str = "I11") -> bool:
    """Accepted?  paths: wires from the LE to the block's line"""
    hops = {}
    for p in paths:
        hops |= dict.fromkeys(zip(p, p[1:] + [f"M4K_LEFT_CONTROL_INPUT_{site_of(p)}_N0_{pin}"]), "x")
    with tempfile.NamedTemporaryFile("w", suffix=".json") as f:
        json.dump({"modules": {"t": {"cells": cells}}}, f)
        f.flush()
        return not C.we_hold("t", hops, f.name)


def verdict(path: list, driver: str | None, pin: str = "I11", **kw) -> bool:
    return run([path], ram(site_of(path), driver, **kw), pin)


kept, drop = (p.split("->") for p in (next(iter(R["kept"])), R["dropped"][0]))
slow = [kept[0], "C4_X12_Y8_N0_I3", kept[1], kept[2]]
other = next(p.split("->") for p in R["kept"] if site_of(p.split("->")) != site_of(drop))
kept2 = next(p.split("->") for p in R["kept"] if site_of(p.split("->")) != site_of(other))
checks = {
    "a route Quartus keeps": verdict(kept, "DFF"),
    "one it replaces": not verdict(drop, "DFF") and len(R["dropped"]) >= 9,
    "a route nobody measured": not verdict(["LE_BUFFER_X1_Y1_N0_I1", *kept[1:]], "DFF"),
    "without a wire between": not verdict([kept[0], kept[2]], "DFF"),
    "over two wires": verdict(slow, "DFF"),
    "a LUT in front of the write enable": verdict(drop, "LUT4") and verdict([kept[0], kept[2]], "LUT4"),
    "LUT, but the RAM cell has another type name: refused": not verdict(drop, "LUT4", typ="M9K_RAM2") and not verdict(kept, "DFF", typ="M9K_RAM2"),
    "the RAM cell has no write enable: refused": not verdict(drop, "DFF", we=False) and not verdict(kept, "LUT4", we=False),
    "the RAM of the netlist is at another block: refused": not run([kept], ram("X13_Y10" if site_of(kept) != "X13_Y10" else "X13_Y11", "LUT4")),
    "two RAMs at one block: refused": not run([kept], ram(site_of(kept), "LUT4") | ram(site_of(kept), "LUT4", bit=8)),
    "another control input: refused, whatever drives it": not verdict(kept, "DFF", "I9") and not verdict(slow, "LUT4", "I9"),
    "a pin: as a register": verdict(kept, None) and not verdict(drop, None),
    "two RAMs, one through a LUT, the other from a register on a replaced route: refused": not run([other, drop], ram(site_of(other), "LUT4") | ram(site_of(drop), "DFF", bit=8)),
    "two RAMs, both fine": run([other, kept2], ram(site_of(other), "LUT4") | ram(site_of(kept2), "DFF", bit=8)),
    "no RAM: nothing to say": not C.we_hold("t", {("a", "b"): "x"}),
    "no netlist: refused": bool(C.we_hold("no such design", {(kept[2], "M4K_LEFT_CONTROL_INPUT_X13_Y9_N0_I11"): "x"}))}
for k, v in checks.items():
    print("ok:  " if v else "FAIL:", k)
print("PASS" if all(checks.values()) else "FAIL")
sys.exit(not all(checks.values()))
