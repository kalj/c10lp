#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""#96: the places given out in front of a wide RAM (nextpnr/ramspread.py) are distinct and each has a certified way to a line its pin can use; and
nextpnr/twobuf.py leaves out LEs whose second output buffer leads nowhere (X14_Y13 LE0 and LE1, where PicoRV32's placement failed)."""
import json
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "nextpnr"))
if not os.path.exists(os.path.join(HERE, "out", "strict_switches_goald.json")):
    print("SKIP: no list of certified switches here (make strict-db)")
    sys.exit(0)
import ramspread  # noqa: E402
import twobuf  # noqa: E402

ok = True
for s, x in json.load(open(os.path.join(HERE, "out", "m9kram_strict.json")))["sites"].items():
    if not x["ready"] or x.get("wide", 9) < 32:
        continue
    pins = ["WE", *(f"D{i}" for i in range(32) if f"D{i}" in x["pins"])]
    ramspread.BUSY.clear()
    got = ramspread.places(x, pins, set())
    les = [tuple(v[0]) for v in got.values()]
    R = ramspread.ways(x["lines"])
    reach = all(any(le in R.get(int(ln), {}) for ln in x["pins"][p]) for p, le in zip(got, les))
    good = bool(got) and len(set(les)) == len(les) and "WE" not in got and reach
    print(f"  {s}: {len(got)} data pins, {len(set(les))} LEs: {'ok' if good else 'WRONG'}")
    ok &= good
w = twobuf.weak()
good = {0, 1} <= set(w["14,13"]) and 4 not in w["14,13"]      # buffers I1 and I3 get to 30 and 46 wires, I0 and I2 to 70,000
share = sum(map(len, w.values())) / (16 * len(w))
print(f"  X14_Y13: without two good buffers {w['14,13']}; of all LEs {share:.0%}: {'ok' if good and 0 < share < 0.5 else 'WRONG'}")
ok &= good and 0 < share < 0.5
print("PASS" if ok else "FAIL")
sys.exit(not ok)
