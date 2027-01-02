#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""#106 (Kepler, 1 January 2027): a RAM switch that no identical design has used and that has no released input on its wire to compare with is not
certified; with C10LP_RAM_UNSEEN=1 it is, under another fingerprint.  Every other RAM switch is certified either way, and every pin keeps a line."""
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping", "nextpnr")]
os.chdir(HERE)
os.environ.update(C10LP_GOALD="1", C10LP_RAM106="1")
import tablefp  # noqa: E402

codes = [h for h in json.load(open("out/entry106ram_codes.json")) if not h.startswith("_")]
if len(sys.argv) > 1:
    import certify
    import switchmodel
    st = certify.Strict(switchmodel.Model())
    print(json.dumps([h for h in codes if not st.status(*h.split("->")).startswith("not")]))
    sys.exit(0)
ok = {}
for f in ("0", "1"):
    r = subprocess.run([sys.executable, __file__, "child"], env=dict(os.environ, C10LP_RAM_UNSEEN=f), capture_output=True, text=True, check=True)
    ok[f] = set(json.loads(r.stdout.splitlines()[-1]))
held, seen = tablefp.ram_held({**os.environ, "C10LP_RAM_UNSEEN": "0"}), set(json.load(open("out/entry106ram_seen.json"))["seen"])
import m9ksites  # noqa: E402

line = lambda s, ln: f"LOCAL_INTERCONNECT_{s}_N0_I{ln}"  # noqa: E731
routable, routable_wide = [], []
for s, x in json.load(open("out/m9kram_strict.json"))["sites"].items():
    way = {ln: any(f"{u}->{line(s, ln)}" not in held for u in us) for ln, us in x["lines"].items()}
    we = f"M4K_LEFT_CONTROL_INPUT_{s}_N0_I11"
    pins = {p: [ln for ln in c if way[str(ln)] and (p != "WE" or f"{line(s, ln)}->{we}" not in held and m9ksites.we_line_ok(s, ln))] for p, c in x["pins"].items()}
    routable.append(bool(m9ksites.match({p: c for p, c in pins.items() if p[0] != "D" or int(p[1:]) < 9})))                                # 512 x 9
    routable_wide.append(bool(m9ksites.match({p: c for p, c in pins.items() if p not in ("A0", "B0")})))         # #96: the widest, address bits on pins 1-8
checks = {
    "no held switch is certified": held and not ok["0"] & held,
    "nothing seen is held": not held & seen,
    "exactly the held ones come with C10LP_RAM_UNSEEN=1": ok["1"] - ok["0"] == held and not ok["0"] - ok["1"],
    "every pin keeps a line of its own": all(routable) and len(routable) == 6,
    "and in the widest RAM of each position too": all(routable_wide) and len(routable_wide) == 6,
    "the write enable's fastest line is left out, at X13 only": [s for s in ("X13_Y9", "X13_Y10", "X13_Y11", "X25_Y9") if not m9ksites.we_line_ok(s, 18)]
                                                               == ["X13_Y9", "X13_Y10", "X13_Y11"] and m9ksites.we_line_ok("X13_Y9", "20"),
    "the setting is in the fingerprint": tablefp.fingerprint({**os.environ, "C10LP_RAM_UNSEEN": "1"}) != tablefp.fingerprint({**os.environ}),
    "with RAM turned off nothing is held": not tablefp.ram_held({"C10LP_GOALD": "1", "C10LP_RAM106": "0"}),
    "RAM is on by default": tablefp.ram_held({"C10LP_GOALD": "1"}) == held}
print(f"{len(codes)} RAM switches, {len(held)} held, {len(ok['0'])} certified")
for k, v in checks.items():
    print("ok:  " if v else "FAIL:", k)
print("PASS" if all(checks.values()) else "FAIL")
sys.exit(not all(checks.values()))
