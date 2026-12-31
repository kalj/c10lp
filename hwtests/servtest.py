#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""#96: SERV, a RISC-V processor, on the board.

  servtest.py [--gate-only] TOP     TOP: `bench/mkserv.py --board TOP 8 path/to/serv`, built with flow/design.py --strict

The CPU does 1,000 rounds of an xorshift32 generator mixed with pins D2..D4, adds the values up with the carry, and hands out the 32-bit sum on D5, one bit
per pulse on D1; then the next 1,000 rounds.  The words are compared with a model of the program in Python (mkserv.board_words).  Two loads of
the file, 12 words each with every setting of D2..D4 the program allows (not all high: all four pins high are the CPU's reset), then a reset
by the pins and the first words again.  Control: the model with one setting of the pins changed must not match.
The file is first compared with Quartus's build of the same netlist (gate.py, header sum included); the all-zero design runs before and after:
D5 must read low.  Stops on a failed load, on inputs that don't read back as driven, and on a control that isn't low."""
from __future__ import annotations

import json
import os
import sys
import time

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping", "hwtests", "bench")]
import hwtest  # noqa: E402
import mkserv  # noqa: E402

OUT = os.path.join(HERE, "out")
PINS = [0, 2, 4, 6, 8, 10, 12, 0, 12, 2, 8, 6]           # D2..D4 as bits 1..3, per word


def main() -> int:
    import romalltest
    top = [a for a in sys.argv[1:] if not a.startswith("--")][0]
    sha = romalltest.gate_check(top)
    if "--gate-only" in sys.argv:
        return 0
    bench = hwtest.Bench("/dev/ttyACM0")
    bench.cmd("I")

    def stop(why):
        bench.cmd("I")
        raise SystemExit(f"STOP: {why}")

    def load(name):
        bench.cmd("I")
        rc, _ = hwtest.run(["openFPGALoader", "-c", "usb-blaster", os.path.join(OUT, name)], False)
        if rc:
            stop(f"load failed (exit {rc}) for {name}")

    def read(a, p) -> int:
        ds = (a, p >> 1 & 1, p >> 2 & 1, p >> 3 & 1)
        d5, seen = bench.read(ds)
        if seen != "".join(map(str, ds)):
            stop(f"D1..D4 read back {seen}, driven {ds}")
        return int(d5 == "h")

    def control():
        load("lo_quartus_0000.rbf")
        bench.cmd("A")
        if any(bench.read(ds)[0] == "h" for ds in hwtest.COMBOS4):
            stop("the all-zero control did not hold D5 low")
        bench.cmd("I")
        print("  control: D5 low", flush=True)

    def words(pins):
        """from the reset (all pins high) on"""
        read(1, 14)
        out = []
        read(0, pins[0])
        for k in range(len(pins)):
            time.sleep(0.05)                             # 1,000 rounds take under 30 ms
            w = 0
            for b in range(32):
                p = pins[min(k + (b == 31), len(pins) - 1)]                  # the next word's pins are set before the last pulse
                w |= read(0, p) << b
                read(1, p)
            read(0, p)
            out.append(w)
        return out

    log, ok = {"file": f"ypnr_{top}.rbf", "sha256": sha, "pins": PINS, "runs": []}, True
    want, wrong = mkserv.board_words(PINS), mkserv.board_words([2] + PINS[1:])
    t0 = time.time()
    control()
    for run, (what, pins) in enumerate((("load 1", PINS), ("load 2", PINS), ("reset by the pins", PINS[:4]))):
        if run < 2:
            load(f"ypnr_{top}.rbf")
            bench.cmd("A")
        got = words(pins)
        right = sum(a == b for a, b in zip(got, want))
        other = sum(a == b for a, b in zip(got, wrong))
        ok &= right == len(pins) and not other
        log["runs"].append({"what": what, "words": [f"{x:08x}" for x in got], "right": right, "equal to the wrong model": other})
        print(f"  {what}: {right} of {len(pins)} words right, {other} equal to the model with one pin setting changed: {' '.join(f'{x:08x}' for x in got)}", flush=True)
    control()
    log["result"] = "PASS" if ok else "FAIL"
    log["when"] = time.strftime("%Y-%m-%dT%H:%M:%S%z")
    json.dump(log, open(os.path.join(OUT, f"servtest_{top}.json"), "w"), indent=1)
    print(f"{log['result']} ({time.time() - t0:.0f} s)")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
