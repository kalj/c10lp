#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""#106: with ROMs on by default, a strict build of ROMs that don't fit what is supported (two of them, more than 512 words, wider than 9 bits, a
constant lower address bit) falls back to logic, as before; one that fits doesn't (flow/design.py unsupported_rom)."""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(HERE)
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow")]
import design  # noqa: E402

ok = True
HEAD = ("module {t}(input K, input A, input B, output reg Q); initial Q = 0; reg [9:0] a = 0; reg [{w}:0] p = 0, q = 0; reg [{w}:0] m [0:{n}]; {two}"
        "always @(posedge K) begin a <= {{a[8:0], A ^ a[9]}}; p <= m[{adr}]; {read} Q <= ^p ^ (^q & B); end endmodule\n")
with tempfile.TemporaryDirectory() as td:
    for name, w, words in (("small", 9, 32), ("big", 9, 1024), ("wide", 18, 32), ("full", 9, 512)):
        open(f"{td}/{name}.hex", "w").write("\n".join(f"{(k * 2654435761 >> 7) & (1 << w) - 1:x}" for k in range(words)) + "\n")
    for what, want, kw in (
            ("one ROM of 32 words", None, dict(w=8, n=31, adr="a[4:0]", f="small")),
            ("two ROMs", "2 memory blocks", dict(w=8, n=31, adr="a[4:0]", f="small", two=True)),
            ("1024 words", "2 memory blocks", dict(w=8, n=1023, adr="a", f="big")),
            ("18 bits wide", "2 memory blocks", dict(w=17, n=31, adr="a[4:0]", f="wide")),
            ("a constant lowest address bit", "address bits [0", dict(w=8, n=31, adr="{a[3:0], 1'b0}", f="small")),
            ("the top address bit at 1", "address bits [8] are constant and not 0", dict(w=8, n=511, adr="{1'b1, a[7:0]}", f="full")),
            ("the top address bit at 0", None, dict(w=8, n=511, adr="{1'b0, a[7:0]}", f="full"))):
        two = f'reg [8:0] n [0:31]; initial $readmemh("{td}/big.hex", n, 0, 31); ' if kw.get("two") else ""
        f = os.path.join(td, "t.v")
        open(f, "w").write(HEAD.format(t="tromfall", w=kw["w"], n=kw["n"], adr=kw["adr"], two=f'initial $readmemh("{td}/{kw["f"]}.hex", m); ' + two,
                                       read="q <= n[a[4:0] ^ 5];" if two else ""))
        got = design.unsupported_rom(f, "tromfall")
        good = got is None if want is None else bool(got) and got.startswith(want)
        ok &= good
        print(f"{'ok:  ' if good else 'FAIL:'} {what}: {got or 'a memory block'}")
print("PASS" if ok else "FAIL")
sys.exit(0 if ok else 1)
