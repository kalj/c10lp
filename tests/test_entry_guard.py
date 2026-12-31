#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""lib/switchmodel.guard_entry (#74, Kepler's release condition): the edge entry loads only as it was reviewed.  A changed file, a
missing record, a record without its lists or a released hold: SystemExit.  And with the entry on, the certifier refuses each switch
the review held (in the runs ev2 and ev3 nothing enforced the holds: three were used), but not their neighbours."""
import copy
import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping", "nextpnr")]
OUT = os.path.join(HERE, "out")
import switchmodel as S  # noqa: E402

ok, NM = True, "entry74"
FILES = [f"{NM}_{w}.json" for w in ("codes", "keys", "seen", "base")] + ["assoc_hold.json"]


def check(name, cond, info=""):
    global ok
    ok &= bool(cond)
    print(("ok:   " if cond else "FAIL: ") + name + ("" if cond else f"  {info}"))


def loads(td) -> str:
    S.guard_entry.cache_clear()
    try:
        S.guard_entry(NM, td)
        return ""
    except SystemExit as e:
        return str(e) or "stopped"


base = json.load(open(os.path.join(OUT, f"{NM}_base.json")))
holds = json.load(open(os.path.join(OUT, "assoc_hold.json")))
check("the committed entry loads", loads(OUT) == "", loads(OUT))
check("its record names the three files and five held switches", set(base["files"]) == set(FILES[:3]) and len(base["held"]) == 5, base.get("held"))
with tempfile.TemporaryDirectory() as td:
    def put(f, obj):
        json.dump(obj, open(os.path.join(td, f), "w"))
    for f in FILES:
        shutil.copy(os.path.join(OUT, f), td)
    check("a copy loads", loads(td) == "", loads(td))
    for f in FILES[:3]:
        with open(os.path.join(td, f), "a") as fh:
            fh.write(" ")
        check(f"{f} changed: refused", "isn't the reviewed file" in loads(td), loads(td))
        shutil.copy(os.path.join(OUT, f), td)
    h = copy.copy(holds)
    for x in base["held"]:
        h["held"] = {k: v for k, v in holds["held"].items() if k != x}
        put("assoc_hold.json", h)
        check(f"{x} not held: refused", x in loads(td), loads(td))
    put("assoc_hold.json", holds)
    for k in ("files", "held"):
        put(f"{NM}_base.json", {a: b for a, b in base.items() if a != k})
        check(f"a record without '{k}': refused", "names no files" in loads(td), loads(td))
    os.remove(os.path.join(td, f"{NM}_base.json"))
    check("no record: refused", "is missing" in loads(td), loads(td))
    shutil.copy(os.path.join(OUT, f"{NM}_base.json"), td)
    check("... and it loads again with everything back", loads(td) == "", loads(td))
near = "C4_X6_Y0_N0_I34->LOCAL_INTERCONNECT_X6_Y0_N0_I9"      # opened by the entry, not held
prog = f"""
import sys; sys.path[:0] = {sys.path[:4]!r}
import certify, switchmodel as S
st = certify.Strict(S.Model())
for h in {base['held'] + [near]!r}: print(st.status(*h.split('->')))
"""
r = subprocess.run([sys.executable, "-c", prog], cwd=HERE, capture_output=True, text=True, env=dict(os.environ, C10LP_GOALD="1", C10LP_ENTRY74="1"))
got = r.stdout.split("\n")[:-1]
check("entry on: the certifier refuses the five held switches", len(got) == 6 and all(g.startswith("not: held") for g in got[:5]), got or r.stderr[-300:])
check("... and accepts the one next to them", len(got) == 6 and not got[5].startswith("not"), got[5:])
seen = set(json.load(open(os.path.join(OUT, f"{NM}_seen.json")))["seen"])
new = sorted(set(json.load(open(os.path.join(OUT, f"{NM}_keys.json")))["heldout"]) - seen)
some = [sorted(seen)[0], sorted(seen)[-1], new[0], new[-1]]
for only in ("0", "1"):
    r = subprocess.run([sys.executable, "-c", prog.replace(repr(base["held"] + [near]), repr(some))], cwd=HERE, capture_output=True, text=True,
                       env=dict(os.environ, C10LP_GOALD="1", C10LP_ENTRY74="1", C10LP_ENTRY74_SEEN=only))
    got = r.stdout.split("\n")[:-1]
    check(f"C10LP_ENTRY74_SEEN={only}: the evidence is named" + ("; switches not yet in an identical design are refused" if only == "1" else ""),
          len(got) == 4 and all("; used in an identical design" in g for g in got[:2])
          and all(("not yet used in an identical design" in g) and g.startswith("not:") == (only == "1") for g in got[2:]), got or r.stderr[-300:])
print("PASS" if ok else "FAIL")
sys.exit(0 if ok else 1)
