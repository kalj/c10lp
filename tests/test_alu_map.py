#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""F1 (#98): the $alu -> C10LP_ALU map (yosys/c10lp_alu_map.v) is equivalent to the source, with the cell's model
(yosys/c10lp_alu_sim.v: goal B's arithmetic-LE layout).  For each design in tests/f1/arith_cases.v: synthesise with the
map inserted (synth_intel up to map_ffram, alumacc + the map), then prove that netlist against the RTL
(Yosys equiv_make / equiv_simple / equiv_induct).  Also: the counter maps to C10LP_ALU cells and no LUTs.
Control: a model with one carry mask bit flipped is not proven equivalent."""
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CASES = os.path.join(HERE, "tests", "f1", "arith_cases.v")
TOPS = ["t_cnt", "t_add", "t_sub", "t_lt", "t_slt", "t_addk", "t_down", "t_updown", "t_addsub"]
Y = lambda s: subprocess.run(["yosys", "-q", "-p", s], cwd=HERE, capture_output=True, text=True)


def synth(top: str, out: str) -> subprocess.CompletedProcess:
    """The full flow's netlist statistics (out.stat), and the netlist right after the map (out): generic cells plus
    C10LP_ALU, which Yosys can prove (it has no SAT models for this family's lcell_comb / dffeas; the flow's own
    decompile-and-prove step checks every final netlist)."""
    sy = f"synth_intel -family cyclone10lp -nodsp -nobram -top {top}"
    pre = f"read_verilog -lib yosys/c10lp_alu_bb.v; read_verilog {CASES}; {sy} -run begin:map_ffram; alumacc; " \
          f"techmap -map yosys/c10lp_alu_map.v; "
    r = Y(pre + f"{sy} -run map_ffram:; tee -q -o {out}.stat stat")
    return r if r.returncode else Y(pre + f"opt_clean; write_verilog -noattr {out}")


def prove(top: str, net: str, model: str) -> bool:
    r = Y(f"read_verilog {CASES}; hierarchy -top {top}; proc; flatten; rename {top} gold; design -stash gold; "
          f"read_verilog {net}; read_verilog {model}; hierarchy -top {top}; proc; flatten; rename {top} gate; "
          f"design -stash gate; "
          f"design -copy-from gold -as gold gold; design -copy-from gate -as gate gate; "
          f"equiv_make gold gate eq; hierarchy -top eq; equiv_simple -seq 5; equiv_induct -seq 5; equiv_status -assert")
    return r.returncode == 0


ok = True
tmp = tempfile.mkdtemp()
model = os.path.join(HERE, "yosys", "c10lp_alu_sim.v")
for top in TOPS:
    net = os.path.join(tmp, top + ".v")
    r = synth(top, net)
    if r.returncode:
        print("FAIL: synth", top, r.stderr[-400:]); ok = False; continue
    st = open(net + ".stat").read()
    alu = "C10LP_ALU" in st
    if top == "t_cnt" and (not alu or "lcell" in st or "LUT" in st.upper().replace("C10LP_ALU", "")):
        print("FAIL: the counter isn't LUT-free C10LP_ALU cells:", st[-300:]); ok = False
    if not prove(top, net, model):
        print("FAIL: not equivalent:", top); ok = False
    else:
        print(f"  {top}: equivalent{' (C10LP_ALU)' if alu else ' (default map)'}")

# control: a carry mask bit flipped in the model
bad = os.path.join(tmp, "bad_sim.v")
src = open(model).read().replace("assign CO = MASK[i];", "assign CO = (i == 3'd3) ? ~MASK[i] : MASK[i];")
open(bad, "w").write(src)
if prove("t_add", os.path.join(tmp, "t_add.v"), bad):
    print("FAIL: a wrong carry model was proven equivalent"); ok = False

print("PASS" if ok else "FAIL")
sys.exit(0 if ok else 1)
