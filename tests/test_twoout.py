#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""#47: flow/twoout.py finds, in the design as built, an LE whose LUT output leaves it while its register is in use, names its ways out, and refuses one
that no identical design shows.  A LUT read only by its own register isn't one; a RAM's pin counts as a reader."""
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "flow"))
import twoout  # noqa: E402

ok = True
LUT = {"F": "output"}
with tempfile.TemporaryDirectory() as td:
    def found(routing, reader, d=5, le=6):
        cells = {"le0": dict(type="LUT4", attributes={"NEXTPNR_BEL": f"X3Y4/LE{le}_LUT"}, port_directions=LUT, connections={"F": [5]}), "r_le0": dict(type="DFF", port_directions={"D": "input", "Q": "output"}, connections={"D": [d], "Q": [6]})}
        if reader:
            cells["x"] = dict(type=reader, port_directions={"P": "input"}, connections={"P": [5]})
        side, routed = os.path.join(td, "s.json"), os.path.join(td, "r.json")
        json.dump({"design": {"le0": {"registered": True, "net": "n5", "q": "n6", "inputs": {}}}}, open(side, "w"))
        json.dump({"modules": {"t": {"cells": cells, "netnames": {"n5": {"bits": [5], "attributes": {"ROUTING": routing}}}}}}, open(routed, "w"))
        f = twoout.cells(side, routed)
        return f.get("le0", (None,))[0], bool(twoout.refused(f))
    a, b, ll = "X3Y4/BUF0;X3Y4/BUF0/LE0_F;1", "X3Y4/BUF1;X3Y4/BUF1/LE0_F;1", "X3Y4/LL0;X3Y4/LL0/LE0_F;1"
    for what, args, want in (("only its register", (a, None), (None, False)), ("read by a LUT, even buffer", (a, "LUT4"), (("even buffer",), False)),
                             ("read by a RAM, odd buffer", (b, "M9K_RAM"), (("odd buffer",), False)), ("local line", (ll, "LUT4"), (("local line",), False)),
                             ("both buffers", (a + ";" + b, "LUT4"), (("even buffer", "odd buffer"), False)),
                             ("even buffer and local line", (a + ";" + ll, "M9K_RAM"), (("even buffer", "local line"), False)),
                             ("the register fed from elsewhere", (a, "LUT4", 7), (("even buffer", twoout.ELSEWHERE), True)),
                             ("two ways at an LE where no design shows them", (a + ";" + b, "LUT4", 5, 15), (("even buffer", "odd buffer"), True)),
                             ("one way at LE13, where no design shows it", (a, "LUT4", 5, 13), (("even buffer",), True)),
                             ("all three ways", (a + ";" + b + ";" + ll, "LUT4"), (("even buffer", "local line", "odd buffer"), True)), ("read, no way out", ("", "LUT4"), ((), True))):
        got = found(*args)
        ok &= got == want
        print(f"  {what}: {got}: {'ok' if got == want else 'WRONG, expected ' + str(want)}")
les = {}
for (ways, le), k in twoout.seen().items():
    les.setdefault(ways, set()).add(le)
where = len(les) == 6 and all(v == {*range(13), 14} for v in les.values())
print(f"  the evidence files: {len(les)} ways or pairs of ways, each at LE 0 to 12 and 14: {'ok' if where else 'WRONG: ' + str(les)}")
ok &= where
print("PASS" if ok else "FAIL")
sys.exit(not ok)
