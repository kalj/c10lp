#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""A design on the board clock by clock, against a simulation of its Verilog source (#96; needs version 2 of sketch/VidorTestBench).

  steptest.py TOP [--steps N] [--sim-only]     TOP: out/TOP.v (inputs K, A, B, C, D on the clock and D1..D4, output Q on D5), built with
                                               flow/design.py --strict and compared with Quartus's build (flow/ycheck.py)

The FPGA's clock is stopped before the load, so the design starts from its power-up state.  Then N times (default 48,000): set D1..D4, one clock
pulse, read D5.  The inputs are random and change every 1 to 200 steps.  The expected D5 is Icarus Verilog's simulation of the source; steps where
it gives x are counted and not compared.  Two loads with different inputs.
Controls: the board's answers must not match the simulation with other inputs, and the all-zero design holds D5 low before and after.
The file passes the gate first (gate.py through romalltest.gate_check: equal to Quartus's build, header sum included).
Being so slow, this says nothing about the design's speed."""
from __future__ import annotations

import json
import os
import random
import re
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping", "hwtests")]
OUT = os.path.join(HERE, "out")
CHUNK = 480                                              # steps per command (the sketch's limit)


def inputs(seed: int, n: int) -> list:
    """D1..D4 per step, as a number (bit 0 = D1)"""
    rnd, out = random.Random(seed), []
    while len(out) < n:
        out += [rnd.randrange(16)] * rnd.randint(1, 200)
    return out[:n]


def simulate(top: str, ins: list) -> str:
    """D5 after every pulse by Icarus Verilog: a string of 0, 1 and x"""
    head = re.search(rf"module\s+{top}\s*\((.*?)\)\s*;", open(os.path.join(OUT, f"{top}.v")).read(), re.S)[1]
    pins = ", ".join([".K(K)", ".Q(Q)"] + [f".{p}(d[{i}])" for i, p in enumerate("ABCD") if re.search(rf"\b{p}\b", head)])
    with tempfile.TemporaryDirectory() as td:
        open(f"{td}/in.hex", "w").write("\n".join(f"{v:x}" for v in ins) + "\n")
        open(f"{td}/tb.v", "w").write(f"""`timescale 1ns/1ps
module tb; reg K = 0; reg [3:0] v [0:{len(ins) - 1}]; reg [3:0] d = 0; wire Q; integer i;
  {top} dut ({pins});
  initial begin $readmemh("{td}/in.hex", v);
    for (i = 0; i < {len(ins)}; i = i + 1) begin d = v[i]; #10 K = 1; #10 K = 0; #10 $write("%b", Q); end
    $display(""); $finish; end
endmodule
""")
        subprocess.run(["iverilog", "-g2012", "-s", "tb", "-o", f"{td}/tb", f"{td}/tb.v", os.path.join(OUT, f"{top}.v")], check=True)
        out = subprocess.run(["vvp", "-n", f"{td}/tb"], check=True, capture_output=True, text=True).stdout
    got = max(out.split("\n"), key=len).strip()
    if len(got) != len(ins):
        raise SystemExit(f"simulation: {len(got)} answers for {len(ins)} steps")
    return got


def compare(got: str, want: str) -> tuple:
    """(steps compared, steps that differ, the first one)"""
    known = [i for i, w in enumerate(want) if w in "01"]
    bad = [i for i in known if got[i] != want[i]]
    return len(known), len(bad), bad[0] if bad else None


def main() -> int:
    a = sys.argv[1:]
    n = int(a[a.index("--steps") + 1]) if "--steps" in a else 48000
    top = next(x for i, x in enumerate(a) if not x.startswith("--") and (not i or a[i - 1] != "--steps"))
    t0, runs = time.time(), []
    for seed in (1, 2):
        ins = inputs(seed, n)
        runs.append((seed, ins, simulate(top, ins)))
        w = runs[-1][2]
        print(f"  simulation {seed}: {n} steps, D5 is 1 in {w.count('1')}, 0 in {w.count('0')}, unknown in {n - w.count('0') - w.count('1')}; "
              f"it changes {sum(x != y for x, y in zip(w, w[1:]))} times", flush=True)
    known, differ, _ = compare(runs[0][2], runs[1][2])
    print(f"  the two simulations differ in {differ} of {known} steps (so wrong answers show)  ({time.time() - t0:.0f} s)")
    if not differ:
        raise SystemExit("STOP: D5 doesn't depend on the inputs: the control can't work")
    if "--sim-only" in a:
        return 0
    import hwtest
    import romalltest
    sha = romalltest.gate_check(top)
    bench = hwtest.Bench("/dev/ttyACM0")
    who = bench.cmd("?")
    if not who.startswith("vidor-testbench 2"):
        raise SystemExit(f"STOP: needs version 2 of the sketch, the board says {who!r}")

    def stop(why):
        bench.cmd("I")
        bench.cmd("K 1")
        raise SystemExit(f"STOP: {why}")

    def ok(c):
        if bench.cmd(c) != "ok":
            stop(f"the test bench refused {c[:20]!r}")

    def load(name, clock):
        ok("I")
        ok(f"K {clock}")
        rc, _ = hwtest.run(["openFPGALoader", "-c", "usb-blaster", os.path.join(OUT, name)], False)
        if rc:
            stop(f"load failed (exit {rc}) for {name}")

    def control():
        load("lo_quartus_0000.rbf", 1)
        ok("A")
        if any(bench.read(ds)[0] == "h" for ds in hwtest.COMBOS4):
            stop("the all-zero control did not hold D5 low")
        ok("I")
        print("  control: D5 low", flush=True)

    log, good = {"file": f"ypnr_{top}.rbf", "sha256": sha, "steps": n, "runs": []}, True
    control()
    for k, (seed, ins, want) in enumerate(runs):
        load(f"ypnr_{top}.rbf", 0)
        ok("A")
        got = ""
        for i in range(0, n, CHUNK):
            part = ins[i:i + CHUNK]
            r = bench.cmd("T " + "".join(f"{v:x}" for v in part), 5.0)
            if len(r) != len(part) or set(r) - {"0", "1"}:
                stop(f"bad answer at step {i}: {r[:40]!r}")
            got += r
            seen = bench.cmd("R").split("=")[2]          # the inputs as they are on the pins
            if seen != "".join(str(part[-1] >> b & 1) for b in range(4)):
                stop(f"D1..D4 read back {seen}, driven {part[-1]:04b} (D4..D1)")
        c, bad, first = compare(got, want)
        _, other, _ = compare(got, runs[1 - k][2])
        good &= bad == 0 and c > 0 and other > 0
        log["runs"].append({"inputs": seed, "compared": c, "different": bad, "first": first, "different from the other inputs' simulation": other})
        print(f"  load {k + 1}: {c - bad} of {c} steps right{'' if first is None else f', first wrong at step {first}'}; "
              f"{other} differ from the simulation with other inputs (control)", flush=True)
    control()
    log["result"], log["when"] = "PASS" if good else "FAIL", time.strftime("%Y-%m-%dT%H:%M:%S%z")
    json.dump(log, open(os.path.join(OUT, f"steptest_{top}.json"), "w"), indent=1)
    print(f"{log['result']} ({time.time() - t0:.0f} s)")
    return 0 if good else 1


if __name__ == "__main__":
    sys.exit(main())
