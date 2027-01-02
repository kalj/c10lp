#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""One command from a Verilog file to a checked bitstream for the Vidor (make design V=FILE TOP=MODULE).

Ports by name: K = the 48 MHz clock (iCLK), A..D = inputs D1..D4, Q = output D5 (any subset of A..D).  Steps:
  1. Yosys: synth_intel -family cyclone10lp -nodsp -nobram -> out/TOP.json
  2. c10lp_netlist.py --io --out-le auto (nextpnr places the output LE too)
  3. npnr_io.py: nextpnr place / route (timing target 100 MHz, fallback regions, on-demand probing) -> asm.py
     -> out/ypnr_TOP.rbf
  4. ycheck.py --timing --fresh: Quartus with our placement and routing forced; must be equal except the RCF-mode bit,
     every branch honoured, timing positive at every corner
  5. gate.py against Quartus's normal build of the same netlist and placement, periphery identical to the
     board-tested files
Steps 4-5 use Quartus (the cross-check); without them the file is untested.  --no-check stops after step 3.
Exit 0 only if every step passed; the last line says whether the file is safe to load (SRAM:
openFPGALoader -c usb-blaster out/ypnr_TOP.rbf).

  design.py FILE.v TOP [--no-check] [--strict]   (--strict, goal C: nextpnr with the strict database; the file is
                                                  then certified by construction or the verdict lists what isn't)
"""
from __future__ import annotations

import collections
import fcntl
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # the repo root
sys.path.insert(1, os.path.join(HERE, "lib"))
import eqproof  # noqa: E402
import tablefp  # noqa: E402

OUT = os.path.join(HERE, "out")
REGIONS = "4,5,8,8;5,6,7,7;3,4,9,9;2,3,10,10"
# C10LP_REGIONS overrides the placement regions ("x0,y0,x1,y1;..." tried in turn), e.g. one LAB for a strict build;
# C10LP_OUT_REGION the output LE's box (default the first region): logic far from the pin, output LE near it (#53)
# (goal C: inside a LAB every connection is a proven rule)
REGIONS = os.environ.get("C10LP_REGIONS", REGIONS)


# #114: the device starts every register at 0; one that starts at 1 is stored inverted (its inverters go into the LUTs around it),
# before synth_intel's own step, which would keep the 1
ONLY_INIT0 = "dfflegalize -cell $_DFFE_PN0P_ 0"
# #96: a LAB has two clock enables, so a register file with one enable per word needs a LAB for every two words.  In a design
# with many enables of a few registers each, those become logic, mostly in the LUT next to the register, which was unused
FEW, MANY = 4, 16


def wide_rams() -> bool:
    """#96, in development: is there a position for a RAM of more than 9 bits ("wide": its usable data bits; C10LP_RAM106=1)?"""
    f = os.path.join(OUT, "m9kram_strict.json")
    return tablefp.ram_on() and os.path.exists(f) and any(x["ready"] and x.get("wide", 9) > 9 for x in json.load(open(f))["sites"].values())


LIBS = {"ram": "memory_libmap -logic-cost-rom 0 -lib yosys/c10lp_m9kram.txt" + (" -lib yosys/c10lp_m9kramw.txt" if wide_rams() else "") + "; ", "rom": "memory_libmap -lib yosys/c10lp_m9k.txt; "}
CELLS = {"ram": ("C10LP_M9K_RAM", "C10LP_M9K_RAMW"), "rom": ("C10LP_M9K_ROM",)}
NO_MEMORY = "it has no memory"


def mapped(src: str, top: str, kinds: tuple):
    """({kind: the blocks that synthesis makes of the design's memories with these libraries, in this order}, the module); None: Yosys can't"""
    pre = os.path.join(OUT, f"{top}_{'_'.join(kinds)}.json")
    p = subprocess.run(["yosys", "-q", "-p", f"read_verilog -lib yosys/c10lp_m9k_bb.v; read_verilog -lib yosys/c10lp_m9kram_bb.v yosys/c10lp_m9kramw_bb.v; read_verilog {src}; hierarchy -top {top}; "
                        f"proc; opt; memory -nomap; {''.join(LIBS[k] for k in kinds)}opt; flatten; opt; write_json {pre}"], capture_output=True, text=True, cwd=HERE)
    if p.returncode:
        return None, None
    mod = json.load(open(pre))["modules"][top]
    return {k: [c for c in mod["cells"].values() if c["type"] in CELLS[k]] for k in kinds}, mod


def positions(kind: str) -> set:
    """where a strict build may put a block"""
    ready = {s for s, x in json.load(open(os.path.join(OUT, f"m9k{'ram' if kind == 'ram' else ''}_strict.json")))["sites"].items() if x["ready"]}
    return ready & set(json.load(open(os.path.join(OUT, "entry106_seen.json")))["sites"]) if kind == "rom" else ready


def unsupported(src: str, top: str, *kinds) -> str | None:
    """Why a strict build can't put the design's memories into memory blocks (None: it can): ROMs ("rom"), written memories ("ram", #106),
    or both in one design."""
    blocks, mod = mapped(src, top, kinds)
    if blocks is None:
        return "Yosys can't map its memories to blocks"
    if not any(any(c["type"] in k for k in CELLS.values()) or c["type"].startswith("$mem") for c in mod["cells"].values()):
        return NO_MEMORY
    free = set()
    for k in kinds:                                      # RAMs first, as the placement does
        what = {"rom": "memory", "ram": "RAM"}[k]
        if not blocks[k]:
            return f"no memory of it fits a {what} block"
        parts = collections.Counter(re.sub(r"\.\d+$", "", n) for n, c in mod["cells"].items() if c["type"] in CELLS[k])      # <memory>.<copy>.<part>
        if big := {m: n for m, n in parts.items() if n > 1}:                   # the proof against the source pairs a block with a memory, or with its
            return f"{max(big.values())} memory blocks needed for one memory ({min(big).rsplit('.', 1)[0]}), one is supported"       # copy for one read port
        free |= positions(k)
        need, room = sum(len(blocks[x]) for x in kinds[:kinds.index(k) + 1]), len(free)
        if need > room:
            return f"{need} memory blocks needed, there are {room} supported positions"
    return next((why for k in kinds for b in blocks[k] if (why := unsupported_ram_block(b, mod) if k == "ram" else unsupported_rom_block(b))), None)


def unsupported_rom_block(block: dict) -> str | None:
    """Only its top address pins may be constant (#110)"""
    tied = [k for k, b in enumerate(block["connections"]["PORT_R_ADDR"]) if isinstance(b, str)]
    if tied != list(range(9 - len(tied), 9)):
        return f"address bits {tied} are constant, only the top ones may be: #110"
    one = [k for k in tied if block["connections"]["PORT_R_ADDR"][k] != "0"]          # the netlist step refuses these (Kepler, #106)
    return f"address bits {one} are constant and not 0" if one else None


def unsupported_ram_block(block: dict, mod: dict) -> str | None:
    """Every input pin must be a signal, except the spare address bits of a memory of 16 to 256 words, and the top data pins when nothing reads
    those bits."""
    import ynet
    con, wide = block["connections"], ynet.ram_width(block, mod)
    tied = [f"{p}[{k}]" for p in ("PORT_R_ADDR", "PORT_W_ADDR", "PORT_W_WR_DATA", "PORT_W_WR_EN") for k, b in enumerate(con[p])
            if isinstance(b, str) and not (p == "PORT_W_WR_DATA" and k >= wide)]
    bits = max([k + 1 for p in ("PORT_R_ADDR", "PORT_W_ADDR") for k, b in enumerate(con[p]) if b != "0"], default=0)
    if bits < 4:
        return f"{1 << bits} words: too few"
    if block["type"] == "C10LP_M9K_RAMW" and "1" in block["parameters"]["INIT"]:
        # no Quartus build from Verilog with contents has shown the order of the 36 bits in them yet (Kepler, #96)
        return "a RAM of more than 9 bits with starting contents"
    tied = [t for t in tied if "ADDR" not in t or int(t[t.index("[") + 1:-1]) < bits]          # the top address bits of a memory of fewer than 512 words
    return f"constant pins: {', '.join(tied)}" if tied else None


def small_enables(cells):
    """how many clock enables serve at most FEW registers"""
    n = collections.Counter(str(c["connections"]["ena"]) for c in cells if c["type"] == "dffeas" and c["connections"].get("ena", ["1"]) not in (["1"], ["0"], []))
    return sum(1 for v in n.values() if v <= FEW)


def run(cmd, what, env=None, fail=True):
    print(f"== {what}", flush=True)
    r = subprocess.run(cmd, cwd=HERE, capture_output=True, text=True, env=env)
    out = r.stdout + r.stderr
    if r.returncode and fail:
        print(out[-1500:])
        raise SystemExit(f"FAILED: {what}")
    return out if not r.returncode else None


def decode_refusal(c) -> str:
    """Why the independent decode refuses a file.  A decoder that stopped before reading the file (a switch cache built with other
    settings or tables, a crash) says nothing about the file, and mustn't look like a finding: benny's #74 pilot, 31 Dec, had 47
    designs refused as "decode incomplete" because the cache was built without the run's C10LP_PREFER."""
    if " switches decoded, " in c.stdout:
        return "decode incomplete (unknown cells or ambiguous destinations)"
    err = [ln.strip() for ln in c.stderr.splitlines() if ln.strip()]
    return "the decoder did not run, nothing is known about the file: " + (err[-1][:300] if err else f"no message, exit code {c.returncode}")


def alone(top: str):
    """The lock file of the top name, held while the process lives.  Every file of a build is named after its top module: a second build of
    that name in the same checkout would replace them midway, and the first one's verdict could end up beside the second one's bitstream
    (benny, 31 Dec: a certified design compared with another one's files, reported as different)."""
    f = open(os.path.join(OUT, f".building_{top}.lock"), "w")
    try:
        fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        raise SystemExit(f"REFUSED: another build of {top} is running in this checkout; both would write out/{top}.* and out/ypnr_{top}.*") from None
    return f


def trial_hops(top: str) -> list:
    """#84 trial table (research/84-trial293, C10LP_ENTRY84T=1): the trial table's PIPs the route of TOP uses (out/ypnr_TOP.rcf)."""
    sys.path[:0] = [os.path.join(HERE, x) for x in ("lib", "flow", "mapping", "hwtests")]
    import rcfforce as F
    t84 = {k for k in json.load(open(os.path.join(OUT, "entry84t_codes.json"))) if not k.startswith("_")}
    rcf = open(os.path.join(OUT, f"ypnr_{top}.rcf")).read()
    return sorted({f"{u}->{v}" for _s, bl in F.branches(rcf).items() for p, _d in bl for u, v in zip(p, p[1:])} & t84)


def trial_end(rbf: str, top: str, verdict: str, rc: int) -> int:
    """With C10LP_ENTRY84T=1 every file is a trial: never a certificate, never loadable; renamed .refused, whatever the checks said."""
    used = trial_hops(top)
    if os.path.exists(rbf):
        os.replace(rbf, rbf + ".refused")
    print(f"TRIAL, NOT CERTIFIED (#84 trial table on; trial PIPs used: {len(used)}: {', '.join(used) or 'none'}); {verdict}; "
          f"the file is {rbf}.refused, not to be loaded")
    return rc


def main() -> int:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if len(args) != 2:
        raise SystemExit(__doc__)
    src, top = args
    lock = alone(top)  # noqa: F841 (held until the process ends)
    # no stale result: a failed build must not leave the previous build's file in place (review T3 follow-up)
    for ext in ("", ".refused"):
        if os.path.exists(os.path.join(OUT, f"ypnr_{top}.rbf{ext}")):
            os.remove(os.path.join(OUT, f"ypnr_{top}.rbf{ext}"))
    # a ROM ($readmemh) goes to one M9K (yosys/c10lp_m9k.txt, M8); other designs synthesise as before
    # #93 (Karl, 2026-12-27, option (a)): the M9K and the embedded multiplier aren't certified (goal F), so a strict
    # build doesn't use them: a ROM and a multiply synthesise into LUT logic (synth_intel -nodsp -nobram), which strict
    # mode certifies like any logic; the hard-block mapping stays in the developer flow (DEV_UNCERTIFIED=1)
    hard = "--strict" not in sys.argv
    # #106: with the M9K entry on (C10LP_ENTRY106, the default since 2026-12-31, Karl) a strict build uses an M9K for a ROM
    rom_ok = hard or tablefp.rom_on()
    is_rom = "$readmem" in open(src).read() and rom_ok
    why_logic = "the M9K and the embedded multiplier aren't certified yet: goal F" if not tablefp.rom_on() else "not certified as a hard block: goal F"
    both = not hard and tablefp.ram_on() and unsupported(src, top, "ram", "rom") is None
    if is_rom and not hard and not both and (why := unsupported(src, top, "rom")):
        is_rom, why_logic = False, why                   # built as logic, as every ROM was before the default changed
    rom = ("read_verilog -lib yosys/c10lp_m9k_bb.v; " if is_rom else "")
    mem = (f"hierarchy -top {top}; proc; opt; memory -nomap; memory_libmap -lib yosys/c10lp_m9k.txt; " if rom else "")
    # a multiply ("*") goes to an embedded multiplier (yosys/c10lp_mul_map.v, M10)
    if hard and re.search(r"[A-Za-z0-9_\])]\s*\*\s*[A-Za-z0-9_(]", open(src).read()):
        rom = (rom or "") + "read_verilog -lib yosys/c10lp_mul_bb.v; "
        mem = (mem or f"hierarchy -top {top}; proc; ") + ("opt -nodffe -nosdff; wreduce; techmap -map +/mul2dsp.v "
               "-map yosys/c10lp_mul_map.v -D DSP_A_MAXWIDTH=18 -D DSP_B_MAXWIDTH=18 -D DSP_A_MINWIDTH=2 "
               "-D DSP_B_MINWIDTH=2 -D DSP_NAME=\\$__MUL18X18 t:\\$mul; ")
    base = f"synth_intel -family cyclone10lp -nodsp -nobram -top {top}"
    syn = f"{base} -run :map_ffs"                        # up to the register mapping
    if os.environ.get("C10LP_CARRY", "1") != "0":
        # F1 (#98): adders / counters / comparisons onto carry chains (yosys/c10lp_alu_map.v, proven by
        # tests/test_alu_map.py); the later stages refuse carry cells until they support them (ynet.pack)
        rom = (rom or "") + "read_verilog -lib yosys/c10lp_alu_bb.v; "
        syn = f"{base} -run begin:map_ffram; alumacc; techmap -map yosys/c10lp_alu_map.v; {base} -run map_ffram:map_ffs"
    if os.environ.get("C10LP_NO_ENA") == "1":
        # clock enables as logic (goal C, C2): each enabled register becomes a plain register whose LUT feeds back
        # its own output (dffunmap -ce-only before the register mapping), instead of the LAB-wide ENA line.  A pin
        # enable reaches a LAB's control mux strictly in very few LABs (one in the measured area for pin B): all 39
        # refused bigger designs of big15a used an enable, and every one of 416 without certified (2026-12-10)
        syn = f"{syn}; dffunmap -ce-only"
    is_ram = False
    if both:
        print("NOTE: the memories go to RAM and ROM blocks")
        is_ram = is_rom = True
        rom = "read_verilog -lib yosys/c10lp_m9k_bb.v; read_verilog -lib yosys/c10lp_m9kram_bb.v yosys/c10lp_m9kramw_bb.v; " + (rom or "").replace("read_verilog -lib yosys/c10lp_m9k_bb.v; ", "")
        mem = f"hierarchy -top {top}; proc; opt; memory -nomap; {LIBS['ram']}{LIBS['rom']}opt; "
    elif not hard and not is_rom and tablefp.ram_on():
        why = unsupported(src, top, "ram")
        if why != NO_MEMORY:
            print(f"NOTE: {'the memory goes to a RAM block' if why is None else f'no RAM block: {why}'}")
        if why is None:
            is_ram = True
            rom = "read_verilog -lib yosys/c10lp_m9kram_bb.v yosys/c10lp_m9kramw_bb.v; " + (rom or "")
            mem = f"hierarchy -top {top}; proc; opt; memory -nomap; {LIBS['ram']}opt; "
    run(["yosys", "-q", "-p", f"{rom}read_verilog {src}; {mem}{syn}; {base} -run map_ffs:; write_json out/{top}.json"], "Yosys")
    cells = json.load(open(os.path.join(OUT, f"{top}.json")))["modules"][top]["cells"].values()
    high = any(c["type"] == "dffeas" and c["parameters"].get("power_up") == "high" for c in cells)
    small = small_enables(cells)
    if high or small >= MANY:
        # only then: the step changes the order of the cells, and with it the placement of every design
        step = (ONLY_INIT0 if high else ONLY_INIT0 + "1") + (f" -mince {FEW + 1}" if small >= MANY else "")
        run(["yosys", "-q", "-p", f"{rom}read_verilog {src}; {mem}{syn}; {step}; {base} -run map_ffs:; write_json out/{top}.json"],
            "Yosys (" + "; ".join(["registers that start at 1, stored inverted"] * high + [f"{small} clock enables of at most {FEW} registers, as logic"] * (small >= MANY)) + ")")
    if is_ram:
        import ynet
        if n := ynet.pack_unread(os.path.join(OUT, f"{top}.json"), top):
            print(f"RAM: {n} data bits that nothing reads are left out, as Quartus does")
            # what only fed those bits goes too: Quartus removes it, a counter's top bits for instance (2 of the first 15 random designs)
            run(["yosys", "-q", "-p", f"read_json out/{top}.json; opt_clean; write_json out/{top}.json"], "Yosys (logic that only fed them)")
    if not hard and not is_rom:
        # #93 (Kepler): what a memory / multiply costs as logic, from the netlist (a quick pre-pass, ~0.02 s; catches
        # inferred memories a look at the source would miss): sizes, and the LEs the synthesised design uses
        pre = os.path.join(OUT, f"{top}_pre.json")
        subprocess.run(["yosys", "-q", "-p", f"read_verilog {src}; hierarchy -top {top}; proc; opt -nodffe -nosdff; "
                        f"memory -nomap; wreduce; write_json {pre}"], capture_output=True)
        if os.path.exists(pre):
            bits = lambda v: int(v, 2) if isinstance(v, str) else int(v)
            cells = json.load(open(pre))["modules"][top]["cells"].values()
            mems = [f"{bits(c['parameters']['SIZE'])} x {bits(c['parameters']['WIDTH'])}" for c in cells if c["type"].startswith("$mem")
                    and not (is_ram and bits(c["parameters"].get("WR_PORTS", 0)))]          # the written one is in the RAM block
            muls = [f"{bits(c['parameters']['A_WIDTH'])} x {bits(c['parameters']['B_WIDTH'])}" for c in cells if c["type"] == "$mul"]
            if mems or muls:
                les = sum(1 for c in json.load(open(os.path.join(OUT, f"{top}.json")))["modules"][top]["cells"].values()
                          if c["type"] == "cyclone10lp_lcell_comb")
                what = "; ".join([f"memory {m}" for m in mems] + [f"multiply {m}" for m in muls])
                print(f"NOTE: built as logic: {what} ({why_logic}); "
                      f"the synthesised design has {les} LUTs")
    if os.environ.get("C10LP_NO_ENA") == "1":
        # the netlist with enables as logic, proven equivalent to the normal synthesis (registers paired by the
        # source's names only: names Yosys made up differ between the two runs and would pair the wrong registers);
        # the decompile proof later relates the bitstream to this netlist, so the chain reaches the normal synthesis
        run(["yosys", "-q", "-p", f"{rom}read_verilog {src}; {mem}synth_intel -family cyclone10lp -nodsp -nobram "
             f"-top {top}; write_json out/{top}_ena.json"], "Yosys (enables in registers, for the proof)")
        sims = "read_verilog -overwrite +/intel/cyclone10lp/cells_sim.v; read_verilog -overwrite data/dffeas_equiv.v"
        prep = f"hierarchy -top {top}; proc; flatten; opt_clean; splitnets; rename -hide w:*dffeas* w:*lut* w:*.*"
        pr = eqproof.run(f"read_json out/{top}_ena.json; {sims}; {prep}; rename {top} gold; design -stash gold; "
                             f"read_json out/{top}.json; {sims}; {prep}; rename {top} gate; design -stash gate; "
                             f"design -copy-from gold -as gold gold; design -copy-from gate -as gate gate; "
                             "", eqproof.commands(10), cwd=HERE)
        if pr.returncode:
            print(pr.stdout[-800:] + pr.stderr[-800:])
            raise SystemExit("FAILED: enables as logic: not proven equivalent to the normal synthesis")
        print("enables as logic: netlist proven equivalent to the normal synthesis (Yosys equiv, registers by name)")
    import ynet as _yp
    if "--strict" in sys.argv and os.environ.get("C10LP_CARRY", "1") != "0" and (n_idle := _yp.drop_idle(os.path.join(OUT, f"{top}.json"), top)):
        print(f"carry chains: {n_idle} LE(s) with constant inputs at their starts left out (#96)")
    n_pass, passing, plain = 0, False, open(os.path.join(OUT, f"{top}.json")).read()
    if "--strict" in sys.argv and os.environ.get("C10LP_CARRY", "1") != "0" and os.environ.get("C10LP_CARRY_PASS", "1") != "0":
        passing = True
        n_pass = _yp.pass_carry(os.path.join(OUT, f"{top}.json"), top)
        if n_pass:
            print(f"carry chains: {n_pass} LE(s) only pass the carry on, where a sum has few certified ways out (LE13 / LE15, #100)")
    # a design with a ROM: if it doesn't route, further M9K sites, first with the M9K on the fabric, then in the
    # library mode (c10lp_netlist.py C10LP_ROM_SKIP / C10LP_M9K_GENERAL; as mapping/designcheck.py)
    tries = [(g, k) for g in (("1", "0") if hard else ("1",)) for k in range(int(os.environ.get("C10LP_ROM_TRIES", "6")))] if is_rom or is_ram else [("1", 0)]
    out = None
    strict = "--strict" in sys.argv
    # the chip database must have been built from the current tables and with the current goal-D flag (issue #15)
    sys.path.insert(0, os.path.join(HERE, "lib"))
    tablefp.require(os.path.join(OUT, "chipdb-strict.bba" if strict else "chipdb-10CL016.bba"),
                    ("C10LP_GOALD=1 " if tablefp.goald() else "") + ("make strict-db" if strict else "make chipdb"),
                    dict(os.environ, C10LP_STRICT="1") if strict else None)
    for gen, skip in tries:
        env = dict(os.environ, C10LP_ROM_SKIP=str(skip), C10LP_M9K_GENERAL=gen)
        if strict:
            # goal C: nextpnr with the strict database (measured / proven-rule switches only), built by
            # C10LP_STRICT=1 nextpnr/c10lp_arch_gen.py into ../nextpnr/build-strict
            env.update(C10LP_STRICT="1", NEXTPNR_BIN=os.path.join(os.environ.get("NEXTPNR_DIR") or os.path.join(HERE, "..", "nextpnr"),
                                                               "build-strict", "nextpnr-himbaechel"))
            # (NEXTPNR_DIR as the Makefile's: a worktree with other tables, e.g. an entry switched on, builds and uses its
            # own build-strict; with the shared one a flag-on strict-db replaced the default database under every
            # checkout on the machine, 2026-12-28)
        cmd = ([sys.executable, "nextpnr/c10lp_netlist.py", f"out/{top}.json", top, f"out/npnr_{top}.json", "--io",
                "--out-le", "auto"] + (["--out-region", os.environ.get("C10LP_OUT_REGION", REGIONS.split(";")[0])]
                                    if "C10LP_REGIONS" in os.environ or "C10LP_OUT_REGION" in os.environ else [])
                   + (["--pin-region", REGIONS.split(";")[0]] if "C10LP_OUT_REGION" in os.environ else []))
        nl = run(cmd, "netlist", env, fail=False)
        if nl is None and n_pass:
            # #100: a counter whose top bit is the output: with the pass elements that bit may sit where no way to the pin starts
            open(os.path.join(OUT, f"{top}.json"), "w").write(plain)
            n_pass = _yp.pass_carry(os.path.join(OUT, f"{top}.json"), top, skip_output=True)
            print(f"carry chains: the one with the output keeps its LE13 / LE15; {n_pass} LE(s) only pass the carry on in the others")
            nl = run(cmd, "netlist", env, fail=False)
        if nl is None and not is_rom:
            open(os.path.join(OUT, f"{top}.json"), "w").write(plain)
            n_pass = _yp.pass_carry(os.path.join(OUT, f"{top}.json"), top) if passing else 0
            if _yp.buffer_output(os.path.join(OUT, f"{top}.json"), top):
                print("carry chains: the output, a member of a chain, reaches its pin through an LE of its own")
        if nl is None:
            nl = run(cmd, "netlist", env)
        print(nl.strip().splitlines()[0 if is_rom else -1])
        if strict and os.environ.get("C10LP_STRICTPLACE") == "1":
            # connectivity-aware LE assignment (nextpnr/strictplace.py) into the regions file nextpnr reads; several
            # placer seeds, each with one quick router2 attempt (the remaining conflicts are shared R4 / C4 wires the
            # placer doesn't see: rd32044 routed with the 2nd seed, 2026-12-08)
            rp = f"out/npnr_{top}_regions.json"
            orig = open(os.path.join(HERE, rp)).read()
            out = None
            for psd in range(1, 10 * int(os.environ.get("C10LP_SP_SEEDS", "8")), 10):
                open(os.path.join(HERE, rp), "w").write(orig)
                sp = subprocess.run([sys.executable, "nextpnr/strictplace.py", f"out/npnr_{top}.json", REGIONS.split(";")[0],
                                     "--seed", str(psd)], cwd=HERE, capture_output=True, text=True)
                msg = (sp.stdout + sp.stderr).strip().splitlines()
                print(f"placer seed {psd}: " + (msg[-1] if msg else "no output"))
                if sp.returncode:
                    break
                env2 = dict(env, C10LP_ROUTER="router2", C10LP_SEEDS="1", C10LP_ROUNDS="1")
                out = run([sys.executable, "nextpnr/npnr_io.py", f"out/npnr_{top}.json", f"out/npnr_{top}_side.json", top,
                           "--region", REGIONS.split(";")[0], "--seeds", "1", "--rounds", "1"], "nextpnr (placed)", env2,
                          fail=False)
                if out is not None:
                    break
            if out is not None:
                break
        last = (gen, skip) == tries[-1]
        out = run([sys.executable, "nextpnr/npnr_io.py", f"out/npnr_{top}.json", f"out/npnr_{top}_side.json", top,
                   "--region", REGIONS, "--seeds", os.environ.get("C10LP_SEEDS", "20" if not is_rom else "8"),
                   "--rounds", os.environ.get("C10LP_ROUNDS", "12" if not is_rom else "3")],
                  "nextpnr place / route, assemble", env, fail=last)
        if out is not None:
            break
    print("\n".join(ln for ln in out.splitlines() if ln.startswith(("round", "  bundle", "nextpnr binary")) or "LEs from" in ln))
    rbf = os.path.join(OUT, f"ypnr_{top}.rbf")
    # the tables this build used: tablefp's fingerprint of the inputs (issue #16: the earlier hash covered every tracked
    # out/*.json, outputs such as out/regress.json too, so it changed on every regression run)
    tables_fp = tablefp.fingerprint(dict(env, C10LP_STRICT="1") if strict else env)
    print(f"tables: {tables_fp}")
    # the settings in force for this output, and the fingerprint of the chip database's tables and settings (issue #17)
    used = dict(env, C10LP_STRICT="1") if strict else env
    rec_ = {"settings": tablefp.run_settings(used), "db settings": tablefp.settings(used),
            "db fingerprint": tablefp.fingerprint(used), "tables": tables_fp}
    json.dump(rec_, open(os.path.join(OUT, f"ypnr_{top}.settings.json"), "w"), indent=1, sort_keys=True)
    print("settings: " + json.dumps(rec_["settings"], sort_keys=True))
    if not strict:
        # Kepler on #74 (2026-12-26): codes a stored measurement contradicts, written in the standard flow
        r = subprocess.run([sys.executable, "flow/certify.py", "--conflicts", top], cwd=HERE, capture_output=True, text=True)
        for ln in r.stdout.splitlines():
            if ln.startswith("WARNING:"):
                print(ln)
    if strict:
        # #88: the independent decode reads only the bitstream, so its first attempt runs alongside certify (~2 s of wall
        # time); it is used only if certify certifies, exactly as before, and discarded otherwise. A decode that fails or
        # is incomplete still stops the build as before: its result (c) is checked on the same path below (the stale-cache
        # retry, then "decode incomplete" refuses), only after certify's verdict (Kepler on #88)
        dec_ = os.path.join(OUT, f"decoded_{top}.pkl")       # the decode, reused by snetlist.py (issue #23)
        if os.path.exists(dec_):
            os.remove(dec_)
        dec_p = subprocess.Popen([sys.executable, "flow/sdecode.py", f"out/ypnr_{top}.rbf", "--save", dec_], cwd=HERE,
                                 stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        r = subprocess.run([sys.executable, "flow/certify.py", "--strict", top], cwd=HERE, capture_output=True, text=True)
        d_out, d_err = dec_p.communicate()
        c = subprocess.CompletedProcess(dec_p.args, dec_p.returncode, d_out, d_err)
        print("\n".join(r.stdout.strip().splitlines()[:1] + r.stdout.strip().splitlines()[-1:]
                        + [ln for ln in r.stdout.splitlines() if ln.startswith(("WARNING:", "NOTE:"))]))   # issue #38
        if "certified by construction" not in r.stdout:
            # #93: a refusal names what's missing, with what would unblock each hop (certify.unblock_hint)
            print("\n".join(ln for ln in r.stdout.splitlines() if ln.startswith(("  not measured:", "  ..."))))
        if "certified by construction" in r.stdout:
            # the independent check (C5): decode the file from its bits alone, decompile it and prove the netlist
            # equivalent to Yosys's (flow/snetlist.py); the decoder's switch cache is rebuilt first if a table changed
            if "older than" in c.stdout + c.stderr:
                # one rebuild at a time (several parallel strict builds each started an 8-process rebuild and ran the
                # machine out of memory, 2026-12-04): a lock, and 4 processes
                import fcntl
                with open(os.path.join(HERE, "out", ".sdecode_build.lock"), "w") as lk:
                    fcntl.flock(lk, fcntl.LOCK_EX)
                    c = subprocess.run([sys.executable, "flow/sdecode.py", f"out/ypnr_{top}.rbf", "--save", dec_], cwd=HERE,
                                       capture_output=True, text=True)
                    if "older than" in c.stdout + c.stderr:
                        subprocess.run([sys.executable, "flow/sdecode.py", "build"], cwd=HERE, capture_output=True,
                                       text=True, env=dict(os.environ, JOBS="4"))
                c = subprocess.run([sys.executable, "flow/sdecode.py", f"out/ypnr_{top}.rbf", "--save", dec_], cwd=HERE,
                                   capture_output=True, text=True)
            print("decode: " + (c.stdout.strip().splitlines() or ["(failed)"])[0])
            e = subprocess.run([sys.executable, "flow/snetlist.py", src, top, "--decoded", dec_], cwd=HERE, capture_output=True, text=True)
            print("\n".join("decompile: " + ln for ln in (e.stdout.strip().splitlines() or ["(failed)"])[-2 if "SOURCE EQ" in e.stdout or "against the source" in e.stdout else -1:]))
        # strict mode fails closed (external review 2026-12-11, T3 / T5): no certificate, an incomplete decode, no
        # proof, or a hop the assembler didn't model (other than D5's block-input mux, which the D5 bundle writes)
        why = []
        if "certified by construction" not in r.stdout:
            why.append("not certified")
        elif c.returncode:
            why.append(decode_refusal(c))
        elif e.returncode or "EQUIVALENT (" not in e.stdout:
            src_ = re.search(r"NOT PROVEN: (the synthesized netlist.*)", e.stdout)      # the source check refused it (#108, #113)
            why.append(src_[1] if src_ else "decompiled netlist not proven equivalent")
        # issue #47: a registered LE whose combinational output also leaves the LE (to another LUT or the output pin):
        # the assembler writes no output select for it (only unregistered LEs get one), Quartus sets the second-path
        # select at the LE's frame +8 (rd89007 in goal D, combout in goal C), and the decoder doesn't require it
        try:
            import ynet as _yn
            _l, _r, _p, _d = _yn.read(os.path.join(OUT, f"{top}.json"), top)
            _des, _ck = _yn.pack(_l, _r, carry=os.environ.get("C10LP_CARRY", "1") != "0", ports=_p)
            _uses = {}
            for _k, _dd in _des.items():
                for _net in _dd["inputs"].values():
                    _uses.setdefault(_net, []).append(_k)
            _outs = {n for k_, v_ in _p.items() if _d.get(k_) == "output" for n in v_}
            # validated (Kepler, #47, 2026-12-15): the LUT output is the design output (to the pin through an LE buffer;
            # 44 / 44 pattern designs identical); and, in the design as built, the ways out of the LE that designs identical to Quartus's
            # show (flow/twoout.py).  Before 1 Jan 2027 only the packed design was looked at, where the LUTs in front of a RAM are missing
            import twoout
            _ok = [k_ for k_, dd in _des.items() if dd.get("registered") and not _uses.get(dd["net"]) and dd["net"] in _outs]
            if _ok:
                print(f"NOTE: a registered LE's LUT output is the design output ({', '.join(_ok[:4])}): the validated form of #47")
            _found = twoout.cells(os.path.join(OUT, f"npnr_{top}_side.json"), os.path.join(OUT, f"npnr_{top}_routed.json"))
            _bad = twoout.refused(_found)
            if _found:
                print(f"{len(_found)} LEs hand out both outputs")
            if _bad and os.environ.get("C10LP_REGCOMB_TEST") != "1":
                why.append("a registered LE's combinational output leaves it by " + "; ".join(f"{' and '.join(w) or 'no known way'} ({k_} at LE{le})" for k_, (w, le) in list(_bad.items())[:4])
                           + ": a form of issue #47 never seen in a design identical to Quartus's")
        except (Exception, SystemExit) as _ex:           # noqa: BLE001  (fail closed if the check can't run; a
            # SystemExit too: ynet.pack's refusal ended the run before the file was renamed .refused)
            why.append(f"the registered-LE output check failed to run: {_ex}")
        mm = re.search(r"not modelled: (\{.*?\})", out or "")
        if mm:
            import ast as _ast
            um = {k: v for k, v in _ast.literal_eval(mm[1]).items() if k != "LOCAL_INTERCONNECT -> BLOCK_INPUT_MUX"}
            if um:
                why.append(f"hops the assembler didn't model: {um}")
        if why:
            if os.path.exists(rbf):
                os.replace(rbf, rbf + ".refused")
            print(f"STRICT: REFUSED ({'; '.join(why)}); the file is {rbf}.refused, not to be loaded")
            if os.environ.get("C10LP_ENTRY84T") == "1":
                print(f"TRIAL, NOT CERTIFIED (#84 trial table on; trial PIPs used: {', '.join(trial_hops(top)) or 'none'})")
            return 1
    if "--no-check" in sys.argv and strict:
        # #93: a certified file stands on its certificate and the independent check above; the Quartus cross-check is
        # validation, not what makes it safe
        if is_ram and os.environ.get("C10LP_RAM_TRIAL") == "1":
            print("NOTE: a RAM trial (C10LP_RAM_TRIAL=1): not loadable without a same-run Quartus comparison (#106)")
        if "SOURCE EQUIVALENT" not in e.stdout:            # Kepler, #108: the netlist proof alone is not the same claim; since #113 it is refused
            raise SystemExit("design.py: no proof against the source, and yet not refused: a fault of the flow")
        if os.environ.get("C10LP_ENTRY84T") == "1":
            return trial_end(rbf, top, "not cross-checked with Quartus", 0)
        print(f"-> {rbf}: certified by construction and independently checked (decode, proof) against the source; not cross-checked "
              "with Quartus (validation only)")
        return 0
    if "--no-check" in sys.argv:
        # no Quartus: certify.py grades every routing hop by its evidence (in testing: no wrong file certified so
        # far, but a statistical grade, not a proof)
        r = subprocess.run([sys.executable, "flow/certify.py", top], cwd=HERE, capture_output=True, text=True)
        print(r.stdout.strip().splitlines()[-1] if r.stdout.strip() else r.stderr[-300:])
        print(f"-> {rbf} (NOT CHECKED against Quartus: run without NOCHECK=1 before relying on it)")
        return 0
    out = run([sys.executable, "flow/ycheck.py", f"out/{top}.json", top, "--timing", "--fresh"],
              "Quartus cross-check (ycheck)")
    m = re.search(r"RCF errors (\d+).*branches honoured (\d+) / (\d+)", out)
    d = re.search(r"core bits differing (\d+)", out)
    t = "timing: PASS" in out
    print("\n".join(ln for ln in out.splitlines() if "timing:" in ln or "honoured" in ln or "core bits" in ln))
    import ycheck as _Y
    exact = bool(m and d and m[1] == "0" and m[2] == m[3] and _Y.only_rcf_bit(out))
    sys.path[:0] = [os.path.join(HERE, x) for x in ("lib", "flow", "mapping", "hwtests")]
    import explain as E
    import gate
    import rcfforce as F
    import tpatch
    import xdev
    import ycheck
    tpl, _x = ycheck.fresh_template(top)
    ref = F.Project(tpatch.job(tpl, [mm for _, mm in xdev.tpl_luts(tpl)]), E.ROOT).base_rbf
    ours = open(rbf, "rb").read()
    # #70: the header sum is validated against this design's own cross-check build (step 4 above, same run)
    try:
        href = gate.xcheck_ref(ours, top)
        errs = gate.check(ref, ours, [], extra_cells=sorted(E.core_diff(ref, ours)), header_ref=href)
    except SystemExit as e_:
        errs = [str(e_)]
    bp = os.path.join(OUT, "ypnr_blink_quartusbit.rbf")
    if os.path.exists(bp):
        board = open(bp, "rb").read()
    else:
        # no board-tested file here (a worker: bitstreams never go through the queue): the same periphery bytes from the
        # generated baseline plus data/strict_periphery.json (equal to the board file over frames 1-36, 2026-12-14)
        board = bytearray(open(os.path.join(OUT, "lo_quartus_0000.rbf"), "rb").read())
        for o, v in json.load(open(os.path.join(HERE, "data", "strict_periphery.json")))["bytes"].items():
            board[int(o)] = v
    peri = sum(ours[i] != board[i] for i in range(32 + 255, 32 + 37 * 255))
    print(f"gate: {'PASS' if not errs else errs}; periphery bytes differing from the board-tested files: {peri}")
    ok = exact and t and not errs and peri == 0
    if os.environ.get("C10LP_ENTRY84T") == "1":
        return trial_end(rbf, top, f"cross-check {'IDENTICAL' if exact else 'NOT IDENTICAL'}, timing {'PASS' if t else 'FAIL'}, gate {'PASS' if not errs else 'FAIL'}", 0 if ok else 1)
    print(f"-> {rbf}: {'all checks PASS, safe to load (SRAM)' if ok else 'checks FAILED: do not load'}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
