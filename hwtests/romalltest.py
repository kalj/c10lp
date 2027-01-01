#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""#106, criterion 7 and condition A8 on the board.

  romalltest.py [--gate-only] all:TOP ... small:TOP ... ram:TOP ...

  all:TOP    examples/romall.v under the name TOP: every one of the 4608 contents bits read back, twice; the block's output before the first
             clock edge after configuration (expected 0) and, as the control, before the second (word 0, all ones), after each of 5 loads
  small:TOP  examples/rom.v under the name TOP: a ROM of 16 words, whose five upper address pins stay unconnected and read 1:
             all 16 addresses, 3 readings each
  ram:TOP    examples/ramall.v under the name TOP (RAM, in development): the contents from the configuration, 4608 bits; then 512 random words
             written, and after each the old word as the block read it on the writing edge; then all the new ones; then a new load: the first
             contents again.  Control: the new words must not match the old ones (about half the bits differ)

Each file is first compared with Quartus's build of the same netlist (gate.py, header sum included, as romtest.py).  The all-zero design runs before
and after each file: D5 must read low.  Stops on a failed load, on inputs that don't read back as driven, and on a control that isn't low."""
from __future__ import annotations

import hashlib
import json
import os
import random
import sys
import time

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping", "hwtests")]
import hwtest  # noqa: E402

OUT = os.path.join(HERE, "out")
hexfile = lambda n: [int(w, 16) for w in open(os.path.join(HERE, "examples", n)).read().split()]  # noqa: E731


def gate_check(top: str) -> str:
    import explain as E
    import gate
    import rcfforce as F
    import tpatch
    import xdev
    import ycheck
    tpl, _extra = ycheck.fresh_template(top)
    if not os.path.isdir(os.path.join(HERE, "templates", tpl)):
        raise SystemExit(f"STOP: no template {tpl}: run flow/ycheck.py out/{top}.json {top} --timing --fresh first")
    ref = F.Project(tpatch.job(tpl, [m for _, m in xdev.tpl_luts(tpl)]), E.ROOT).base_rbf
    ours = open(os.path.join(OUT, f"ypnr_{top}.rbf"), "rb").read()
    cells = sorted(E.core_diff(ref, ours))
    errs = gate.check(ref, ours, [], extra_cells=cells, header_ref=gate.xcheck_ref(ours, top))
    if errs:
        raise SystemExit(f"STOP: gate refuses {top}: {errs}")
    whole = ycheck.whole_file(ours, open(os.path.join(OUT, f"quartus_{top}_forced.rbf"), "rb").read())
    if whole:
        raise SystemExit(f"STOP: {top} isn't identical to Quartus's build with our routing: {whole}")
    sha = hashlib.sha256(ours).hexdigest()[:16]
    print(f"{top} ({sha}): gate PASS, identical to Quartus's build with our routing except the RCF-mode bit", flush=True)
    return sha


def main() -> int:
    jobs = [a.split(":") for a in sys.argv[1:] if ":" in a]
    shas = {top: gate_check(top) for _kind, top in jobs}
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

    def read(*ds) -> int:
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

    def rewind():
        read(0, 1, 0, 0)
        read(0, 0, 0, 0)

    def step():
        if bench.cmd("S 1000") != "ok":
            stop("the bench refused S")
        time.sleep(0.001)

    def nine(c, d) -> int:
        """The nine bits of the word that C, D select."""
        rewind()
        v = 0
        for b in range(9):
            v |= read(0, 0, c, d) << b
            if b < 8:
                step()
                read(0, 0, 0, 0)
        return v

    log, ok = {}, True
    for kind, top in jobs:
        t0 = time.time()
        control()
        rec = log[top] = {"sha256": shas[top], "kind": kind}
        if kind == "all":
            words, rec["power-up"] = hexfile("romall.hex"), []
            for _ in range(5):
                load(f"ypnr_{top}.rbf")
                bench.cmd("A")
                rec["power-up"].append([nine(1, 0), nine(1, 1)])
            good = all(p == [0, words[0]] for p in rec["power-up"])
            print(f"  {top}: output before the first / the second clock edge, 5 loads: {rec['power-up']} "
                  f"(expected [0, {words[0]}]) -> {'ok' if good else 'NOT AS EXPECTED'}", flush=True)
            rec["wrong bits"] = []
            for _pass in range(2):
                rewind()
                for w in range(512):
                    for b in range(9):
                        if read(0, 0, 0, 0) != words[w] >> b & 1:
                            rec["wrong bits"].append([_pass, w, b])
                        step()
                # after the last bit the address is back at word 0
                if read(0, 0, 0, 0) != words[0] & 1:
                    rec["wrong bits"].append([_pass, "wrap", 0])
            good &= not rec["wrong bits"]
            print(f"  {top}: {2 * 4608 - sum(x[1] != 'wrap' for x in rec['wrong bits'])} of {2 * 4608} bit readings right", flush=True)
        elif kind == "ram":
            words = hexfile("ramall.hex")
            rnd = random.Random(shas[top])
            new = [rnd.randrange(512) for _ in range(512)]
            wrong = rec["wrong bits"] = {}

            def every(name, want):
                rewind()
                bad = wrong[name] = []
                for w in range(512):
                    for b in range(9):
                        if read(0, 0, 0, 0) != want[w] >> b & 1:
                            bad.append([w, b])
                        step()
                print(f"  {top}: {name}: {4608 - len(bad)} of 4608 bits right, {time.time() - t0:.0f} s", flush=True)
            load(f"ypnr_{top}.rbf")
            bench.cmd("A")
            every("contents from the configuration", words)
            rewind()
            bad = wrong["the old word, read on the writing edge"] = []
            for w in range(512):
                for b in range(9):
                    read(0, 0, 1, new[w] >> b & 1)
                    step()
                for b in range(9):
                    if read(0, 0, 0, 1) != words[w] >> b & 1:
                        bad.append([w, b])
                    step()
            print(f"  {top}: the old word, read on the writing edge: {4608 - len(bad)} of 4608 bits right, {time.time() - t0:.0f} s", flush=True)
            every("the new contents", new)
            load(f"ypnr_{top}.rbf")
            bench.cmd("A")
            every("contents after a new load", words)
            rec["control, bits that differ between old and new"] = sum((x ^ y).bit_count() for x, y in zip(words, new))
            good = not any(wrong.values()) and rec["control, bits that differ between old and new"] > 2000
        else:
            words, right = hexfile("rom.hex"), 0
            load(f"ypnr_{top}.rbf")
            bench.cmd("A")
            for ds in hwtest.COMBOS4:
                w = words[ds[0] << 3 | ds[1] << 2 | ds[2] << 1 | ds[3]]
                right += all(read(*ds) == (w ^ w >> 1) & 1 for _ in range(3))
            rec["addresses right"], good = right, right == 16
            print(f"  {top}: {right} of 16 addresses right", flush=True)
        rec["pass"] = good
        ok &= good
        bench.cmd("I")
        control()
        print(f"  {top}: {'PASS' if good else 'FAIL'}, {time.time() - t0:.0f} s", flush=True)
    p = os.path.join(OUT, time.strftime("romalltest_%Y%m%d_%H%M%S.json"))
    json.dump(log, open(p, "w"), indent=1)
    print(f"{'PASS' if ok else 'FAIL'}; log {p}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
