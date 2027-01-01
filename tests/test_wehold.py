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


def verdict(path: list, driver: str) -> bool:
    """Accepted?  path: wires from the LE to the block's line"""
    site = path[-1].split("LOCAL_INTERCONNECT_")[1].rsplit("_N0", 1)[0]
    hops = dict.fromkeys(zip(path, path[1:] + [f"M4K_LEFT_CONTROL_INPUT_{site}_N0_I11"]), "x")
    net = {"modules": {"t": {"cells": {"d": {"type": driver, "port_directions": {"Q": "output"}, "connections": {"Q": [7]}},
                                       "m": {"type": "M9K_RAM", "port_directions": {"WE": "input"}, "connections": {"WE": [7]}}}}}}
    with tempfile.NamedTemporaryFile("w", suffix=".json") as f:
        json.dump(net, f)
        f.flush()
        return not C.we_hold("t", hops, f.name)


kept, drop = (p.split("->") for p in (next(iter(R["kept"])), R["dropped"][0]))
slow = [kept[0], "C4_X12_Y8_N0_I3", kept[1], kept[2]]
checks = {
    "a route Quartus keeps": verdict(kept, "DFF"),
    "one it replaces": not verdict(drop, "DFF") and len(R["dropped"]) == 7,
    "a route nobody measured": not verdict(["LE_BUFFER_X1_Y1_N0_I1", *kept[1:]], "DFF"),
    "without a wire between": not verdict([kept[0], kept[2]], "DFF"),
    "over two wires": verdict(slow, "DFF"),
    "a LUT in front of the write enable": verdict(drop, "LUT4") and verdict([kept[0], kept[2]], "LUT4"),
    "no RAM: nothing to say": not C.we_hold("t", {("a", "b"): "x"}),
    "no netlist: refused": bool(C.we_hold("no such design", {(kept[2], "M4K_LEFT_CONTROL_INPUT_X13_Y9_N0_I11"): "x"}))}
for k, v in checks.items():
    print("ok:  " if v else "FAIL:", k)
print("PASS" if all(checks.values()) else "FAIL")
sys.exit(not all(checks.values()))
