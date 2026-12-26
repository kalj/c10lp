#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""#73: our v2 files are standard FASM: the reference parser (the `fasm` package of F4PGA / CHIPS Alliance) reads the
same features as ours from a v2 list.  Test-only (Kepler on #73, Karl 2026-12-26): the library lives in its own venv
(../venv-fasm or $C10LP_FASM_PY) and the flow never imports it; without it this test reports SKIP."""
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping", "nextpnr")]
PY = os.environ.get("C10LP_FASM_PY", os.path.join(HERE, "..", "venv-fasm", "bin", "python"))
if not os.path.exists(PY):
    print(f"SKIP: no fasm library venv at {PY}")
    sys.exit(0)
import c10lp_fasm as cf  # noqa: E402
import fasmv2  # noqa: E402

feats = ["LUT 10 10 0 34952 0 1 2 3", "LEUSED 10 10 0", "BASELINE_OWN", "PIP R4_X5_Y8_N0_I29 LOCAL_INTERCONNECT_X6_Y8_N0_I26"]
v1 = "\n".join([cf.HEADER] + feats + [f"PERIPH {k} {p} {b} {v}" for k, p, b, v in cf._e2()]) + "\n"
v2 = fasmv2.to_v2(v1)
LIB = r'''
import sys, fasm
out = set()
for ln in fasm.parse_fasm_string(open(sys.argv[1]).read()):
    sf = ln.set_feature
    if sf is not None:
        out.add((sf.feature, sf.start, sf.end, sf.value))
print(repr(sorted(out, key=str)))
'''
with tempfile.TemporaryDirectory() as d:                 # run from an empty dir: our flow/ must not shadow the library
    f = os.path.join(d, "t.fasm")
    open(f, "w").write(v2)
    r = subprocess.run([PY, "-W", "ignore", "-c", LIB, f], cwd=d, capture_output=True, text=True)
lib = set(eval(r.stdout)) if r.returncode == 0 else None
ours = set()
for raw in v2.splitlines():
    raw = raw.split("#", 1)[0].strip()
    if not raw:
        continue
    name, _, val = (x.strip() for x in raw.partition("="))
    m = re.match(r"^(.*)\[(\d+):(\d+)\]$", name)
    v = 1
    if val:
        vm = re.fullmatch(r"(\d+)'([bh])([0-9A-Fa-f]+)", val)
        v = int(vm[3], 2 if vm[2] == "b" else 16)
    ours.add((m[1], int(m[3]), int(m[2]), v) if m else (name, None, None, v))
ok = lib == ours
print(f"reference fasm parser: {len(lib) if lib is not None else 'failed: ' + r.stderr[-200:]} features, ours {len(ours)}: "
      f"{'PASS' if ok else 'FAIL'}")
sys.exit(0 if ok else 1)
