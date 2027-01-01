#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""#106, in development: a RAM of 16 to 256 words, in the block's 36x256 layout.
Decoder: written on the empty design with the measured pin codes it reads back, and every cell of it flipped is noticed (1 Jan: our first ones
lacked one cell, which had no name), and so are contents out of reach and another set of unconnected address pins.
Proof: the netlist's memory (addresses from bit 0, words from 0) equals the block's (pins 1 and up, words 512 - 2D + 2i); faults in either don't."""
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
import m9kblock as B  # noqa: E402
import m9kdecode as D  # noqa: E402
import m9kproof as P  # noqa: E402

ok, base = True, open(os.path.join(HERE, "out", "lo_quartus_0000.rbf"), "rb").read()
T, rnd = json.load(open(os.path.join(HERE, "out", "m9kram_ports.json"))), random.Random(1066)
T["ports"] = {p: c for p, c in T["ports"].items() if p[0] != "D" or int(p[1:]) < 9}                # not the pins of a RAM wider than 9 bits


def check(name, cond, info=""):
    global ok
    ok &= bool(cond)
    print(("ok:   " if cond else "FAIL: ") + name + ("" if cond else f"  {info}"))


def write(on, off=(), buf=base):
    b = bytearray(buf)
    for cells, v in ((on, 1), (off, 0)):
        for f, p, pl in cells:
            at = B.HDR + f * B.FB + p
            b[at] = b[at] | 1 << pl if v else b[at] & ~(1 << pl)
    return bytes(b)


for site, rc, depth in (("X25_Y10", (21, 10), 256), ("X13_Y15", (13, 15), 64), ("X13_Y9", (13, 9), 16)):
    D.SITES, n = [site], depth.bit_length() - 1
    words = [0] * (256 - depth) + [rnd.randrange(1, 512) for _ in range(depth)]
    own = {}
    used = [f"{p}{k}" for p in "AB" for k in range(1, n + 1)] + [f"D{k}" for k in range(9)] + ["WE"]

    def place(pin, tried):
        for ln in rnd.sample(sorted(T["ports"][pin]), len(T["ports"][pin])):
            if ln not in tried:
                tried.add(ln)
                if ln not in own or place(own[ln], tried):
                    own[ln] = pin
                    return True
        return False
    extra = ["A0", "B0"] + [f"{p}{k}" for p in "AB" for k in range(n + 1, 9)]
    assert all(place(p, set()) for p in used + extra)          # lines for all 28, so that the faults below can connect more
    every = {p: int(ln) for ln, p in own.items()}
    pins = {p: every[p] for p in used}

    def code(at):
        return {B.cell(site, tuple(o)) for p, ln in at.items() for o in T["ports"][p][str(ln)]} | {B.cell(site, tuple(o)) for o in T["write enable"]}

    def block(at=pins, w=words, mode="dual old"):
        on, off = B.block_cells(site, B.X36, w, "BUF", mode)
        return on | code(at) | {D.clock_cell(site)}, off - code(at)

    def decode(rbf):
        return D.decode(rbf, set(), {rc}, {}, {"sites": [], "ports": {}})
    on, off = block()
    good = write(on, off)
    r = decode(good)
    got = r["blocks"].get(site) or {}
    check(f"{depth} words at {site}: reads back", not r["problems"] and got["pins"] == {**pins, **dict.fromkeys(extra)} and got["words"] == [v for w in words for v in (w, 0)],
          r["problems"][:3])
    array = {B.m9kpatch.cell(site, a, b, B.X36) for a in range(256) for b in range(9)}
    missed, cells = [], sorted((on | off) - array) + rnd.sample(sorted(array), 30)
    for c in cells:
        z = decode(write((), {c}, good) if B.is_set(good, c) else write({c}, (), good))
        if not z["problems"] and z["blocks"][site]["words"] == got["words"]:
            missed.append(c)
    check(f"{depth} words: each of {len(cells)} cells flipped is noticed, the one our first files lacked too", not missed and B.cell(site, (-3, -10)) in cells, missed[:3])
    check(f"{depth} words: as a ROM's mode refused", decode(write(*block(mode="rom")))["problems"])
    faults = {"read address pin 1 not connected": {p: x for p, x in pins.items() if p != "B1"}, "pin 0 connected on the write port": {**pins, "A0": every["A0"]},
              "the last pin of one port only": {p: x for p, x in pins.items() if p != f"A{n}"}}
    if depth == 16:
        faults["8 words"] = {p: x for p, x in pins.items() if p not in ("A4", "B4")}
    for what, at in faults.items():
        check(f"{depth} words: {what}: refused", decode(write(*block(at)))["problems"])
    if depth < 256:
        check(f"{depth} words: contents out of reach refused", decode(write(*block(w=[1] + words[1:])))["problems"])
    check(f"{depth} words: contents in column 9 refused", decode(write(*block(w=words[:-1] + [words[-1] | 512])))["problems"])
    os.environ["C10LP_RAM_TRIAL"] = "0"
    real = D.ram_sites
    for which, sites, want in (("without an identical design: refused", lambda small=False: set(), True),
                               ("with one of 512 words only: refused", lambda small=False: set() if small else {site}, True),
                               ("with one of this layout: accepted", lambda small=False: {site} if small else set(), False)):
        D.ram_sites = sites
        check(f"{depth} words: {which}", any("no certified RAM identical" in p for p in decode(good)["problems"]) == want)
    D.ram_sites = real
    os.environ["C10LP_RAM_TRIAL"] = "1"

SRC = """module d(input K, input A, input B, output Q);
  reg [4:0] wa = 0, ra = 0; reg [8:0] sh = 0; reg we = 0; reg [8:0] m [0:31]; reg [8:0] q;
  initial $readmemh("r.hex", m);
  always @(posedge K) begin
    wa <= wa + {4'd0, A}; ra <= ra + 5'd1 + {3'd0, sh[1:0]}; sh <= {sh[7:0], A ^ sh[8]}; we <= A & B;
    if (we) m[wa] <= sh ^ {q[7:0], B};
    q <= m[ra];
  end
  reg r = 0; always @(posedge K) r <= ^q;
  assign Q = r;
endmodule
"""
with tempfile.TemporaryDirectory() as td:
    y = os.path.join(HERE, "yosys")
    open(f"{td}/r.hex", "w").write("\n".join(format(rnd.randrange(512), "x") for _ in range(32)))
    open(f"{td}/d.v", "w").write(SRC)
    subprocess.run(["yosys", "-q", "-p", f"read_verilog -lib {y}/c10lp_m9kram_bb.v; read_verilog d.v; hierarchy -top d; proc; opt; memory -nomap; "
                    f"memory_libmap -lib {y}/c10lp_m9kram.txt; synth -flatten -top d; write_json n.json"], cwd=td, check=True)
    gold = json.load(open(f"{td}/n.json"))["modules"]["d"]
(name,) = [n for n, c in gold["cells"].items() if c["type"] == P.RAM]


def as_block(first=448, a0="0", top="1", shift=(0, 0)):
    """the same circuit as the decoder gives it"""
    m = copy.deepcopy(gold)
    c = m["cells"][name]
    v = P._init(c)
    word = lambda a: v[4608 - 9 * (a + 1):4608 - 9 * a]  # noqa: E731
    at = {first + 2 * i: word(i) for i in range(32)}
    c["parameters"]["INIT"] = "".join(at.get(a, "0" * 9) for a in reversed(range(512)))
    for p, s in zip(("PORT_W_ADDR", "PORT_R_ADDR"), shift):
        a = c["connections"][p][:5]
        c["connections"][p] = [a0] + a[s:] + a[:s] + [top] * 3
    return m


check("32 words: the netlist has five address bits", [b for b in gold["cells"][name]["connections"]["PORT_R_ADDR"] if isinstance(b, str)] == ["0"] * 4)
good, how = P.prove(gold, as_block())
check(f"32 words: proven ({how})", good, how)
m = as_block()
m["cells"][name]["connections"]["PORT_R_ADDR"][7] = "0"
for what, bad in (("contents two words off", as_block(first=446)), ("pin 0 at 1", as_block(a0="1")), ("the top pins at 0", as_block(top="0")),
                  ("the read address rotated", as_block(shift=(0, 1))), ("both addresses rotated", as_block(shift=(1, 1))), ("a top pin at 0 on one port", m)):
    good, how = P.prove(gold, bad)
    check(f"32 words: {what}: refused ({how[:60]})", not good)
print("PASS" if ok else "FAIL")
sys.exit(0 if ok else 1)
