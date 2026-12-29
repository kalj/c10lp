#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Seeded controls for m9k_check.py (#106): a clean 9 x 512 ROM, then one fault per rule."""
import json
import os
import random
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import m9k_check as M  # noqa: E402

W, AB = 9, 9
rnd = random.Random(106)
INIT = rnd.getrandbits(W << AB) | 1
ok = True
tmp = tempfile.mkdtemp()


def netlist(init=None, addr=None, typ="C10LP_M9K_ROM", params=None, n=1):
    cells = {}
    for i in range(n):
        cells[f"rom{i}"] = {"type": typ, "parameters": {"INIT": init or format(INIT, f"0{W << AB}b"), **(params or {})},
                           "connections": {"PORT_R_CLK": [2], "PORT_R_ADDR": addr or list(range(10, 10 + AB)),
                                           "PORT_R_RD_DATA": list(range(30, 30 + W))}}
    return {"modules": {"top": {"cells": cells}}}


def fasm(init=INIT, drop=(), add=(), site="M9K_X13_Y10", addr_open=()):
    L = [f"{site}.INIT[9215:0] = 9216'h{init:x}", f"{site}.PORT_A.WIDTH.X9", f"{site}.PORT_A.DEPTH.D512", f"{site}.MODE.ROM",
         f"{site}.PORT_A.CLK.CLKCTRL_G2"]
    L += [f"{site}.PORT_A.ADDR{k}.LOCAL_INTERCONNECT_X13_Y10_N0_I{k}" for k in range(AB) if k not in addr_open]
    return [x for x in L if not any(d in x for d in drop)] + list(add)


def run(lines, nl, place=None):
    p = os.path.join(tmp, "d.fasm")
    open(p, "w").write("\n".join(lines) + "\n")
    blocks, raw = M.parse_fasm(p)
    mems, unk = M.memories(nl)
    f, info = M.check(blocks, raw, mems, unk, place)
    return sorted({r for r, _ in f}), f, info


def check(name, want, lines, nl, place=None):
    global ok
    got, f, _ = run(lines, nl, place)
    good = got == want
    print(("ok: " if good else "FAIL: ") + name + ("" if good else f" (got {f})"))
    ok &= good


S = "M9K_X13_Y10"
P = {"rom0": S}
check("a clean 9 x 512 ROM: no finding", [], fasm(), netlist())
check("one contents bit flipped: R2 (with the block named by --place)", ["R2"], fasm(INIT ^ (1 << 2000)), netlist(), P)
check("... and without --place the memory finds no block: R1", ["R1"], fasm(INIT ^ (1 << 2000)), netlist())
check("a bit set beyond the memory's 4,608 bits: R2", ["R2"], fasm(INIT | (1 << 5000)), netlist(), P)
check("the block says x18: R4", ["R4"], fasm(drop=["WIDTH.X9"], add=[f"{S}.PORT_A.WIDTH.X18"]), netlist())
check("a depth feature missing: R4", ["R4"], fasm(drop=["DEPTH"]), netlist())
check("a RAM mode on a ROM: M1", ["M1"], fasm(drop=["MODE.ROM"], add=[f"{S}.MODE.SP"]), netlist())
check("a registered output nobody asked for: M1", ["M1"], fasm(add=[f"{S}.DOUT0.REGISTERED"]), netlist())
check("an unknown memory cell type: M2 and its block unexplained", ["M2", "R1"], fasm(), netlist(typ="C10LP_M9K_RAM"))
check("an unknown parameter: M2", ["M2", "R1"], fasm(), netlist(params={"OUT_REG": "1"}))
check("an M9K feature the checker does not know: M3", ["M3"], fasm(add=[f"{S}.PORT_A.BYTEENA.X"]), netlist())
check("an address pin without a source: E10", ["E10"], fasm(addr_open=[3]), netlist())
check("a source on a pin the netlist ties to 1: E10", ["E10"], fasm(), netlist(addr=list(range(10, 18)) + ["1"]))
check("an address pin tied to 1 and left open: allowed", [], fasm(addr_open=[8]), netlist(addr=list(range(10, 18)) + ["1"]))
check("an address pin tied to 0 and left open: E12", ["E12"], fasm(addr_open=[8]), netlist(addr=list(range(10, 18)) + ["0"]))
check("two sources on one pin: E11", ["E11"], fasm(add=[f"{S}.PORT_A.ADDR2.R4_X12_Y10_N0_I5"]), netlist())
check("no clock: E13", ["E13"], fasm(drop=["CLK"]), netlist())
check("a port-B pin on a ROM: E10", ["E10"], fasm(add=[f"{S}.PORT_B.ADDR0.R4_X12_Y10_N0_I5"]), netlist())
check("two memories, one block: R1", ["R1"], fasm(), netlist(n=2))
check("a block in use with no memory in the netlist: R1", ["R1"], fasm() + fasm(site="M9K_X25_Y20"), netlist())
xi = format(INIT, f"0{W << AB}b")
xi = xi[:100] + "x" + xi[101:]
got, f, info = run(fasm(), netlist(init=xi))
good = got == [] and info["x bits in the source (R3)"] == 1
print(("ok: " if good else "FAIL: ") + "an x bit in the source: matched whatever the FASM holds, counted as R3" + ("" if good else f" ({f}, {info})"))
ok &= good
print("PASS" if ok else "FAIL")
sys.exit(0 if ok else 1)
