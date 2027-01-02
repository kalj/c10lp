#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""The commands of sketch/VidorTestBench version 2 against known answers, with out/ypnr_ftick.rbf (examples/ftick.v: D5 toggles at 48 MHz / 2^8, 2^11,
2^14 or 2^17 by D1 and D2; D3 = 1 holds it low), gated as every file.  F: the frequency (the SAMD21's own clock is both the FPGA's clock and the
ruler, so the answer is exact but for one edge and the microseconds).  P: a driven pin, low and high.  C and T: the same step reached in two ways must
give the simulation's answers.  Refusals: wrong commands."""
from __future__ import annotations

import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping", "hwtests")]
import hwtest  # noqa: E402
import romalltest  # noqa: E402
import steptest  # noqa: E402


def main() -> int:
    romalltest.gate_check("ftick")
    b, ok = hwtest.Bench("/dev/ttyACM0"), True

    def check(what, got, good):
        nonlocal ok
        ok &= bool(good)
        print(f"  {'ok   ' if good else 'WRONG'} {what}: {got}", flush=True)

    def load(name, clock):
        for c in ("I", f"K {clock}"):
            if b.cmd(c) != "ok":
                raise SystemExit(f"STOP: {c} refused")
        rc, _ = hwtest.run(["openFPGALoader", "-c", "usb-blaster", os.path.join(HERE, "out", name)], False)
        if rc:
            raise SystemExit(f"STOP: load failed (exit {rc}) for {name}")
        b.cmd("A")
    load("lo_quartus_0000.rbf", 1)
    if any(b.read(ds)[0] == "h" for ds in hwtest.COMBOS4):
        b.cmd("I")
        raise SystemExit("STOP: the all-zero control did not hold D5 low")
    check("all-zero design, pulls", r := b.cmd("P"), r == "pull=00")
    check("all-zero design, edges", r := b.cmd("F 100", 5), r == "edges=none")
    load("ypnr_ftick.rbf", 1)
    for a, k in enumerate((8, 11, 14, 17)):
        b.cmd(f"S {a & 1}{a >> 1}00")
        r = b.cmd("F 1000", 5)
        n, us = (int(x.split("=")[1]) for x in r.split())
        want = 48 * us / 2 ** k
        check(f"48 MHz / 2^{k} = {48e6 / 2 ** k:.1f} Hz", f"{r}, expected {want:.1f} edges", abs(n - want) <= 2 + want * 1e-4)
    b.cmd("S 0010")
    check("held, edges", r := b.cmd("F 100", 5), r == "edges=none")
    for k in range(6):                                   # the first sketch of 2 January hung here: a count after the pin had stopped
        b.cmd(f"S {k & 1}0{k >> 1 & 1}0")
        r = b.cmd("F 50", 5)
        check(f"again, held {k >> 1 & 1}", r, (r == "edges=none") == bool(k >> 1 & 1) and "err" not in r)
    b.cmd("S 0010")
    check("held, pulls", r := b.cmd("P"), r == "pull=00")
    check("T with the clock running", r := b.cmd("T 0"), r == "err")
    load("ypnr_ftick.rbf", 0)
    ins = [0] * 1400
    want = steptest.simulate("ftick", ins)
    check("sketch's answer to ?", r := b.cmd("?"), r.startswith("vidor-testbench 2") and r.endswith("clock=stop"))
    b.cmd("S 0000")
    check("C 500", r := b.cmd("C 500"), r == "ok")
    got = "".join(b.cmd("T " + "0" * 300, 5) for _ in range(3))
    check("then T: steps 501 to 1400 as simulated", f"{sum(x == y for x, y in zip(got, want[500:]))} of 900", got == want[500:])
    check("the same one step off (control)", f"{sum(x != y for x, y in zip(got, want[499:]))} differ", got != want[499:1399])
    while b.cmd("T 0") != "1":
        pass
    check("driven high, pulls", r := b.cmd("P"), r == "pull=11")
    for c in ("T 0x", "T " + "0" * 481, "C 0", "K 2", "F 0"):
        check(f"refused: {c[:8]}", r := b.cmd(c), r == "err")
    b.cmd("I")
    b.cmd("K 1")
    print("PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
