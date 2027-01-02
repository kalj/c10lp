#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""#96, in development: a RAM of 10 to 36 bits, up to 256 words (the block's 256x36 layout).
Decoder: written on the empty design with the measured pin codes it reads back; every cell of it flipped is noticed; a gap in the data pins,
contents above the width or out of reach, and a position without evidence of its own are refused.
Proof: the netlist's memory equals the block's (address pins 1 to 8, unconnected ones at 1); faults in either don't."""
import copy
import json
import os
import random
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping")]
os.environ.update(C10LP_GOALD="1", C10LP_ENTRY106="1", C10LP_RAM106="1", C10LP_RAM_TRIAL="1")
os.chdir(HERE)
import m9kblock as B  # noqa: E402
import m9kdecode as D  # noqa: E402
import m9kproof as P  # noqa: E402

ok, base = True, open(os.path.join(HERE, "out", "lo_quartus_0000.rbf"), "rb").read()
T, rnd = json.load(open(os.path.join(HERE, "out", "m9kram_ports.json"))), random.Random(9636)
D.ram_evidence = lambda: {"sites": [], "ports": {}}


def check(name, cond, info=""):
    global ok
    ok &= bool(cond)
    print(("ok:   " if cond else "FAIL: ") + name + ("" if cond else f"  {info}"), flush=True)


def write(on, off=(), buf=base):
    b = bytearray(buf)
    for cells, v in ((on, 1), (off, 0)):
        for f, p, pl in cells:
            at = B.HDR + f * B.FB + p
            b[at] = b[at] | 1 << pl if v else b[at] & ~(1 << pl)
    return bytes(b)


check("data bits and buffers: bit 0 at I18, 17 at I35, 18 at I0, 35 at I17", [B.buffer_of("ram", k) for k in (0, 17, 18, 35)] == [18, 35, 0, 17]
      and all(B.data_bit("ram", B.buffer_of("ram", k)) == k for k in range(36)) and B.data_bit("rom", 8) == 8)
for site, rc, depth, width in (("X25_Y10", (21, 10), 256, 36), ("X13_Y9", (13, 9), 32, 32), ("X13_Y11", (13, 11), 16, 10)):
    D.SITES, n = [site], depth.bit_length() - 1
    what = f"{depth} x {width}"
    words = [0] * (256 - depth) + [rnd.getrandbits(width) | 1 << width - 1 for _ in range(depth)]
    used = [f"{p}{k}" for p in "AB" for k in range(1, n + 1)] + [f"D{k}" for k in range(width)] + ["WE"]
    own = {}

    def place(pin, tried):
        for ln in rnd.sample(sorted(T["ports"][pin]), len(T["ports"][pin])):
            if ln not in tried:
                tried.add(ln)
                if ln not in own or place(own[ln], tried):
                    own[ln] = pin
                    return True
        return False
    assert all(place(p, set()) for p in sorted(used, key=lambda p: len(T["ports"][p])))
    pins = {p: int(ln) for ln, p in own.items()}

    def code(at):
        return {B.cell(site, tuple(o)) for p, ln in at.items() for o in T["ports"][p][str(ln)]} | {B.cell(site, tuple(o)) for o in T["write enable"]}

    def block(at=pins, w=words):
        on, off = B.block_cells(site, B.X36, w, "BUF", "dual old")
        return on | code(at) | {D.clock_cell(site)}, off - code(at)

    def decode(rbf):
        return D.decode(rbf, set(), {rc}, {}, {"sites": [], "ports": {}})
    on, off = block()
    good = write(on, off)
    r = decode(good)
    got = r["blocks"].get(site) or {}
    check(f"{what} at {site}: reads back", not r["problems"] and got.get("wide") and {p: x for p, x in got["pins"].items() if x is not None} == pins and got["words"] == words,
          r["problems"][:3])
    array = {B.m9kpatch.cell(site, a, b, B.X36) for a in range(256) for b in range(36)}
    cells = sorted((on | off) - array) + rnd.sample(sorted(array), 40)
    missed = []
    for c in cells:
        z = decode(write((), {c}, good) if B.is_set(good, c) else write({c}, (), good))
        if not z["problems"] and z["blocks"][site]["words"] == words:
            missed.append(c)
    check(f"{what}: each of {len(cells)} cells flipped is noticed", not missed, missed[:3])
    for why, at in {"data pin 4 not connected": {p: x for p, x in pins.items() if p != "D4"}, "read address pin 1 not connected": {p: x for p, x in pins.items() if p != "B1"},
                    "no write enable line": {p: x for p, x in pins.items() if p != "WE"}}.items():
        check(f"{what}: {why}: refused", decode(write(*block(at)))["problems"])
    if width < 36:
        check(f"{what}: contents above the width: refused", decode(write(*block(w=words[:-1] + [words[-1] | 1 << width])))["problems"])
    if depth < 256:
        check(f"{what}: contents out of reach: refused", decode(write(*block(w=[1] + words[1:])))["problems"])
    os.environ["C10LP_RAM_TRIAL"] = "0"
    for which, have, want in (("one of 9 bits only: refused", {"sites": [site], "sites of 16-256 words": [site]}, True), ("one of 10 to 36 bits: accepted", {"sites of 10-36 bits": [site]}, False)):
        D.ram_evidence = lambda have=have: {"ports": {}, **have}
        check(f"{what}: with an identical design of {which}", any("no certified RAM identical" in p for p in decode(good)["problems"]) == want)
    D.ram_evidence = lambda: {"sites": [], "ports": {}}
    os.environ["C10LP_RAM_TRIAL"] = "1"

SRC = """module d(input K, input A, input B, output Q);
  reg [4:0] wa = 0, ra = 0; reg [19:0] sh = 0; reg we = 0; reg [19:0] m [0:31]; reg [19:0] q;
  initial $readmemh("r.hex", m);
  always @(posedge K) begin
    wa <= wa + {4'd0, A}; ra <= ra + 5'd1 + {3'd0, sh[1:0]}; sh <= {sh[18:0], A ^ sh[19]}; we <= A & B;
    if (we) m[wa] <= sh ^ {q[18:0], B};
    q <= m[ra];
  end
  assign Q = ^q;
endmodule
"""
with tempfile.TemporaryDirectory() as td:
    open(f"{td}/r.hex", "w").write("\n".join(f"{rnd.getrandbits(20):x}" for _ in range(32)) + "\n")
    open(f"{td}/d.v", "w").write(SRC.replace("r.hex", f"{td}/r.hex"))
    subprocess.run(["yosys", "-q", "-p", f"read_verilog -lib yosys/c10lp_m9kramw_bb.v; read_verilog {td}/d.v; hierarchy -top d; proc; opt; memory -nomap; "
                    f"memory_libmap -lib yosys/c10lp_m9kramw.txt; opt; techmap; opt -mux_undef -undriven; splitnets; write_json {td}/d.json"], check=True, capture_output=True)
    gold = json.load(open(f"{td}/d.json"))["modules"]["d"]
ram = lambda m: next(c for c in m["cells"].values() if c["type"] == P.RAMW)  # noqa: E731


def chip(mod):
    """the block's side: unconnected address pins at 1, the contents in the last words, the spare data inputs undefined"""
    m = copy.deepcopy(mod)
    c = ram(m)
    v = P._init(c)
    for p in ("PORT_R_ADDR", "PORT_W_ADDR"):
        c["connections"][p] = [b if k < 5 else "1" for k, b in enumerate(c["connections"][p])]
    c["parameters"]["INIT"] = v[-36 * 32:] + "0" * (9216 - 36 * 32)
    c["connections"]["PORT_W_WR_DATA"] = [b if k < 20 else "x" for k, b in enumerate(c["connections"]["PORT_W_WR_DATA"])]
    return m


good, how = P.prove(gold, chip(gold))
check(f"32 x 20: proven ({how})", good, how)
bad = {k: chip(gold) for k in ("a contents bit", "two data pins exchanged", "two address pins exchanged", "always written")}
c = ram(bad["a contents bit"])
i = 36 * rnd.randrange(32) + 35 - rnd.randrange(20)      # a used column of a used word
c["parameters"]["INIT"] = c["parameters"]["INIT"][:i] + "10"[int(c["parameters"]["INIT"][i])] + c["parameters"]["INIT"][i + 1:]
for name, p, a, b in (("two data pins exchanged", "PORT_W_WR_DATA", 2, 17), ("two address pins exchanged", "PORT_W_ADDR", 0, 3)):
    x = ram(bad[name])["connections"][p]
    x[a], x[b] = x[b], x[a]
ram(bad["always written"])["connections"]["PORT_W_WR_EN"] = ["1"]
for name, m in bad.items():
    good, how = P.prove(gold, m)
    check(f"32 x 20, {name}: not proven ({how})", not good)
print("PASS" if ok else "FAIL")
sys.exit(0 if ok else 1)
