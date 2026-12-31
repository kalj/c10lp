#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""npnr_io.py with a stand-in for nextpnr: a route that meets the target wins as before; one that only misses it is used, the fastest one,
if nothing else is found, and not below C10LP_SLOW_OK; the estimate before routing decides nothing."""
import importlib.util
import json
import os
import sys
import tempfile
import types

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "nextpnr")]
spec = importlib.util.spec_from_file_location("npnr_io", os.path.join(HERE, "nextpnr", "npnr_io.py"))
N = importlib.util.module_from_spec(spec)
spec.loader.exec_module(N)
ok = True


def case(what, speeds, want, before=300.0, floor=60.0, size=0, runs=None):
    """speeds: {(router, seed): MHz, None if it doesn't route}; want: the run used, or None; size: the design's connections;
    runs: the routers tried"""
    global ok
    with tempfile.TemporaryDirectory() as td:
        N.OUT, N.SLOW_OK, used, tried = td, floor, [], []

        def run(cmd, log, env, timeout=900, caps=None):
            opt = lambda k: cmd[cmd.index(k) + 1]  # noqa: E731
            key = (opt("--router") if "--router" in cmd else "place", int(opt("--seed")))
            tried.append(key)
            if size > 600 and key[0] == "router1" and (caps or [""])[-1] != "600":
                raise SystemExit("FAIL: router1 without its short cap on a large design")
            mhz = speeds.get(key)
            line = lambda v: f"Info: Max frequency for clock 'n2': {v:.2f} MHz ({'PASS' if v >= 100 else 'FAIL'} at 100.00 MHz)\n"  # noqa: E731
            open(log, "w").write(line(before) + (line(mhz) if mhz else "ERROR: no route\n"))
            if mhz:
                open(opt("--write"), "w").write(json.dumps(key))
            return 0 if mhz and (mhz >= 100 or "--timing-allow-fail" in cmd) else 1

        def done(cmd, *a, **k):
            used.append(tuple(json.load(open(cmd[2]))))
            return types.SimpleNamespace(returncode=0)
        N.run, N.subprocess = run, types.SimpleNamespace(run=done)
        net = os.path.join(td, "x.json")
        json.dump({"modules": {"x": {"cells": {"c": {"port_directions": {"A": "input"}, "connections": {"A": list(range(2, 2 + size))}}}}}}, open(net, "w"))
        json.dump({}, open(net.replace(".json", "_regions.json"), "w"))
        sys.argv = ["npnr_io.py", net, net, "x", "--region", "1,1,2,2", "--seeds", "2", "--rounds", "2" if size else "1"]
        rc = N.main()
        good = used == ([want] if want else []) and (rc == 0) == bool(want) and not [f for f in os.listdir(td) if f.endswith(".slow")]
        good &= runs is None or sorted(tried) == sorted(runs)
        ok &= good
        print(f"{'ok:  ' if good else 'FAIL:'} {what}: {used}")


R1, R2 = "router1", "router2"
case("one meets the target", {(R1, 1): 80, (R1, 2): 120}, (R1, 2))
case("router2 meets it", {(R1, 1): 80, (R2, 3): 101}, (R2, 3))
case("only the estimate before routing misses it", {(R1, 2): 120}, (R1, 2), before=50.0)
case("none does: the fastest", {(R1, 1): 70, (R2, 2): 86, (R2, 4): 61}, (R2, 2))
case("equal speeds: the first in order", {(R2, 3): 86, (R2, 2): 86, (R2, 4): 86}, (R2, 2))
case("all too slow", {(R1, 1): 47, (R2, 2): 59}, None)
case("switched off", {(R1, 1): 95}, None, floor=0.0)
case("nothing routes", {}, None)
case("large: router2 on the seeds, a slow route ends it after the round", {(R2, 1): 70, (R1, 1): 200}, (R2, 1), size=601, runs=[(R2, 1), (R2, 2)])
case("large: one that meets the target", {(R2, 2): 120}, (R2, 2), size=601, runs=[(R2, 1), (R2, 2)])
case("large: router1 after it, which can route it", {(R1, 3): 110}, (R1, 3), size=601, runs=[(R2, 1), (R2, 2)] + [(R1, k) for k in (1, 2, 3, 4)])
case("large: too slow doesn't end it", {(R2, 1): 40}, None, size=601)
case("600 connections: router1 first, as before", {(R1, 1): 120, (R2, 1): 150}, (R1, 1), size=600, runs=[(R1, 1), (R1, 2)])
print("PASS" if ok else "FAIL")
sys.exit(0 if ok else 1)
