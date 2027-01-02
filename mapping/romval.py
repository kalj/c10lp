#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""#106: validate strict ROMs: random designs with one 512x9 ROM through the whole strict flow (flow/design.py --strict: route,
certify, decode from the bits, prove equivalent), then Quartus's build of the same placement and routing (flow/ycheck.py).

  C10LP_GOALD=1 C10LP_ENTRY106=1 romval.py N SEED0 [--jobs J]   -> $RV_RES (default out/romval.json), one record per design

Design i sits at the (SEED0 + i)-th ready site (out/m9k_strict.json), so consecutive seeds cover them all.  Random per design (RV_PARTIAL=1: with fewer address pins connected, partial()):
contents, address source (counter, counter with a pin, shift register), and a readout in which every data bit is read and has a
place of its own, so that any swapped or missing bit changes the function (a rotation by 3 or 6 would leave bits unread: Quartus
drops those and packs the others onto other pins, so its build can't be compared).  A certified design that differs although Quartus
followed every branch of our routing is a false certificate: exit code 1.  With a branch not honoured it is "not compared".
RV_RAM=1 (with C10LP_RAM106=1, in development): a 512x9 RAM instead, at the positions of out/m9kram_strict.json: random contents, write address,
read address, data and write enable, with reads of the word being written.  RV_COMB=1 too: the inputs come straight from LUTs, adders and
pins instead of registers.  RV_SHALLOW=1 too: 16 to 256 words.  RV_NARROW=1 too: 1 to 8 bits wide (the block's upper data pins unused).
RV_GATED=1: a RAM only at positions in out/entry106ram_seen.json, as a user gets it (without it: a trial, which collects that evidence).
RV_MULTI=1 (for ROMs, or for RAMs with RV_RAM=1): 2 or 3 such memories in one design, each fed by the one before; in a third of the designs two of them
have the same contents.  RV_UNREAD=1 (with RV_RAM=1): one or more data bits of each RAM are read by nothing.  RV_WIDE=1 (with RV_RAM=1, #96): 10 bits or more; as a user gets them only
with RV_ZERO=1, contents all 0 (others are refused and built from logic).  RV_MIX=1 (with RV_RAM=1): the first a RAM, the last a ROM.  The first goes to the design's position, the others to the ones nearest to it."""
import collections
import concurrent.futures as cf
import json
import os
import random
import re
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(HERE, "out")
RAM = os.environ.get("RV_RAM") == "1"
WIDE = {s: x["wide"] for s, x in json.load(open(os.path.join(OUT, "m9kram_strict.json")))["sites"].items() if x["ready"] and x.get("wide", 9) > 9} \
    if os.environ.get("RV_WIDE") == "1" else {}          # site -> the widest RAM it can take
RES = os.environ.get("RV_RES", os.path.join(OUT, "ramval.json" if RAM else "romval.json"))


def partial(rnd: random.Random) -> tuple:
    """RV_PARTIAL=1: (words, address expression) of a ROM of 16 to 256 words: the top address pins stay unconnected."""
    n = rnd.randrange(4, 9)
    return 1 << n, f"a[{n - 1}:0]"


def source(top: str, rnd: random.Random, words: int = 512, addr: str = "a") -> str:
    step = rnd.choice(["a + 1", "a + {8'd0, A}", "{a[7:0], ~(a[8] ^ a[4])}", "{a[7:0], ~(a[8] ^ a[4] ^ B)}"])
    rot, t1, t2 = rnd.choice([1, 2, 4, 5, 7, 8]), *rnd.sample(range(9), 2)
    mix = rnd.choice(["^ q", "^ (q & {9{~C}})", "+ q"])
    return f"""module {top}(input wire K, input wire A, input wire B, input wire C, input wire D, output reg Q);
  reg [8:0] mem [0:{words - 1}];
  initial $readmemh("out/{top}.hex", mem);
  reg [8:0] a = 0;
  reg [8:0] q;
  reg [8:0] s = 0;
  always @(posedge K) begin
    a <= {step};
    q <= mem[{addr}];
    s <= {{s[{8 - rot}:0], s[8:{9 - rot}]}} {mix};
    Q <= s[{t1}] {rnd.choice(['&', '|', '^'])} {rnd.choice(['', '~'])}s[{t2}];
  end
endmodule
"""


def ram_source(top: str, rnd: random.Random) -> str:
    """A RAM whose 28 inputs are 28 different signals, the readout as in source().  With `near` the read address follows the write address, so
    that words are read while and soon after they are written."""
    wa = rnd.choice(["wa + 1", "wa + {8'd0, A}", "{wa[7:0], ~(wa[8] ^ wa[4])}"])
    near = rnd.random() < 0.5
    ra = "wa" if near else rnd.choice(["ra + 1", "ra + {8'd0, B}", "{ra[7:0], ~(ra[8] ^ ra[4] ^ B)}"])
    d = rnd.choice(["{d[7:0], ~(d[8] ^ d[4] ^ B)}", "{d[7:0], d[8] ^ s[3] ^ C}", "d + {8'd0, C}"])
    we = rnd.choice(["C", "C ^ D", "~we", "d[2]"])
    rot, t1, t2 = rnd.choice([1, 2, 4, 5, 7, 8]), *rnd.sample(range(9), 2)
    mix = rnd.choice(["^ q", "+ q"])
    w = rnd.randint(1, 8) if os.environ.get("RV_NARROW") == "1" else 9          # (no draw without RV_NARROW: the 9-bit designs stay as they were)
    deep = rnd.choice([16, 32, 64, 128, 256]) if os.environ.get("RV_SHALLOW") == "1" else 512
    cut = "" if deep == 512 else f"[{deep.bit_length() - 2}:0]"
    wide = "q" if w == 9 else f"{{{9 - w}'d0, q}}"
    if os.environ.get("RV_UNREAD") == "1" and w > 1:     # some data bits are read by nothing (Quartus leaves them out of the block, ynet.pack_unread)
        gone = rnd.sample(range(w), rnd.randint(1, w - 1))
        wide = "{" + ", ".join(["1'b0"] * (9 - w) + ["1'b0" if k in gone else f"q[{k}]" for k in range(w - 1, -1, -1)]) + "}"
    comb = os.environ.get("RV_COMB") == "1"
    nets = {k: k for k in ("wa", "ra", "d", "we")}
    if comb:                                            # each input group: its register, the register's next value, or a sum nothing else reads
        nets = {k: rnd.choice([k, f"{k}_n", f"{k}_n"] + ([f"{k}_s"] if k != "we" else [])) for k in nets}
        pin = {k: rnd.sample(range(9), 1)[0] if k != "we" and rnd.random() < 0.4 else None for k in nets}
    wires = "" if not comb else "".join(
        f"  wire [8:0] {k}_n = {e};\n  wire [8:0] {k}_s = {k} + {o};\n  wire [8:0] {k}_u = "
        + (nets[k] if pin[k] is None else "{" + ", ".join("D" if b == pin[k] else f"{nets[k]}[{b}]" for b in range(8, -1, -1)) + "}") + ";\n"
        for k, e, o in (("wa", wa, "s"), ("ra", ra, "d"), ("d", d, "ra"))) + f"  wire we_n = {we};\n"
    use = {k: f"{k}_u" if comb and k != "we" else nets[k] for k in nets}
    return f"""module {top}(input wire K, input wire A, input wire B, input wire C, input wire D, output reg Q);
  reg [{w - 1}:0] mem [0:{deep - 1}];
  initial $readmemh("out/{top}.hex", mem);
  reg [8:0] wa = {"1" if near else "0"};
  reg [8:0] ra = 0;
  reg [8:0] d = 0;
  reg we = 0;
  reg [{w - 1}:0] q;
  reg [8:0] s = 0;
{wires}  always @(posedge K) begin
    wa <= {wa};
    ra <= {ra};
    d <= {d};
    we <= {we};
    if ({use["we"]}) mem[{use["wa"]}{cut}] <= {use["d"]}{'' if w == 9 else f'[{w - 1}:0]'};
    q <= mem[{use["ra"]}{cut}];
    s <= {{s[{8 - rot}:0], s[8:{9 - rot}]}} {mix.replace("q", wide)};
    Q <= s[{t1}] {rnd.choice(['&', '|', '^'])} {rnd.choice(['', '~'])}s[{t2}];
  end
endmodule
"""


def wide_source(top: str, rnd: random.Random, most: int) -> str:
    """RV_WIDE=1: a RAM of 10 to `most` bits and 16 to 256 words, every pin with a signal of its own."""
    w, n = rnd.randint(10, most), rnd.choice([4, 5, 6, 7, 8])
    near, i, j = rnd.random() < 0.5, *rnd.sample(range(w), 2)
    ra = "wa" if near else rnd.choice(["ra + 1'd1", f"{{ra[{n - 2}:0], ~(ra[{n - 1}] ^ B)}}"])
    return f"""module {top}(input wire K, input wire A, input wire B, input wire C, input wire D, output reg Q);
  reg [{w - 1}:0] mem [0:{(1 << n) - 1}];
  initial $readmemh("out/{top}.hex", mem);
  reg [{n - 1}:0] wa = {"1" if near else "0"}, ra = 0;
  reg [{w - 1}:0] d = 1, q, s = 0;
  reg we = 0;
  always @(posedge K) begin
    wa <= {rnd.choice(["wa + 1'd1", f"{{wa[{n - 2}:0], ~(wa[{n - 1}] ^ A)}}"])};
    ra <= {ra};
    d <= {{d[{w - 2}:0], d[{w - 1}] ^ d[{rnd.randrange(w - 1)}] ^ {rnd.choice("ABCD")}}};
    we <= {rnd.choice(["C", "C ^ D", "~we", "d[2]"])};
    if (we) mem[wa] <= d;
    q <= mem[ra];
    s <= {{s[{w - 2}:0], s[{w - 1}]}} ^ q;
    Q <= s[{i}] {rnd.choice("&|^")} s[{j}];
  end
endmodule
"""


def several(top: str, rnd: random.Random) -> list:
    """RV_MULTI=1: writes the design; [(words, width, kind) of each memory].  Two alike: the same module, so the same size and contents."""
    n = rnd.choice([2, 2, 3])
    alike, src, mems = rnd.random() < 1 / 3, [], []
    for i in range(n):
        ram = RAM and not (os.environ.get("RV_MIX") == "1" and (i == n - 1 or i and not alike and rnd.random() < 0.5))
        src.append(ram_source(f"{top}_{i}", rnd) if ram else source(f"{top}_{i}", rnd))
        d, w = (1 + int(x) for x in re.search(r"reg \[(\d+):0\] mem \[0:(\d+)\]", src[i]).groups()[::-1])
        mems.append((d, w, "ram" if ram else "rom"))
        open(os.path.join(OUT, f"{top}_{i}.hex"), "w").write("\n".join(f"{rnd.randrange(1 << w):03x}" for _ in range(d)) + "\n")
    use = [0 if alike and i == 1 else i for i in range(n)]
    con = "\n".join(f"  {top}_{k} m{i} (K, {', '.join(rnd.sample('ABC', 3))}, {f'q[{i - 1}]' if i else 'D'}, q[{i}]);" for i, k in enumerate(use))
    open(os.path.join(OUT, f"{top}.v"), "w").write("".join(s for i, s in enumerate(src) if i in use) + f"""
module {top}(input wire K, input wire A, input wire B, input wire C, input wire D, output reg Q);
  wire [{n - 1}:0] q;
{con}
  always @(posedge K) Q <= ^q;
endmodule
""")
    return [mems[k] for k in use]


def box(site: str) -> str:
    x, y = map(int, re.findall(r"\d+", site))
    clip = lambda x0, y0, x1, y1: f"{max(1, x0)},{max(1, y0)},{min(40, x1)},{min(28, y1)}"  # noqa: E731
    return f"{clip(x - 8, y - 4, x + 8, y + 4)};{clip(1, 1, x + 8, y + 6)}"


def contents_control(top: str, site: str, words: int, rnd: random.Random, width: int = 9) -> list:
    """Criterion A8 of #106: one contents bit of our file changed (its checksums corrected), three times; [did the comparison with Quartus's
    build report exactly that cell?].  A comparison that is blind to the contents would call wrong ROMs identical."""
    sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping")]
    import lutpatch
    import m9kpatch
    import rbfgeom
    import ycheck
    q = open(os.path.join(OUT, f"quartus_{top}_forced.rbf"), "rb").read()
    mine = open(os.path.join(OUT, f"ypnr_{top}.rbf"), "rb").read()
    g, seen = rbfgeom.infer(q), []
    for _ in range(3):
        # a ROM of fewer words is at the top of the block (an address input that is not connected reads 1), a RAM at every other word there
        f, by, b = m9kpatch.cell(site, rnd.choice(range(512 - 2 * words, 512, 2)) if RAM and words < 512 else 512 - words + rnd.randrange(words), rnd.randrange(9)) \
            if width <= 9 else m9kpatch.cell(site, 256 - words + rnd.randrange(words), (18 + rnd.randrange(width)) % 36, (36, 256))
        x, o = bytearray(mine), g.preamble + f * g.frame + by
        x[o] ^= 1 << b
        lutpatch.patch_crc(x, g)
        w = m9kpatch.header_weight(f, by, b)
        lutpatch.set_header_sum(x, (lutpatch.header_sum(mine) + (w if x[o] >> b & 1 else -w)) % (1 << 32))
        seen.append(bool(ycheck.whole_file(bytes(x), q)) and set(ycheck.E.core_diff(bytes(x), q)) - {ycheck.RCF_MODE_BIT} == {(f, by, b)}
                    and not ycheck.whole_file(mine, q))
    return seen


def one(site: str, seed: int) -> dict:
    top, rnd, t0 = f"rv{seed}", random.Random(seed), time.time()
    size, addr = partial(rnd) if os.environ.get("RV_PARTIAL") == "1" else (512, "a")
    words = [rnd.randrange(512) for _ in range(size)]
    open(os.path.join(OUT, f"{top}.hex"), "w").write("\n".join(f"{w:03x}" for w in words) + "\n")
    open(os.path.join(OUT, f"{top}.v"), "w").write(wide_source(top, rnd, WIDE[site]) if WIDE else ram_source(top, rnd) if RAM else source(top, rnd, size, addr))
    rec = {"site": site, "certified": False, "identical": None, **({"words": size, "address": addr} if addr != "a" else {})}
    if os.environ.get("RV_MULTI") == "1":
        rec["memories"] = several(top, rnd)
        size = 512                                       # the contents control flips cells of the block at `site`, whatever it holds
    elif RAM:
        size = 1 + int(re.search(r"mem \[0:(\d+)\]", open(os.path.join(OUT, f"{top}.v")).read())[1])
        rec["words"] = size
        rec["width"] = int(re.search(r"reg \[(\d+):0\] mem", open(os.path.join(OUT, f"{top}.v")).read())[1]) + 1
        words = [rnd.getrandbits(rec["width"]) for _ in range(size)] if WIDE else words[:size]
        if os.environ.get("RV_ZERO") == "1":
            words = [0] * size
        open(os.path.join(OUT, f"{top}.hex"), "w").write("\n".join(f"{w:03x}" for w in words) + "\n")
    env = dict(os.environ, C10LP_ROM_SITE=site, C10LP_ROM_TRIES="1", C10LP_REGIONS=box(site), C10LP_OUT_REGION="4,5,8,8", NPNR_PAR="2",
               C10LP_SEEDS="4", C10LP_ROUNDS="4", **({"C10LP_RAM_TRIAL": "1"} if RAM and os.environ.get("RV_GATED") != "1" else {}))

    def run(*cmd):
        try:
            p = subprocess.run([sys.executable, *cmd], cwd=HERE, env=env, capture_output=True, text=True, timeout=1800)
            return p.returncode, p.stdout + p.stderr
        except subprocess.TimeoutExpired:
            return -1, "time-out"
    rc, o = run("flow/design.py", f"out/{top}.v", top, "--strict", "--no-check")
    rec["seconds"] = round(time.time() - t0)
    said = re.search(r"SOURCE EQUIVALENT[^\n]*|NOTE: synthesis against the source[^\n]*|NOT PROVEN: the synthesized[^\n]*", o)
    rec["source"] = "none" if not said else "proven, contents compared" if "memory contents compared" in said[0] else \
        "proven" if said[0].startswith("SOURCE") else said[0][:200]
    rec["certified"] = rc == 0 and "STRICT: certified by construction" in o and "EQUIVALENT (" in o and "REFUSED" not in o
    placed = os.path.join(OUT, f"npnr_{top}.json")       # a memory built from logic says nothing about the blocks (2 Jan 2027: 21 designs, 0 blocks)
    rec["blocks"] = sum(c["type"] in ("M9K_RAM", "M9K_ROM") for c in next(iter(json.load(open(placed))["modules"].values()))["cells"].values()) if os.path.exists(placed) else None
    if not rec["certified"]:
        why = [ln for ln in o.splitlines() if "REFUSED" in ln or "Error" in ln or "error" in ln or "not measured" in ln or "fails" in ln]
        rec["why"] = " | ".join(why[-3:])[-500:] or o[-300:]
        return rec
    rc, o = run("flow/ycheck.py", f"out/{top}.json", top, "--fresh")
    h, d = re.search(r"branches honoured (\d+) / (\d+)", o), re.search(r"core bits differing.*", o)
    rec["honoured"] = h and [int(h[1]), int(h[2])]
    if h and d and h[1] == h[2]:                         # no comparison isn't a difference: "identical" stays None
        rec["identical"] = "whole file: identical to Quartus's except the RCF-mode bit" in o
    if rec["identical"]:
        rec["contents_control"] = contents_control(top, site, size, rnd, rec.get("width", 9))
    if not rec["identical"]:
        rec["why"] = d[0][:300] if d else o[-300:]
    return rec


def main() -> int:
    n, s0 = int(sys.argv[1]), int(sys.argv[2])
    jobs = int(sys.argv[sys.argv.index("--jobs") + 1]) if "--jobs" in sys.argv else 3
    sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping")]
    import tablefp
    if not tablefp.rom_on():
        raise SystemExit("romval: set C10LP_GOALD=1 and C10LP_ENTRY106=1")
    if RAM and (not tablefp.ram_on() or os.environ.get("RV_PARTIAL") == "1"):
        raise SystemExit("romval: RV_RAM=1 needs C10LP_RAM106=1, and no RV_PARTIAL")
    ready = [s for s, x in json.load(open(os.path.join(OUT, "m9kram_strict.json" if RAM else "m9k_strict.json")))["sites"].items() if x["ready"] and (not WIDE or s in WIDE)]
    got = json.load(open(RES)) if os.path.exists(RES) else {}
    with cf.ThreadPoolExecutor(jobs) as ex:
        todo = {ex.submit(one, ready[s % len(ready)], s): s for s in range(s0, s0 + n) if f"rv{s}" not in got}
        for f in cf.as_completed(todo):
            r = got[f"rv{todo[f]}"] = f.result()
            print(f"rv{todo[f]} {r['site']}: " + ("certified, " + {True: "IDENTICAL", False: "DIFFERENT", None: "not compared"}[r["identical"]]
                  if r["certified"] else "not certified") + f", {r['seconds']} s {r.get('why', '')}"[:260], flush=True)
            json.dump(got, open(RES, "w"), indent=0, sort_keys=True)
    cert = [r for r in got.values() if r["certified"]]
    false = [k for k, r in got.items() if r["certified"] and r["identical"] is False]
    print(f"{len(got)} designs, {len(cert)} certified, {sum(r['identical'] is True for r in cert)} identical, "
          f"{sum(r['identical'] is None for r in cert)} not compared, {len(false)} false certificates {false}; "
          f"{sum(not r.get('blocks', 1) for r in cert)} certified without a memory block; "
          f"sites with an identical design: {len({r['site'] for r in cert if r['identical']})} of {len(ready)}")
    blind = [k for k, r in got.items() if not all(r.get("contents_control", [True]))]
    src = collections.Counter(r.get("source", "not stored") for r in cert)
    print(f"source check of the certified: {dict(src)}; a changed contents bit reported: "
          f"{sum(sum(r.get('contents_control', [])) for r in cert)} of {sum(len(r.get('contents_control', [])) for r in cert)}")
    return 1 if false or blind else 0


if __name__ == "__main__":
    sys.exit(main())
