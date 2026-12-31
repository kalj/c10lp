#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""#100: mapping/designcheck.py design5 makes what design4 seldom does: carry chains whose sums other logic reads unregistered, also at
the 14th and 16th element, and every design synthesises.  design4 for comparison (it has them behind a load or a clear)."""
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(HERE)
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping")]
import design  # noqa: E402
import designcheck as DC  # noqa: E402
import ynet  # noqa: E402


def sums(src, top, td):
    v, net = os.path.join(td, "d.v"), os.path.join(td, "d.json")
    open(v, "w").write(src)
    sy = f"synth_intel -family cyclone10lp -nodsp -nobram -top {top}"
    subprocess.run(["yosys", "-q", "-p", f"read_verilog -lib yosys/c10lp_alu_bb.v; read_verilog {v}; {sy} -run begin:map_ffram; alumacc; "
                    f"techmap -map yosys/c10lp_alu_map.v; {sy} -run map_ffram:map_ffs; {design.ONLY_INIT0}; {sy} -run map_ffs:; write_json {net}"], check=True, capture_output=True)
    luts, regs, ports, _ = ynet.read(net, top)
    read = {x for L in luts.values() for x in L["inputs"].values()}
    ch = ynet.chains(luts, regs, ports)[0]
    return len(ch), sum(luts[n]["out"] in read for c in ch for n in c), sum(luts[c[k]]["out"] in read for c in ch for k in (13, 15) if len(c) > k)


with tempfile.TemporaryDirectory() as td:
    n5 = [sums(DC.design5(s), f"rd{s}", td) for s in range(500000, 500024)]
    n4 = [sums(DC.design4(s), f"rd{s}", td) for s in range(500000, 500012)]
tot5, tot4 = [tuple(map(sum, zip(*n))) for n in (n5, n4)]
print(f"design5: {len(n5)} designs, (chains, sums read by logic, of them at element 14 / 16) = {tot5}; design4: {len(n4)}, {tot4}")
ok = sum(1 for n in n5 if n[1]) >= 18 and tot5[2] / len(n5) >= 3 * tot4[2] / len(n4)
print("PASS" if ok else "FAIL")
sys.exit(0 if ok else 1)
