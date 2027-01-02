#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""#56: with C10LP_ENTRY56=1 no switch taken out of the entry (docs/goal_d/e56_cut.json.gz) is certified by the entry, and every switch the flag adds
is one the entry lists.  Found 1 January 2027: an entry's key counted wherever Quartus is seen to use the switch."""
import gzip
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping", "nextpnr")]
os.chdir(HERE)
os.environ["C10LP_GOALD"] = "1"


cut = json.load(gzip.open("docs/goal_d/e56_cut.json.gz"))["cut"]
listed = sorted(h for h in json.load(open("out/entry56_codes.json")) if not h.startswith("_"))

if len(sys.argv) > 1:                                    # one table per process: the loaded files are shared within one
    import certify
    import switchmodel
    st = certify.Strict(switchmodel.Model())
    keys = json.load(open("out/entry56_keys.json"))["keys"]
    print(json.dumps({"ok": [h for h in cut + listed if not st.status(*h.split("->")).startswith("not")], "keys": [k for k in keys if k in st.csol],
                      "wide": [k for k in keys if st.exists.get(k) != {tuple(p) for p in keys[k]["die_positions_routed"]}]}))
    sys.exit(0)

# #71 / #78 (on by default), the near miss of 1 January 2027 (docs/goal_d/FLAWS.md): a key that only the entries have counts at the positions of the PIPs
# they list, and nowhere else.  Which keys other sources have too: a table with both entries off
if os.environ.get("E7178"):
    import certify
    import switchmodel
    st = certify.Strict(switchmodel.Model())
    own = certify.Strict.entry_positions()
    names = [n for n in ("entry71", "entry78") if n in switchmodel.entries()]
    keys = {k: e for n in ("entry71", "entry78") for k, e in json.load(open(f"out/{n}_keys.json"))["keys"].items()}
    here = {k: {tuple(p) for p in own.get(k, ())} | {tuple(p) for p in keys[k].get("die_positions_routed", ())} for k in keys} if names else {}
    print(json.dumps({"keys": [k for k in keys if k in st.csol], "wide": [k for k in here if set(st.exists.get(k, ())) - here[k]]}))
    sys.exit(0)

on, off = (json.loads(subprocess.run([sys.executable, __file__, "child"], env=dict(os.environ, C10LP_ENTRY56=f), capture_output=True, text=True,
                                     check=True).stdout.splitlines()[-1]) for f in "10")
new = set(on["ok"]) - set(off["ok"])
back, n, wide = sorted(new & set(cut)), len(new & set(listed)), set(on["wide"]) - set(off["keys"])
print(f"{len(cut)} switches cut, {len(back)} certified by the flag {back[:3]}; keys only the entry has with other positions than listed: {len(wide)}; listed switches the flag adds: {n}")
good = not back and not wide and n > 7000
on7, off7 = (json.loads(subprocess.run([sys.executable, __file__], env=dict(os.environ, C10LP_ENTRY71=f, C10LP_ENTRY78=f, E7178="1"), capture_output=True,
                                       text=True, check=True).stdout.splitlines()[-1]) for f in "10")
only, wide7 = set(on7["keys"]) - set(off7["keys"]), set(on7["wide"]) - set(off7["keys"])
print(f"#71 / #78: {len(only)} keys only the entries have, {len(wide7)} of them count at positions not listed {sorted(wide7)[:3]}")
good &= not wide7 and len(only) > 5000
print("PASS" if good else "FAIL")
sys.exit(not good)
