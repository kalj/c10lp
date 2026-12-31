#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Can a LUT's input pattern occur at all, with every register free?  For a mutant (one LUT-mask bit flipped) that the source
proof still proves: if the flipped bit's input pattern can't occur, the flip is unobservable and the proof is right.

  lutreach.py NETLIST.json TOP CELL BIT      (run from the c10lp checkout: it reads yosys/c10lp_alu_sim.v)

The netlist (Yosys JSON, as synthesized) without its dffeas cells: their outputs are undriven, so sat treats them as free.
The LUT's four inputs get probe wires; "sat -set probe_<p> <v>" for the pattern of BIT (dataa = bit 0 ... datad = bit 3);
a constant input that disagrees with the pattern answers at once.  "model found" = the pattern can occur.

The yosys script needs "opt; async2sync; opt" before sat: Yosys's cyclone10lp_lcell_comb model infers a latch on its
output (the lut_type if / else if has no else). Deleting the latches instead cuts the LUT outputs loose, and every pattern
then looks possible. The script asserts that no latch or flip-flop is left.
Checked on the 31 Dec controls: the 3 mutants proven at 021b2ca and the 3 at a665c92 all give "cannot occur"; other
patterns of the same LUTs give "can occur".
"""
import json, os, subprocess, sys, tempfile

def main() -> int:
    net, top, cell, bit = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4])
    d = json.load(open(net)); m = d["modules"][top]
    c = m["cells"][cell]; sets = []
    for i, p in enumerate(("dataa", "datab", "datac", "datad")):
        b = c["connections"].get(p, ["1"])[0]
        v = (bit >> i) & 1
        if isinstance(b, str):
            if int(b) != v:
                print(f"{top} {cell} bit {bit}: cannot occur (input {p} is constant {b})")
                return 0
            continue
        m["netnames"][f"probe_{p}"] = {"hide_name": 0, "bits": [b], "attributes": {"keep": "00000000000000000000000000000001"}}
        sets.append(f"-set probe_{p} {v}")
    for n in [n for n, x in m["cells"].items() if x["type"] == "dffeas"]:
        del m["cells"][n]
    with tempfile.TemporaryDirectory() as td:
        f = os.path.join(td, "n.json"); json.dump(d, open(f, "w"))
        cmd = (f"read_json {f}; read_verilog -overwrite +/intel/cyclone10lp/cells_sim.v; read_verilog -overwrite yosys/c10lp_alu_sim.v; "
               f"hierarchy -top {top}; proc; flatten; opt; async2sync; opt; select -assert-none t:$dlatch t:$ff t:$dff; "
               f"sat {' '.join(sets)} -show-inputs")
        p = subprocess.run(["yosys", "-p", cmd], capture_output=True, text=True, timeout=600)
    out = (p.stdout + p.stderr).lower()
    if p.returncode == 0 and "no model found" in out:
        print(f"{top} {cell} bit {bit}: cannot occur"); return 0
    if p.returncode == 0 and "model found" in out:
        print(f"{top} {cell} bit {bit}: CAN OCCUR (registers free)"); return 0
    print(f"{top} {cell} bit {bit}: unclear (yosys rc {p.returncode})\n" + (p.stdout + p.stderr)[-800:]); return 2

if __name__ == "__main__":
    sys.exit(main())
