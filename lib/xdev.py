#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Cross-device Quartus campaign: Cyclone IV E vs Cyclone 10 LP.

Run on the machine with Quartus Prime Lite.  Builds tiny designs for several
devices, caches the uncompressed .rbf files, and reports how the bitstreams
relate (same die? same LUT bits?).  Only Quartus output is analysed; Quartus
itself is never inspected.

Subcommands
  parts                       list installed Cyclone IV E / 10 LP part names
  plan    [build options]     print the compile list and a time estimate, build nothing
  build   [build options]     compile everything that is not cached yet
  sweep   --device D --loc X,Y,N
                              16 single-minterm LUTs + mask 0 at one LE (LUT calibration)
  report                      analyse everything in --out

Typical first session (about 14 compiles):
  python3 xdev.py parts
  python3 xdev.py plan
  python3 xdev.py build --jobs 2
  python3 xdev.py report

Environment: QUARTUS_BIN (default: the first of /opt/intelFPGA_lite/21.1/quartus/bin, ~/intelFPGA_lite/21.1/quartus/bin that exists).
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import json
import os
import random
import re
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass

sys.path[:0] = [os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), d) for d in ("lib", "flow", "mapping", "hwtests")]
import rbfgeom  # noqa: E402

# quartus_map starts Quartus's IP catalog scanner (sopc_builder/bin/ip-catalog, Java) on every compile; our designs use
# no IP, and with the JVM's defaults it spread over every core: 29.4 s CPU of a 36 s build (2026-12-25 profile, one fuzz
# build: map 29.4 s, fit 4.8, asm 1.6).  One processor, the client JIT and the serial GC: map 7.7 s, and the .rbf
# byte-identical (two runs each way).  A default only: an _JAVA_OPTIONS already set is kept.
os.environ.setdefault("_JAVA_OPTIONS", "-XX:ActiveProcessorCount=1 -XX:TieredStopAtLevel=1 -XX:+UseSerialGC")
# the first install that exists: /opt (zen since 30 Dec), then ~/intelFPGA_lite (benny); QUARTUS_BIN overrides
QUARTUS_BIN = os.environ.get("QUARTUS_BIN") or next(
    (p_ for p_ in ("/opt/intelFPGA_lite/21.1/quartus/bin", os.path.expanduser("~/intelFPGA_lite/21.1/quartus/bin"))
     if os.path.isdir(p_)), "/opt/intelFPGA_lite/21.1/quartus/bin")
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # the repo root

# Determinism settings copied from Cyclone_CRAM_Mapper fuzz/config.py.
QSF_OPTIMIZATIONS_OFF = [
    ("AUTO_RAM_RECOGNITION", "OFF"),
    ("AUTO_DSP_RECOGNITION", "OFF"),
    ("AUTO_SHIFT_REGISTER_RECOGNITION", "OFF"),
    ("ALLOW_REGISTER_RETIMING", "OFF"),
    ("SYNTH_TIMING_DRIVEN_SYNTHESIS", "OFF"),
    ("PHYSICAL_SYNTHESIS_COMBO_LOGIC", "OFF"),
    ("PHYSICAL_SYNTHESIS_REGISTER_DUPLICATION", "OFF"),
    ("PHYSICAL_SYNTHESIS_REGISTER_RETIMING", "OFF"),
    ("FITTER_EFFORT", '"STANDARD FIT"'),
    ("OPTIMIZE_HOLD_TIMING", "OFF"),
    ("OPTIMIZE_MULTI_CORNER_TIMING", "OFF"),
    ("ROUTER_TIMING_OPTIMIZATION_LEVEL", "MINIMUM"),
]

# Device aliases.  Part names that your Quartus does not know are reported
# as build failures; run `parts` and add the right names with --device.
DEVICES = {
    "ce6":    ("Cyclone IV E",  "EP4CE6F17C8"),
    "c10_006": ("Cyclone 10 LP", "10CL006YU256C8G"),
    "ce15":   ("Cyclone IV E",  "EP4CE15F17C8"),
    "ce15u":  ("Cyclone IV E",  "EP4CE15U14I7"),      # same U256 package as the Vidor part
    "c10_016": ("Cyclone 10 LP", "10CL016YU256C8G"),  # Arduino MKR Vidor 4000
}
PRIM = {"Cyclone IV E": "cycloneive", "Cyclone 10 LP": "cyclone10lp"}
XRKN_MASKS = ["6996", "8E71", "D5A3", "3C5A", "9C3B", "47E2", "B16D", "2AF4"]

# Vidor MKR header pins (from vidor-libraries/VidorFPGA vidor_s_pins.qsf).
# These balls are also wired to SAMD21 GPIOs: see README before driving them.
VIDOR_PINS = {"A": "PIN_N3",   # bMKR_D[1]
              "B": "PIN_P3",   # bMKR_D[2]
              "C": "PIN_R3",   # bMKR_D[3]
              "D": "PIN_T3",   # bMKR_D[4]
              "Q": "PIN_T2"}   # bMKR_D[5]
# AX301 pins used by the repo's EP4CE6 corpus (fuzz/config.py FUZZ_PINS).
AX301_PINS = {"A": "PIN_E16", "B": "PIN_M16", "C": "PIN_M15",
              "D": "PIN_E15", "Q": "PIN_G15"}

DEFAULT_DEVICES = ["ce6", "c10_006", "ce15", "ce15u", "c10_016"]
DEFAULT_DESIGNS = ["wire", "lut:0000", "lut:FFFF", "lut:8888"]
DEFAULT_LOC = (10, 10, 0)
# Control: rebuild a pair that exists in the repo's results/golden_rbf_modeH/,
# using that script's exact Verilog/QSF (pins="repo", see repo_project()).
CONTROL = [("ce6", "lut:0000", (10, 2, 0), "repo"),
           ("ce6", "lut:DEAD", (10, 2, 0), "repo")]
# Cross-device pairs to diff in `report`.
PAIRS = [("ce6", "c10_006"), ("ce15", "c10_016"), ("ce15u", "c10_016"), ("ce6", "ce15")]


# User templates ("tpl:NAME:SPEC"): templates/NAME/top.v is any netlist of
# <family>_lcell_comb instances (+ registers) on ports A, B, C, D -> Q.  SPEC is
# "asis" (masks as written, unplaced) or one hex mask per LUT instance in file
# order, joined by "-"; then templates/NAME/locs.qsf (back-annotated placement)
# pins every cell.  See tpatch.py.
TEMPLATE_DIR = os.path.join(HERE, "templates")
_LUT_RE = re.compile(r"(_lcell_comb\s*#\(\s*\.lut_mask\(16'h)([0-9A-Fa-f]{4})(\).*?\)\s*)(\w+)(\s*\()",
                     re.S)


def tpl_luts(name: str) -> list[tuple[str, int]]:
    """(instance, mask as written) for each LUT of template NAME, in file order."""
    src = open(os.path.join(TEMPLATE_DIR, name, "top.v")).read()
    return [(m.group(4), int(m.group(2), 16)) for m in _LUT_RE.finditer(src)]


def tpl_verilog(name: str, spec: str) -> str:
    src = open(os.path.join(TEMPLATE_DIR, name, "top.v")).read()
    if spec == "asis":
        return src
    masks = iter(int(v, 16) for v in spec.split("-"))
    return _LUT_RE.sub(lambda m: f"{m.group(1)}{next(masks):04X}{m.group(3)}{m.group(4)}{m.group(5)}",
                       src)


# Multi-LUT template ("tree:M0-M1-M2-M3-MF"): four first-level LUTs on A..D, spread
# over the die, feeding one final LUT whose output drives Q.
TREE_LOCS = [(10, 10, 0), (30, 20, 12), (22, 8, 6), (36, 23, 30), (16, 21, 14)]


@dataclass(frozen=True)
class Job:
    dev: str
    design: str           # "wire" | "lut:XXXX" | "ff:base|hi|ena|sclr" (loc N odd) | "tree:M0-..-MF" | "reg:XXXX"
    loc: tuple[int, int, int]
    pins: str = "vidor"   # "vidor" | "ax301"

    @property
    def name(self) -> str:
        n = self._name()
        # a file name is at most 255 bytes: a long one (a template with many LUT masks: designs with enables as logic,
        # rd47002, 2026-12-10) keeps its start and ends in a hash of the whole name (unique, and the same every time;
        # names that fit are unchanged, so every existing cache entry still matches)
        if len(n) > 200:
            import hashlib
            n = n[:160] + "-h" + hashlib.sha256(n.encode()).hexdigest()[:24]
        return n

    def _name(self) -> str:
        d = self.design.replace(":", "")
        if self.design.startswith("zq:"):
            return f"{self.dev}__zq-{self.design[3:]}_X{self.loc[0]}Y{self.loc[1]}N{self.loc[2]}__{self.pins}"
        if self.design.startswith("xrkn:"):
            return f"{self.dev}__xrkn-{self.design[5:].replace(':', '_')}_X{self.loc[0]}Y{self.loc[1]}__{self.pins}"
        if self.design.startswith("xrk:"):
            return f"{self.dev}__xrk-{self.design[4:].replace(':', '_')}_X{self.loc[0]}Y{self.loc[1]}__{self.pins}"
        if self.design.startswith("xr2:"):
            return f"{self.dev}__xr2-{self.design[4:].replace(':', '-')}_X{self.loc[0]}Y{self.loc[1]}__{self.pins}"
        if self.design.startswith(("xr:", "xr3:")):
            _, ns, dx, nd, *dy = self.design.split(":")
            dy = f"-y{dy[0]}" if dy else ""
            head = self.design.split(":")[0]
            return f"{self.dev}__{head}-{ns}-{dx}-{nd}{dy}_X{self.loc[0]}Y{self.loc[1]}__{self.pins}"
        if self.design.startswith("oreg:"):
            _, sl, vv, *dd = self.design.split(":")
            vv += "".join(f"-{v}" for v in dd)
            return f"{self.dev}__oreg-{sl}-{vv}_X{self.loc[0]}Y{self.loc[1]}__{self.pins}"
        if self.design.startswith("ffc:"):
            _, kind, sl = self.design.split(":")
            return f"{self.dev}__ffc-{kind}-{sl}_X{self.loc[0]}Y{self.loc[1]}__{self.pins}"
        if self.design.startswith("ffe2:"):
            _, kind, k, *b = self.design.split(":")
            k += f"-b{b[0]}" if b else ""
            return f"{self.dev}__ffe2-{kind}-{k}_X{self.loc[0]}Y{self.loc[1]}__{self.pins}"
        if self.design.startswith("ffe:"):
            _, kind, k = self.design.split(":")
            return f"{self.dev}__ffe-{kind}-{k}_X{self.loc[0]}Y{self.loc[1]}__{self.pins}"
        if self.design.startswith(("chainy:", "chainz:")):
            kind_, dy, brk, spec = self.design.split(":")
            import hashlib
            hs = hashlib.sha1(spec.encode()).hexdigest()[:10]
            return f"{self.dev}__{kind_}-dy{dy}-brk{brk}-{len(spec.split('-'))}-{hs}_X{self.loc[0]}Y{self.loc[1]}N{self.loc[2]}__{self.pins}"
        if self.design.startswith("chainx:"):
            _, mode, dy, spec = self.design.split(":")
            import hashlib
            hs = hashlib.sha1(spec.encode()).hexdigest()[:10]
            return f"{self.dev}__chainx-{mode}-dy{dy}-{len(spec.split('-'))}-{hs}_X{self.loc[0]}Y{self.loc[1]}N{self.loc[2]}__{self.pins}"
        if self.design.startswith("chain:"):
            _, mode, spec = self.design.split(":")
            return f"{self.dev}__chain-{mode}-{spec}_X{self.loc[0]}Y{self.loc[1]}N{self.loc[2]}__{self.pins}"
        if self.design.startswith("ram:"):
            _, site, spec = self.design.split(":")
            return f"{self.dev}__ram-{site}-{spec}__{self.pins}"
        if self.design.startswith("rom2:"):
            _, wd, site, spec = self.design.split(":")
            return f"{self.dev}__rom2-{wd}-{site}-{spec}__{self.pins}"
        if self.design.startswith("ramp:"):
            _, mode, site, seed = self.design.split(":")
            return f"{self.dev}__ramp-{mode}-{site}-s{seed}__{self.pins}"
        if self.design.startswith("rom2p:"):
            _, wd, site, spec, seed = self.design.split(":")
            return f"{self.dev}__rom2p-{wd}-{site}-{spec}-s{seed}__{self.pins}"
        if self.design.startswith("rom:"):
            _, site, spec = self.design.split(":")
            return f"{self.dev}__rom-{site}-{spec}__{self.pins}"
        if self.design.startswith("mulx:"):
            _, site, a, q = self.design.split(":")
            return f"{self.dev}__mulx-{site}-A{a}-Q{q}__{self.pins}"
        if self.design.startswith(("romx:", "romxk:")):
            head, site, a, q = self.design.split(":")
            return f"{self.dev}__{head}-{site}-A{a}-Q{q}__{self.pins}"
        if self.design.startswith("tpl:"):
            _, tname, spec = self.design.split(":")
            return f"{self.dev}__tpl-{tname}-{spec}__{self.pins}"
        if self.design.startswith(("mux1p:", "mux1c:")):
            kind, d, a, k = self.design.split(":")
            return f"{self.dev}__{kind}-{d}-{a}-{k}_X{self.loc[0]}Y{self.loc[1]}__{self.pins}"
        if self.design.startswith(("mux4:", "mux4x:", "mux4d:")):
            kind, d, srcs = self.design.split(":")
            return f"{self.dev}__{kind}-{d}-{srcs}_X{self.loc[0]}Y{self.loc[1]}__{self.pins}"
        if self.design.startswith(("mux:", "mux1:")):
            kind, a, d, sel = self.design.split(":")
            return f"{self.dev}__{kind}-{a}-{d}-{sel}_X{self.loc[0]}Y{self.loc[1]}__{self.pins}"
        if self.design.startswith("mprobe:"):
            return f"{self.dev}__mprobe-{self.design[7:].replace(':', '_')}_X{self.loc[0]}Y{self.loc[1]}__{self.pins}"
        if self.design.startswith("lab2:"):
            _, ns, nd = self.design.split(":")
            dy = f"dy{self.loc[2]}" if self.loc[2] else ""
            return f"{self.dev}__lab2-{ns}-{nd}{dy}_X{self.loc[0]}Y{self.loc[1]}__{self.pins}"
        loc = ("" if self.design == "wire" or self.design.startswith("tree:")
               else f"_X{self.loc[0]}Y{self.loc[1]}N{self.loc[2]}")
        return f"{self.dev}__{d}{loc}__{self.pins}"


def repo_project(job: Job) -> tuple[str, str, str]:
    """(project name, Verilog, QSF) copied from the repo's
    scripts/handoff_modeh/build_d1_golden.py, so the control can be compared
    byte for byte with results/golden_rbf_modeH/."""
    x, y, n = job.loc
    mask = int(job.design.split(":")[1], 16)
    name = f"X{x}_Y{y}_N{n}_mask{mask:04X}_q211"
    v = f"""\
module {name} (input KEY1, input KEY2, input KEY3, input KEY4, output LED0);
    wire combout;
    cycloneive_lcell_comb #(
        .lut_mask(16'h{mask:04X}),
        .sum_lutc_input("datac"),
        .lpm_type("cycloneive_lcell_comb")
    ) le_inst (
        .dataa(KEY1),
        .datab(KEY2),
        .datac(KEY3),
        .datad(KEY4),
        .cin(1'b0),
        .combout(combout),
        .cout()
    );
    assign LED0 = combout;
endmodule
"""
    q = f"""\
set_global_assignment -name FAMILY "Cyclone IV E"
set_global_assignment -name DEVICE EP4CE6F17C8
set_global_assignment -name TOP_LEVEL_ENTITY {name}
set_global_assignment -name VERILOG_FILE {name}.v
set_global_assignment -name PROJECT_OUTPUT_DIRECTORY output_files
set_global_assignment -name SEED 1
set_global_assignment -name STRATIX_DEVICE_IO_STANDARD "3.3-V LVTTL"
set_global_assignment -name RESERVE_ALL_UNUSED_PINS_WEAK_PULLUP "AS INPUT TRI-STATED WITH WEAK PULL-UP"
set_global_assignment -name CYCLONEII_RESERVE_NCEO_AFTER_CONFIGURATION "USE AS REGULAR IO"
set_location_assignment PIN_E15 -to KEY1
set_location_assignment PIN_E16 -to KEY2
set_location_assignment PIN_M16 -to KEY3
set_location_assignment PIN_M15 -to KEY4
set_location_assignment PIN_G15 -to LED0
set_location_assignment LCCOMB_X{x}_Y{y}_N{n} -to "le_inst"
"""
    return name, v, q


def mprobe_targets(job: Job) -> list[tuple[int, int]]:
    """mprobe:T1X_T1Y-T2X_T2Y-...: the target LABs (at most 8), sources in LAB loc; or
    mprobe:SX_SY_SN_TX_TY-...: each target with its own source LE at LCCOMB_X{SX}_Y{SY}_N{SN}."""
    return [t[-2:] for t in mprobe_entries(job)]


FZ_MASKS = ["6996", "9669", "A5A5", "3C3C", "0FF0", "5A5A", "C33C", "6969", "96E8", "E817", "1EE1"]


def fz_entries(job: Job) -> list[tuple]:
    """fz:SEED:SX_SY_SN_TX_TY_TN[_MASK]-...: (source LE, destination LE[, index into FZ_MASKS]) per net."""
    return [tuple(int(x) for x in t.split("_")) for t in job.design.split(":")[2].split("-")]


def mprobe_entries(job: Job) -> list[tuple]:
    spec = job.design.split(":")[1]
    out = []
    for i, t in enumerate(spec.split("-")[:8]):
        v = tuple(int(x) for x in t.split("_"))
        out.append(v if len(v) == 5 else (job.loc[0], job.loc[1], 2 * i) + v)
    return out


def verilog(job: Job) -> str:
    fam = DEVICES[job.dev][0]
    if job.design.startswith("zq:"):              # zq:VARIANT: the baseline's empty design with one global setting
        return verilog(Job(job.dev, "lut:0000", job.loc, job.pins))
    if job.design.startswith(("iopin:", "iopinq:")):
        return verilog(Job(job.dev, "lut:6996", job.loc, job.pins))
    if job.design.startswith("mulx:"):
        # M10 routing corpus: an 18 x 18 multiplier (unregistered) at a DSP site, 8-bit operands from a shift register in
        # one LAB (upper bits 0), four product bits read by one LUT in another (mulx:SITE:AX_AY:QX_QY; clock B)
        p = PRIM[fam]
        return f"""module fuzz_top(input wire A, B, C, D, output wire Q);
  reg [15:0] sh = 0;
  always @(posedge B) sh <= {{sh, A ^ C ^ D}};
  wire [35:0] o;
  {p}_mac_mult #(.dataa_width(18), .datab_width(18), .dataa_clock("none"), .datab_clock("none"),
    .signa_clock("none"), .signb_clock("none")) mm (
    .dataa({{10'b0, sh[7:0]}}), .datab({{10'b0, sh[15:8]}}), .signa(1'b0), .signb(1'b0),
    .clk(B), .aclr(1'b0), .ena(1'b1), .dataout(o));
  wire [35:0] po;
  {p}_mac_out #(.dataa_width(36), .output_clock("none")) mo (.dataa(o), .clk(B), .aclr(1'b0), .ena(1'b1), .dataout(po));
  {p}_lcell_comb #(.lut_mask(16'h6996), .sum_lutc_input("datac"), .dont_touch("on"))
    mx (.dataa(po[0]), .datab(po[1]), .datac(po[2]), .datad(po[3]), .combout(Q));
endmodule
"""
    if job.design.startswith("macm:"):
        # macm:WA:WB:SA:SB:CKIN:CKOUT: cyclone10lp_mac_mult "mm" + mac_out "mo" (pinned by qsf) on dataa/datab from a shift
        # register (clock B); SA/SB = 0/1 constant signs; CKIN/CKOUT = "none" or "0" (input / output registers); Q = parity
        _, wa, wb, sa, sb, ck, cko = job.design.split(":")
        wa, wb = int(wa), int(wb)
        p = PRIM[fam]
        return f"""module fuzz_top(input wire A, B, C, D, output wire Q);
  reg [{wa + wb - 1}:0] sh = 0;
  always @(posedge B) sh <= {{sh, A ^ C ^ D}};
  wire [{wa + wb - 1}:0] o;
  {p}_mac_mult #(.dataa_width({wa}), .datab_width({wb}), .dataa_clock("{ck}"), .datab_clock("{ck}"),
    .signa_clock("none"), .signb_clock("none")) mm (
    .dataa(sh[{wa - 1}:0]), .datab(sh[{wa + wb - 1}:{wa}]), .signa(1'b{sa}), .signb(1'b{sb}),
    .clk(B), .aclr(1'b0), .ena(1'b1), .dataout(o));
  wire [{wa + wb - 1}:0] po;
  {p}_mac_out #(.dataa_width({wa + wb}), .output_clock("{cko}")) mo (.dataa(o), .clk(B), .aclr(1'b0), .ena(1'b1), .dataout(po));
  assign Q = ^po;
endmodule
"""
    if job.design.startswith("mul:"):
        # mul:MODE: an 18x18 (or 9x9) embedded multiplier fed by shift registers from A (clock B); Q = parity of the product.
        # MODE: u18, s18, u9, s9, u18ri (input registers), u18ro (output register)
        mode = job.design.split(":")[1]
        w = 9 if "9" in mode else 18
        sgn = "signed " if mode.startswith("s") else ""
        L = ["module fuzz_top(input wire A, B, C, D, output wire Q);",
             f"  reg [{2 * w - 1}:0] sh = 0;", "  always @(posedge B) sh <= {sh, A ^ C ^ D};",
             f"  wire {sgn}[{w - 1}:0] x = sh[{w - 1}:0];", f"  wire {sgn}[{w - 1}:0] y = sh[{2 * w - 1}:{w}];"]
        if mode.endswith("ri"):
            L += [f"  reg {sgn}[{w - 1}:0] xr, yr;", "  always @(posedge B) begin xr <= x; yr <= y; end",
                  f"  wire {sgn}[{2 * w - 1}:0] p = xr * yr;"]
        elif mode.endswith("ro"):
            L += [f"  reg {sgn}[{2 * w - 1}:0] p;", "  always @(posedge B) p <= x * y;"]
        else:
            L += [f"  wire {sgn}[{2 * w - 1}:0] p = x * y;"]
        L += ["  assign Q = ^p;", "endmodule"]
        return "\n".join(L) + "\n"
    if job.design.startswith("pllcnt:"):
        # pllcnt:M:D: PLL from B (48 MHz on PIN_E2), c0 = 48*M/D MHz clocks a 26-bit counter; Q = cnt[25]
        _, mm, dd = job.design.split(":")
        return f"""module fuzz_top(input wire A, B, C, D, output wire Q);
  wire [4:0] c;
  altpll #(.operation_mode("NORMAL"), .inclk0_input_frequency(20833), .intended_device_family("{fam}"),
    .lpm_type("altpll"), .pll_type("AUTO"), .compensate_clock("CLK0"),
    .clk0_multiply_by({mm}), .clk0_divide_by({dd}), .clk0_duty_cycle(50), .clk0_phase_shift("0"),
    .port_inclk0("PORT_USED"), .port_clk0("PORT_USED"), .port_areset("PORT_UNUSED"), .port_locked("PORT_UNUSED"))
    pll (.inclk({{1'b0, B}}), .clk(c));
  reg [25:0] cnt = 26'd0;
  always @(posedge c[0]) cnt <= cnt + 26'd1;
  assign Q = cnt[25];
endmodule
"""
    if job.design.startswith("pll5:"):
        # pll5:D0-D1-D2-D3-D4: altpll with all five outputs, cK = B / DK; register rK toggles on cK; Q = parity
        ds = [int(v) for v in job.design.split(":")[1].split("-")]
        par = "".join(f"    .clk{k}_multiply_by(1), .clk{k}_divide_by({d}), .clk{k}_duty_cycle(50), .clk{k}_phase_shift(\"0\"),"
                      f" .port_clk{k}(\"PORT_USED\"),\n" for k, d in enumerate(ds))
        regs = "".join(f"  reg r{k} = 1'b0;\n  always @(posedge c[{k}]) r{k} <= ~r{k} ^ A;\n" for k in range(5))
        return f"""module fuzz_top(input wire A, B, C, D, output wire Q);
  wire [4:0] c;
  altpll #(.operation_mode("NORMAL"), .inclk0_input_frequency(20833), .intended_device_family("{fam}"),
    .lpm_type("altpll"), .pll_type("AUTO"), .compensate_clock("CLK0"),
{par}    .port_inclk0("PORT_USED"), .port_areset("PORT_UNUSED"), .port_locked("PORT_UNUSED"))
    pll (.inclk({{1'b0, B}}), .clk(c));
{regs}  assign Q = r0 ^ r1 ^ r2 ^ r3 ^ r4 ^ C ^ D;
endmodule
"""
    if job.design.startswith("pllc:"):
        # pllc:K:D: altpll with c0 = B (48 MHz) and cK = B / D (K = 1..4); r0 toggles on c0, rk on cK; Q = r0 ^ rk
        _, kk, dd = job.design.split(":")
        k = int(kk)
        return f"""module fuzz_top(input wire A, B, C, D, output wire Q);
  wire [4:0] c;
  altpll #(.operation_mode("NORMAL"), .inclk0_input_frequency(20833), .intended_device_family("{fam}"),
    .lpm_type("altpll"), .pll_type("AUTO"), .compensate_clock("CLK0"),
    .clk0_multiply_by(1), .clk0_divide_by(1), .clk0_duty_cycle(50), .clk0_phase_shift("0"),
    .clk{k}_multiply_by(1), .clk{k}_divide_by({dd}), .clk{k}_duty_cycle(50), .clk{k}_phase_shift("0"),
    .port_inclk0("PORT_USED"), .port_clk0("PORT_USED"), .port_clk{k}("PORT_USED"),
    .port_areset("PORT_UNUSED"), .port_locked("PORT_UNUSED"))
    pll (.inclk({{1'b0, B}}), .clk(c));
  reg r0 = 1'b0, rk = 1'b0;
  always @(posedge c[0]) r0 <= ~r0 ^ A;
  always @(posedge c[{k}]) rk <= ~rk ^ C ^ D;
  assign Q = r0 ^ rk;
endmodule
"""
    if job.design.startswith("plllock:"):
        # plllock:K (#65, Kepler: other drivers at the die edges): a PLL at location PLL_K whose `locked` output feeds a
        # LUT, so the back-annotated route of `locked` shows where the PLL enters the routing (mapping/primloc.py)
        p = PRIM[fam]
        return f"""module fuzz_top(input wire A, B, C, D, output wire Q);
  wire [4:0] c; wire lk;
  altpll #(.operation_mode("NORMAL"), .inclk0_input_frequency(20833), .intended_device_family("{fam}"),
    .lpm_type("altpll"), .pll_type("AUTO"), .compensate_clock("CLK0"),
    .clk0_multiply_by(1), .clk0_divide_by(1), .clk0_duty_cycle(50), .clk0_phase_shift("0"),
    .port_inclk0("PORT_USED"), .port_clk0("PORT_USED"), .port_areset("PORT_UNUSED"), .port_locked("PORT_USED"))
    pll (.inclk({{1'b0, B}}), .clk(c), .locked(lk));
  {p}_lcell_comb #(.lut_mask(16'h6996), .sum_lutc_input("datac"), .dont_touch("on")) l
    (.dataa(lk), .datab(A), .datac(C), .datad(D), .combout(Q));
endmodule
"""
    if job.design.startswith("pll:"):
        # pll:M:D: altpll from B (48 MHz input assumed), c0 = B * M / D clocks a toggle register r -> Q
        _, mm, dd, *mode = job.design.split(":")          # optional: operation_mode (default NORMAL), phase (ps), duty (%)
        phase = mode[1] if len(mode) > 1 else "0"
        duty = mode[2] if len(mode) > 2 else "50"
        extra = ""                                          # optional 4th: '+'-joined tokens bwHIGH / cpN / lcN / lrX
        for tok in (mode[3].split("+") if len(mode) > 3 else []):
            key, val = tok[:2], tok[2:]
            extra += {"bw": f'.bandwidth_type("{val}")', "cp": f".charge_pump_current({val})",
                      "lc": f".loop_filter_c({val})", "lr": f'.loop_filter_r(" {val}")'}[key] + ", "
        extra = f"    {extra}\n" if extra else ""
        return f"""module fuzz_top(input wire A, B, C, D, output wire Q);
  wire [4:0] c;
  altpll #(.operation_mode("{mode[0] if mode else 'NORMAL'}"), .inclk0_input_frequency(20833), .intended_device_family("{fam}"),
    .lpm_type("altpll"), .pll_type("AUTO"), .compensate_clock("CLK0"),
    .clk0_multiply_by({mm}), .clk0_divide_by({dd}), .clk0_duty_cycle({duty}), .clk0_phase_shift("{phase}"),
{extra}
    .port_inclk0("PORT_USED"), .port_clk0("PORT_USED"), .port_areset("PORT_UNUSED"), .port_locked("PORT_UNUSED"))
    pll (.inclk({{1'b0, B}}), .clk(c));
  reg r = 1'b0;
  always @(posedge c[0]) r <= ~r ^ A ^ C ^ D;
  assign Q = r;
endmodule
"""
    if job.design.startswith("gclk:"):
        return verilog(Job(job.dev, "ffe2:ena:0", job.loc, job.pins))
    if job.design.startswith("iox:"):
        _, _pin, var = job.design.split(":")
        return verilog(Job(job.dev, f"io:{var}", job.loc, job.pins))
    if job.design.startswith("io:"):
        # io:VARIANT: lut:6996 at job.loc with one I/O setting changed (IO_VARIANTS); IO_VERILOG variants also
        # rewrite how Q is driven from lut_out
        v = verilog(Job(job.dev, "lut:6996", job.loc, job.pins))
        drive = IO_VERILOG.get(job.design.split(":")[1])
        if drive:
            v = v.replace("  assign Q = lut_out;", drive)
        return v
    if job.design == "wire":
        return ("module fuzz_top(input wire A, B, C, D, output wire Q);\n"
                "  assign Q = A;\nendmodule\n")
    if job.design.startswith("tree:"):
        m = [int(v, 16) for v in job.design[5:].split("-")]
        cells = []
        for i in range(4):
            cells.append(f"""  {PRIM[fam]}_lcell_comb #(.lut_mask(16'h{m[i]:04X}), .sum_lutc_input("datac"),
    .dont_touch("on")) l{i} (.dataa(A), .datab(B), .datac(C), .datad(D), .combout(t[{i}]));""")
        cells.append(f"""  {PRIM[fam]}_lcell_comb #(.lut_mask(16'h{m[4]:04X}), .sum_lutc_input("datac"),
    .dont_touch("on")) lf (.dataa(t[0]), .datab(t[1]), .datac(t[2]), .datad(t[3]), .combout(Q));""")
        return ("module fuzz_top(input wire A, B, C, D, output wire Q);\n  wire [3:0] t;\n"
                + "\n".join(cells) + "\nendmodule\n")
    if job.design.startswith("prim:"):
        # prim:KIND (#65, the LAB grid's hole): one hard block of the configuration logic, its output through a LUT to Q,
        # so the back-annotated route of that output shows where Quartus placed the block (mapping/primloc.py).  Port
        # names as in the device family's primitive library; a wrong one fails analysis, which mapping/primloc.py reports
        p = PRIM[fam]
        kind = job.design.split(":")[1]
        inst = {
            "osc": f"  {p}_oscillator o (.oscena(A), .clkout(w));",
            "crc": f"  {p}_crcblock o (.clk(A), .shiftnld(B), .ldsrc(C), .crcerror(w));",
            "rub": f"  {p}_rublock o (.clk(A), .shiftnld(B), .captnupdt(C), .regin(D), .rsttimer(1'b0), .rconfig(1'b0), .regout(w));",
            "jtag": f"  {p}_jtag o (.tdouser(A), .tdiutap(w));",
        }[kind]
        return (f"module fuzz_top(input wire A, B, C, D, output wire Q);\n  wire w;\n{inst}\n"
                f"  {p}_lcell_comb #(.lut_mask(16'h6996), .sum_lutc_input(\"datac\"), .dont_touch(\"on\")) l "
                f"(.dataa(w), .datab(B), .datac(C), .datad(D), .combout(Q));\nendmodule\n")
    if job.design.startswith("fz:"):
        # fz:SEED:SX_SY_SN_TX_TY_TN-...: a routing fuzz base (goal D, D-R2; mapping/rcffuzz.py): net i runs from src i
        # (a LUT of the pins, its own mask) to dst i (a single-input LUT), each at a given LE anywhere on the die, so
        # its route can be forced through a chosen switch; the dst outputs XOR-tree to Q (the tree placed by Quartus)
        p = PRIM[fam]
        ent = fz_entries(job)
        rnd = random.Random(int(job.design.split(":")[1]))
        cells, outs = [], []
        for i in range(len(ent)):
            mk = rnd.choice(FZ_MASKS)
            if len(ent[i]) > 6:                          # a 7th field pins the mask (mapping/fzreduce.py: a subset of a
                mk = FZ_MASKS[ent[i][6]]                 # build keeps each net's original mask)
            # #65: an 8th field K (0..3) marks a pin net: input "ABCD"[K] is moved to a pin (pin set "vidor+X-PIN") and
            # feeds this source LUT only; every other net's LUT gets a constant there, so the pin's route has one branch
            # and can be forced as one path
            own = "ABCD"[ent[i][7]] if len(ent[i]) > 7 else None
            moved = {o.split("-", 1)[0] for o in job.pins[len("vidor+"):].split(",")} if job.pins.startswith("vidor+") else set()
            ins = [c if (c not in moved or c == own) else "1'b0" for c in "ABCD"]
            cells.append(f"""  {p}_lcell_comb #(.lut_mask(16'h{mk}), .sum_lutc_input("datac"), .dont_touch("on"))
    src{i} (.dataa({ins[0]}), .datab({ins[1]}), .datac({ins[2]}), .datad({ins[3]}), .combout(s[{i}]));
  {p}_lcell_comb #(.lut_mask(16'h5555), .sum_lutc_input("datac"), .dont_touch("on")) dst{i} (.dataa(s[{i}]), .combout(d[{i}]));""")
            outs.append(f"d[{i}]")
        lvl, k = outs, 0
        while len(lvl) > 1:
            nxt = []
            for j in range(0, len(lvl), 4):
                grp = (lvl[j:j + 4] + ["1'b0"] * 4)[:4]
                cells.append(f"""  {p}_lcell_comb #(.lut_mask(16'h6996), .sum_lutc_input("datac"), .dont_touch("on"))
    x{k} (.dataa({grp[0]}), .datab({grp[1]}), .datac({grp[2]}), .datad({grp[3]}), .combout(x[{k}]));""")
                nxt.append(f"x[{k}]")
                k += 1
            lvl = nxt
        return (f"module fuzz_top(input wire A, B, C, D, output wire Q);\n  wire [{len(ent) - 1}:0] s, d;\n"
                f"  wire [{max(k, 1) - 1}:0] x;\n" + "\n".join(cells) + f"\n  assign Q = {lvl[0]};\nendmodule\n")
    if job.design.startswith("mprobe:"):
        # mprobe:T1X_T1Y-T2X_T2Y-...[:SEED]: mux-probe base (goal C, R2).  Source LEs src_i in LAB loc (pins A..D,
        # distinct masks); each drives dst_i, a single-input LE (dataa only) alone in target LAB i, so that LAB's
        # line-select area holds exactly one selection; dst outputs XOR-tree back to the source LAB -> Q.
        p = PRIM[fam]
        tg = mprobe_targets(job)
        masks = ["6996", "9669", "A5A5", "3C3C", "0FF0", "5A5A", "C33C", "6969"]
        collect = job.design.split(":")[-1] == "c"            # mprobe:SPEC:DSTSLOT:c
        cells, outs = [], []
        for i in range(len(tg)):
            cells.append(f"""  {p}_lcell_comb #(.lut_mask(16'h{masks[i]}), .sum_lutc_input("datac"), .dont_touch("on"))
    src{i} (.dataa(A), .datab(B), .datac(C), .datad(D), .combout(s[{i}]));
  {p}_lcell_comb #(.lut_mask(16'h5555), .sum_lutc_input("datac"), .dont_touch("on")) dst{i} (.dataa(s[{i}]), .combout(d[{i}]));""")
            if collect:
                # a collector in the LAB to the right: dst's output leaves by a direct neighbour link, with no driver
                # cells in the target LAB (they were most of the target's background, frames +12..+15)
                cells.append(f"""  {p}_lcell_comb #(.lut_mask(16'h5555), .sum_lutc_input("datac"), .dont_touch("on")) col{i} (.dataa(d[{i}]), .combout(c[{i}]));""")
                outs.append(f"c[{i}]")
            else:
                outs.append(f"d[{i}]")
        lvl, k = outs, 0
        while len(lvl) > 1:
            nxt = []
            for j in range(0, len(lvl), 4):
                grp = (lvl[j:j + 4] + ["1'b0"] * 4)[:4]
                cells.append(f"""  {p}_lcell_comb #(.lut_mask(16'h6996), .sum_lutc_input("datac"), .dont_touch("on"))
    x{k} (.dataa({grp[0]}), .datab({grp[1]}), .datac({grp[2]}), .datad({grp[3]}), .combout(x[{k}]));""")
                nxt.append(f"x[{k}]")
                k += 1
            lvl = nxt
        return (f"module fuzz_top(input wire A, B, C, D, output wire Q);\n  wire [{len(tg) - 1}:0] s, d, c;\n"
                f"  wire [{max(k, 1) - 1}:0] x;\n" + "\n".join(cells) + f"\n  assign Q = {lvl[0]};\nendmodule\n")
    if job.design.startswith(("xr:", "xr3:")):
        # xr:NS:DX:ND[:DY]: source LE (slot NS, pins A..D) in LAB (x, y); dst LE (slot ND) in LAB (x+DX, y)
        # reads only the source (dataa), other inputs unconnected; dst -> Q.  One net crosses LABs.
        # xr3: the same, but dst = t & (A | B), so the source must take another physical input.
        p = PRIM[fam]
        three = job.design.startswith("xr3:")
        return f"""module fuzz_top(input wire A, B, C, D, output wire Q);
  wire t;
  {p}_lcell_comb #(.lut_mask(16'h6996), .sum_lutc_input("datac"), .dont_touch("on"))
    src (.dataa(A), .datab(B), .datac(C), .datad(D), .combout(t));
  {p}_lcell_comb #(.lut_mask(16'h{"A8A8" if three else "5555"}), .sum_lutc_input("datac"), .dont_touch("on"))
    dst (.dataa(t), {".datab(A), .datac(B), " if three else ""}.combout(Q));
endmodule
"""
    if job.design.startswith("oreg:"):
        # oreg:S:V: src LE at slot S (LUT of pins + its FF, clock B). dst1 (slot 20) and dst2 (slot 24) in the same LAB read
        # src's combinational and registered outputs on dataa: V=0 dst1 <- comb, dst2 <- reg; V=1 swapped.  Q = dst1 ^ dst2 (qo).
        _, sl, vv, *_dsts = job.design.split(":")
        p = PRIM[fam]
        a, b = {"0": ("c", "q"), "1": ("q", "c"), "2": ("q", "q")}[vv]     # V=2: both read the FF
        return f"""module fuzz_top(input wire A, B, C, D, output wire Q);
  wire c, q, o1, o2;
  {p}_lcell_comb #(.lut_mask(16'h9696), .sum_lutc_input("datac"), .dont_touch("on"))
    src (.dataa(A), .datab(C), .datac(D), .combout(c));
  dffeas fs (.d(c), .clk(B), .ena(1'b1), .sclr(1'b0), .clrn(1'b1), .prn(1'b1), .sload(1'b0), .asdata(1'b0), .q(q));
  {p}_lcell_comb #(.lut_mask(16'h5555), .sum_lutc_input("datac"), .dont_touch("on")) d1 (.dataa({a}), .combout(o1));
  {p}_lcell_comb #(.lut_mask(16'h3333), .sum_lutc_input("datac"), .dont_touch("on")) d2 (.datab({b}), .combout(o2));
  {p}_lcell_comb #(.lut_mask(16'h6666), .sum_lutc_input("datac"), .dont_touch("on")) qo (.dataa(o1), .datab(o2), .combout(Q));
endmodule
"""
    if job.design.startswith("ffc:"):
        # ffc:KIND:S: ffe2:KIND:F, but the control comes from an LE in the same LAB (slot S, t = C ^ D) instead of the pin C,
        # so the control-line mux has a known local source.
        _, kind, sl = job.design.split(":")
        v = verilog(Job(job.dev, f"ffe2:{kind}:F", job.loc, job.pins))
        v = v.replace("  wire [3:0] d, r;", "  wire [3:0] d, r;\n  wire t;\n"
                      f"  {PRIM[fam]}_lcell_comb #(.lut_mask(16'h6666), .sum_lutc_input(\"datac\"), .dont_touch(\"on\"))\n"
                      "    ctl (.dataa(C), .datab(D), .combout(t));")
        for port in ("ena", "sclr", "clrn", "clk"):
            v = v.replace(f".{port}(C)", f".{port}(t)")
        return v
    if job.design.startswith("ffe2:"):
        # ffe2:KIND:K[:BASE]: like ffe:, on LEs BASE..BASE+3 (default 0), but with dffeas primitives (so Quartus can't fold the control into the
        # LUT) and a pinned parity LUT that also reads C, so C is routed into the LAB in every variant.
        _, kind, kk = job.design.split(":")[:3]
        k = int(kk, 16)
        p = PRIM[fam]
        L = ["module fuzz_top(input wire A, B, C, D, output wire Q);", "  wire [3:0] d, r;"]
        masks = ["6666", "8888", "EEEE", "9999"]
        for i in range(4):
            L.append(f"  {p}_lcell_comb #(.lut_mask(16'h{masks[i]}), .sum_lutc_input(\"datac\"), .dont_touch(\"on\"))\n"
                     f"    l{i} (.dataa(A), .datab(D), .combout(d[{i}]));")
            use = k >> i & 1
            ena = "C" if use and kind == "ena" else "1'b1"
            sclr = "C" if use and kind == "sclr" else "1'b0"
            clrn = "C" if use and kind == "aclr" else "1'b1"
            sload, asdata = ("C", "A") if use and kind == "sload" else ("1'b0", "1'b0")
            clk = "C" if use and kind == "clk" else "B"
            L.append(f"  dffeas f{i} (.d(d[{i}]), .clk({clk}), .ena({ena}), .sclr({sclr}), .clrn({clrn}), .prn(1'b1),"
                     f" .sload({sload}), .asdata({asdata}), .q(r[{i}]));")
        if kind == "osel":                      # parity reads r[i] if bit i of K, else d[i]; all FFs kept
            L[1] = "  wire [3:0] d, r, s;"
            L.extend(f"  assign s[{i}] = {'r' if k >> i & 1 else 'd'}[{i}];" for i in range(4))
            L.append("  wire pa, an;")
            L.append(f"  {p}_lcell_comb #(.lut_mask(16'h6996), .sum_lutc_input(\"datac\"), .dont_touch(\"on\"))\n"
                     "    par (.dataa(s[0]), .datab(s[1]), .datac(s[2]), .datad(s[3]), .combout(pa));")
            L.append(f"  {p}_lcell_comb #(.lut_mask(16'hFFFE), .sum_lutc_input(\"datac\"), .dont_touch(\"on\"))\n"
                     "    anyr (.dataa(r[0]), .datab(r[1]), .datac(r[2]), .datad(r[3]), .combout(an));")
            L.append(f"  {p}_lcell_comb #(.lut_mask(16'h6666), .sum_lutc_input(\"datac\"), .dont_touch(\"on\"))\n"
                     "    qo (.dataa(pa), .datab(an), .combout(Q));")
        else:
            L.append(f"  {p}_lcell_comb #(.lut_mask(16'h6996), .sum_lutc_input(\"datac\"), .dont_touch(\"on\"))\n"
                     "    par (.dataa(r[0]), .datab(r[1]), .datac(r[2]), .datad(r[3] ^ C), .combout(Q));")
        L.append("endmodule")
        return "\n".join(L) + "\n"
    if job.design.startswith("ffe:"):
        # ffe:KIND:K: four registers r0..r3 (D = LUT of A, B in the same LE), clock B; register i uses the
        # control C (KIND "ena": clock enable, "sclr": synchronous clear) iff bit i of K is set.
        # Q = parity of r0..r3.
        _, kind, kk = job.design.split(":")
        k = int(kk, 16)
        p = PRIM[fam]
        L = ["module fuzz_top(input wire A, B, C, D, output wire Q);", "  reg [3:0] r = 4'd0;", "  wire [3:0] d;"]
        masks = ["6666", "8888", "EEEE", "9999"]
        for i in range(4):
            L.append(f"  {p}_lcell_comb #(.lut_mask(16'h{masks[i]}), .sum_lutc_input(\"datac\"), .dont_touch(\"on\"))\n"
                     f"    l{i} (.dataa(A), .datab(D), .combout(d[{i}]));")
            if k >> i & 1:
                body = f"if (C) r[{i}] <= d[{i}];" if kind == "ena" else f"if (C) r[{i}] <= 1'b0; else r[{i}] <= d[{i}];"
            else:
                body = f"r[{i}] <= d[{i}];"
            L.append(f"  always @(posedge B) {body}")
        L.append("  assign Q = ^r;")
        L.append("endmodule")
        return "\n".join(L) + "\n"
    if job.design.startswith(("chainy:", "chainz:")):
        # #98: chainy:DY:BRK:M0-M1-...: an arithmetic chain, every LE pinned as chainx (consecutive, next LAB at y + DY),
        # the output from the last LE only (so the routing is the same whether or not the chain is cut); BRK >= 0 cuts the
        # link into LE BRK (it starts a new chain: no cin). Whole vs cut differ only in that link and LE BRK's carry-in.
        _, _dy, brk, spec = job.design.split(":")
        brk = int(brk)
        ms = [int(v, 16) for v in spec.split("-")]
        p = PRIM[fam]
        L = ["module fuzz_top(input wire A, B, C, D, output wire Q);", f"  wire [{len(ms) - 1}:0] y; wire [{len(ms)}:0] c;"]
        for i, m in enumerate(ms):
            cin = f", .cin(c[{i}])" if i and i != brk else ""
            cout = f", .cout(c[{i + 1}])" if i + 1 < len(ms) and i + 1 != brk else ""
            L.append(f"  {p}_lcell_comb #(.lut_mask(16'h{m:04X}), .sum_lutc_input(\"cin\"), .dont_touch(\"on\"))\n"
                     f"    e{i} (.dataa(A), .datab(B), .datad(D){cin}{cout}, .combout(y[{i}]));")
        # chainz: both segment ends observed (Q = y[BRK - 1] ^ y[last]) in the whole and the cut variant alike
        # (chainz with BRK = -k < -1: the whole chain, observing y[k - 1] too, the routing of the cut-at-k variant)
        obs = brk if brk > 0 else (-brk if job.design.startswith("chainz:") and brk < -1 else 0)
        L.append(f"  assign Q = y[{len(ms) - 1}] ^ y[{obs - 1}];" if job.design.startswith("chainz:") and obs
                 else f"  assign Q = y[{len(ms) - 1}];")
        L.append("endmodule")
        return "\n".join(L) + "\n"
    if job.design.startswith("chainx:"):
        # #98 (F1): chainx:MODE:DY:M0-M1-...: any number of LEs, every one pinned (qsf below): consecutive slots from
        # job.loc, continuing at N0 of the LAB at y + DY when a LAB is full. MODE "arith" links cout -> cin; "plain" leaves
        # cin unused (the same placement, for the difference). Inputs as chain: (dataa = A, datab = B, datad = D).
        _, mode, _dy, spec = job.design.split(":")
        ms = [int(v, 16) for v in spec.split("-")]
        p = PRIM[fam]
        L = ["module fuzz_top(input wire A, B, C, D, output wire Q);", f"  wire [{len(ms) - 1}:0] y; wire [{len(ms)}:0] c;"]
        # MODE "arithc<K>" (#98, condition 4): as arith, but LE K's LUT c input is datac (sum_lutc_input), its carry
        # still linked: with a c-free mask the function is the same, so the difference isolates that choice
        # MODE "arithcd<K>" (#98, condition 4b): as arithc<K>, but LE K's datac is connected to input C (its mask may then
        # depend on c): against "arith" with the same masks, c = C instead of the carry-in
        cd = mode.startswith("arithcd")
        ck = int(mode[7:] if cd else mode[6:]) if mode.startswith("arithc") else -1
        for i, m in enumerate(ms):
            arith = mode == "arith" or ck >= 0
            cin = ((f", .cin(c[{i}])" if i else "") + f", .cout(c[{i + 1}])") if arith else ""
            sumc = '"cin"' if arith and i != ck else '"datac"'
            dc = ", .datac(C)" if cd and i == ck else ""
            L.append(f"  {p}_lcell_comb #(.lut_mask(16'h{m:04X}), .sum_lutc_input({sumc}), .dont_touch(\"on\"))\n"
                     f"    e{i} (.dataa(A), .datab(B){dc}, .datad(D){cin}, .combout(y[{i}]));")
        L.append("  assign Q = ^y;")
        L.append("endmodule")
        return "\n".join(L) + "\n"
    if job.design.startswith("chain:"):
        # chain:MODE:M0-M1-M2-M3: four LEs in one LAB, dataa = A, datab = B (LE 0..3 also see C, D
        # on datad).  MODE "arith" links cout -> cin (arithmetic mode); "plain" leaves cin unused.
        _, mode, spec = job.design.split(":")
        ms = [int(v, 16) for v in spec.split("-")]
        p = PRIM[fam]
        L = ["module fuzz_top(input wire A, B, C, D, output wire Q);", "  wire [3:0] y; wire [4:0] c;",
             ]
        for i, m in enumerate(ms):
            cin = ((f", .cin(c[{i}])" if i else "") + f", .cout(c[{i + 1}])") if mode == "arith" else ""
            sumc = '"cin"' if mode == "arith" else '"datac"'
            datac = ""                       # same inputs (A, B, D) in both modes
            L.append(f"  {p}_lcell_comb #(.lut_mask(16'h{m:04X}), .sum_lutc_input({sumc}), .dont_touch(\"on\"))\n"
                     f"    e{i} (.dataa(A), .datab(B){datac}, .datad(D){cin}, .combout(y[{i}]));")
        L.append("  assign Q = ^y;")
        L.append("endmodule")
        return "\n".join(L) + "\n"
    if job.design.startswith("rr:"):
        # rr:SITE:MODE: 9x512 M9K at SITE in ROM (MODE rom) or single-port RAM (MODE ram: wren = D, data = {9{C}}) mode,
        # same pinned address counter (clock B, enable A) and Q = q[0] in both, so only the write port differs.
        mode = job.design.split(":")[2]
        op = "ROM" if mode == "rom" else "SINGLE_PORT"
        wr = "" if mode == "rom" else ", .wren_a(D), .data_a({9{C}})"
        extra = "" if mode == "rom" else '.read_during_write_mode_port_a("OLD_DATA"), '
        return f"""module fuzz_top(input wire A, B, C, D, output wire Q);
  reg [8:0] a = 9'd0;
  always @(posedge B) if (A) a <= a + 9'd1;
  wire [8:0] q;
  altsyncram #(.operation_mode("{op}"), .width_a(9), .widthad_a(9), .numwords_a(512), {extra}
    .lpm_type("altsyncram"), .ram_block_type("M9K"), .outdata_reg_a("UNREGISTERED"),
    .init_file("rom.mif"), .intended_device_family("{fam}")) u (
    .clock0(B), .address_a(a), .q_a(q){wr});
  assign Q = q[0] ^ (D & C & 1'b0);
endmodule
"""
    if job.design.startswith("ram:"):
        # ram:SITE:SPEC: 9x512 single-port RAM, address = 9-bit counter (clock B, enable A), write enable =
        # D (D4), write data = {9{C}} (D3).  Q = q[0] (read-during-write: old data).
        return f"""module fuzz_top(input wire A, B, C, D, output wire Q);
  reg [8:0] a = 9'd0;
  always @(posedge B) if (A) a <= a + 9'd1;
  wire [8:0] q;
  altsyncram #(.operation_mode("SINGLE_PORT"), .width_a(9), .widthad_a(9), .numwords_a(512),
    .lpm_type("altsyncram"), .ram_block_type("M9K"), .outdata_reg_a("UNREGISTERED"),
    .read_during_write_mode_port_a("OLD_DATA"),
    .init_file("rom.mif"), .intended_device_family("{fam}")) u (
    .clock0(B), .address_a(a), .wren_a(D), .data_a({{9{{C}}}}), .q_a(q));
  assign Q = q[0];
endmodule
"""
    if job.design.startswith("rom2:"):
        # General M9K ROM layout W x D: an address counter (D2 clock, D1 enable) and
        # D5 = parity of all W output bits, so Quartus stores every bit.
        _, wd, _site, _spec = job.design.split(":")
        w, d = (int(v) for v in wd.split("x"))
        ab = (d - 1).bit_length()
        return f"""module fuzz_top(input wire A, B, C, D, output wire Q);
  reg [{ab - 1}:0] a = {ab}'d0;
  always @(posedge B) if (A) a <= a + {ab}'d1;
  wire [{w - 1}:0] q;
  altsyncram #(.operation_mode("ROM"), .width_a({w}), .widthad_a({ab}), .numwords_a({d}),
    .lpm_type("altsyncram"), .ram_block_type("M9K"), .outdata_reg_a("UNREGISTERED"),
    .init_file("rom.mif"), .intended_device_family("{fam}")) u (
    .clock0(B), .address_a(a), .q_a(q));
  assign Q = ^q;
endmodule
"""
    if job.design.startswith("ramp:"):
        # ramp:MODE:SITE:SEED (#106, RAM): a 9x512 block with its read address a, write address w, data d and write enable we in 28 registers,
        # one shift register from pin A, placed from SEED around the site (qsf()); the same logic and places in every MODE, so only the
        # block's mode and its write inputs differ.  rom | spold, spnew (single port, address a, read during write: old / new data) |
        # sdpold, sdpany (simple dual port: writes at w, reads at a; old data / don't care).  The clock B is on the global pin E2.
        # sdpoldq: sdpold with each read bit taken by a register of its own, placed from SEED too (to 12 columns away, mostly in the block's
        # row), so that what follows the block's output buffer differs from build to build (benny, 1 Jan: in the others it never does).
        # sdpnWxD: sdpold with a block of W bits (1-9) by D words (a power of two to 512); the pins it doesn't need aren't connected.
        mode = job.design.split(":")[1]
        nw, nd = (int(v) for v in mode[4:].split("x")) if mode.startswith("sdpn") else (9, 512)
        na = nd.bit_length() - 1
        extra, ports = {
            "rom": ('.operation_mode("ROM")', ".address_a(a), .q_a(q)"),
            "spold": ('.operation_mode("SINGLE_PORT"), .read_during_write_mode_port_a("OLD_DATA")', ".address_a(a), .q_a(q), .wren_a(we), .data_a(d)"),
            "spnew": ('.operation_mode("SINGLE_PORT"), .read_during_write_mode_port_a("NEW_DATA_NO_NBE_READ")',
                      ".address_a(a), .q_a(q), .wren_a(we), .data_a(d)"),
            "sdpold": ('.operation_mode("DUAL_PORT"), .read_during_write_mode_mixed_ports("OLD_DATA")', ""),
            "sdpany": ('.operation_mode("DUAL_PORT"), .read_during_write_mode_mixed_ports("DONT_CARE")', "")}["sdpold" if mode == "sdpoldq" or mode.startswith("sdpn") else mode]
        if mode.startswith("sdp"):
            extra += f', .width_b({nw}), .widthad_b({na}), .numwords_b({nd}), .outdata_reg_b("UNREGISTERED"), .address_reg_b("CLOCK0")'
            ports = ".address_a(w), .wren_a(we), .data_a(d), .address_b(a), .q_b(q)"
            if mode.startswith("sdpn"):
                ports = f".address_a(w[{na - 1}:0]), .wren_a(we), .data_a(d[{nw - 1}:0]), .address_b(a[{na - 1}:0]), .q_b(q)"
        return f"""module fuzz_top(input wire A, B, C, D, output wire Q);
  (* keep *) reg [8:0] a = 0;
  (* keep *) reg [8:0] w = 0;
  (* keep *) reg [8:0] d = 0;
  (* keep *) reg we = 0;
  always @(posedge B) {{we, d, w, a}} <= {{d, w, a, A}};
  wire [{nw - 1}:0] q;
  altsyncram #({extra}, .width_a({nw}), .widthad_a({na}), .numwords_a({nd}), .lpm_type("altsyncram"), .ram_block_type("M9K"),
    .outdata_reg_a("UNREGISTERED"), .init_file("rom.mif"), .intended_device_family("{fam}")) u (.clock0(B), {ports});
""" + ("""  (* keep *) reg [8:0] s = 0;
  always @(posedge B) s <= q;
  assign Q = ^s ^ we;
endmodule
""" if mode == "sdpoldq" else """  assign Q = ^q ^ we;
endmodule
""")
    if job.design.startswith("rom2p:"):
        # rom2p:WxD:SITE:SPEC:SEED (#106 F2 phase 2): rom2 with its address counter a[i] and an enable LUT "en" (A ->
        # counter enable) placed in LABs drawn from SEED around the site (qsf()), so the block's address and control
        # inputs are driven from varied LABs and sides.  The counter bits stay named registers a[i]; the parity tree is free.
        _, wd, _site, _spec, _seed = job.design.split(":")
        w, d = (int(v) for v in wd.split("x"))
        ab = (d - 1).bit_length()
        p = PRIM[fam]
        return f"""module fuzz_top(input wire A, B, C, D, output wire Q);
  wire e;
  {p}_lcell_comb #(.lut_mask(16'hAAAA), .sum_lutc_input("datac"), .dont_touch("on")) en (.dataa(A), .combout(e));
  (* keep *) reg [{ab - 1}:0] a = {ab}'d0;
  always @(posedge B) if (e) a <= a + {ab}'d1;
  wire [{w - 1}:0] q;
  altsyncram #(.operation_mode("ROM"), .width_a({w}), .widthad_a({ab}), .numwords_a({d}),
    .lpm_type("altsyncram"), .ram_block_type("M9K"), .outdata_reg_a("UNREGISTERED"),
    .init_file("rom.mif"), .intended_device_family("{fam}")) u (
    .clock0(B), .address_a(a), .q_a(q));
  assign Q = ^q;
endmodule
"""
    if job.design.startswith("xrkn:"):
        # xrkn:K:DX:DY:SEED: like xrk with K nets; g0 = parity(d0..d3), g1 = parity(d4..), q = g0 ^ g1 drives Q
        # (K <= 4: g0 = parity of all, q = g0)
        p = PRIM[fam]
        k = int(job.design.split(":")[1])
        L = ["module fuzz_top(input wire A, B, C, D, output wire Q);", f"  wire [{k - 1}:0] t, d;", "  wire p0, p1;"]
        for i, m in enumerate(XRKN_MASKS[:k]):
            L.append(f"  {p}_lcell_comb #(.lut_mask(16'h{m}), .sum_lutc_input(\"datac\"), .dont_touch(\"on\"))\n"
                     f"    s{i} (.dataa(A), .datab(B), .datac(C), .datad(D), .combout(t[{i}]));")
            L.append(f"  {p}_lcell_comb #(.lut_mask(16'h5555), .sum_lutc_input(\"datac\"), .dont_touch(\"on\"))"
                     f" d{i} (.dataa(t[{i}]), .combout(d[{i}]));")
        par = {1: "AAAA", 2: "6666", 3: "9696", 4: "6996"}
        ports = ["dataa", "datab", "datac", "datad"]
        groups = (("p0", range(0, min(k, 4))), ("p1", range(4, k))) if k > 4 else (("p0", range(0, k)),)
        for name, idx in groups:
            conns = ", ".join(f".{ports[j]}(d[{i}])" for j, i in enumerate(idx))
            L.append(f"  {p}_lcell_comb #(.lut_mask(16'h{par[len(idx)]}), .sum_lutc_input(\"datac\"), .dont_touch(\"on\"))"
                     f" g{name[1]} ({conns}, .combout({name}));")
        if k > 4:
            L.append(f"  {p}_lcell_comb #(.lut_mask(16'h6666), .sum_lutc_input(\"datac\"), .dont_touch(\"on\"))"
                     " q (.dataa(p0), .datab(p1), .combout(Q));")
        else:                                           # K <= 4 (few nets, e.g. isolated C4 selects): no g1
            L.append(f"  {p}_lcell_comb #(.lut_mask(16'hAAAA), .sum_lutc_input(\"datac\"), .dont_touch(\"on\"))"
                     " q (.dataa(p0), .combout(Q));")
        L.append("endmodule")
        return "\n".join(L) + "\n"
    if job.design.startswith("xrk:"):
        # xrk:DX:DY:SEED: four sources s0..s3 (LUTs of A..D, distinct masks) in LAB (x, y), each driving its own LE d_i
        # (~s_i) in LAB (x+DX, y+DY); q = parity(d0..d3) in that LAB drives Q.  Slots are drawn from SEED, so the four
        # nets need four LAB lines in the destination LAB and Quartus's choices vary from build to build.
        p = PRIM[fam]
        masks = ["6996", "8E71", "D5A3", "3C5A"]
        L = ["module fuzz_top(input wire A, B, C, D, output wire Q);", "  wire [3:0] t, d;"]
        for i, m in enumerate(masks):
            L.append(f"  {p}_lcell_comb #(.lut_mask(16'h{m}), .sum_lutc_input(\"datac\"), .dont_touch(\"on\"))\n"
                     f"    s{i} (.dataa(A), .datab(B), .datac(C), .datad(D), .combout(t[{i}]));")
            L.append(f"  {p}_lcell_comb #(.lut_mask(16'h5555), .sum_lutc_input(\"datac\"), .dont_touch(\"on\"))"
                     f" d{i} (.dataa(t[{i}]), .combout(d[{i}]));")
        L.append(f"  {p}_lcell_comb #(.lut_mask(16'h6996), .sum_lutc_input(\"datac\"), .dont_touch(\"on\"))"
                 " q (.dataa(d[0]), .datab(d[1]), .datac(d[2]), .datad(d[3]), .combout(Q));")
        L.append("endmodule")
        return "\n".join(L) + "\n"
    if job.design.startswith("xr2:"):
        # xr2:NA:NB:ND:S: in LAB (x, y) sources sa (slot NA, mask 6996) and sb (slot NB, mask 8E71) of A..D; k (slot 28 of the
        # same LAB) = sb ^ A keeps sb used locally; dst (slot ND of LAB x+1) reads sa (S=0) or sb (S=1) on dataa (~t); Q = dst ^ k
        _, na, nb, nd, sel = job.design.split(":")
        p = PRIM[fam]
        t = "ta" if sel == "0" else "tb"
        return f"""module fuzz_top(input wire A, B, C, D, output wire Q);
  wire ta, tb, kk, dd;
  {p}_lcell_comb #(.lut_mask(16'h6996), .sum_lutc_input("datac"), .dont_touch("on"))
    sa (.dataa(A), .datab(B), .datac(C), .datad(D), .combout(ta));
  {p}_lcell_comb #(.lut_mask(16'h8E71), .sum_lutc_input("datac"), .dont_touch("on"))
    sb (.dataa(A), .datab(B), .datac(C), .datad(D), .combout(tb));
  {p}_lcell_comb #(.lut_mask(16'h6666), .sum_lutc_input("datac"), .dont_touch("on")) k (.dataa(tb), .datab(A), .combout(kk));
  {p}_lcell_comb #(.lut_mask(16'h5555), .sum_lutc_input("datac"), .dont_touch("on")) dst (.dataa({t}), .combout(dd));
  {p}_lcell_comb #(.lut_mask(16'h6666), .sum_lutc_input("datac"), .dont_touch("on")) qo (.dataa(dd), .datab(kk), .combout(Q));
endmodule
"""
    if job.design.startswith("gsel:"):
        # gsel:Y0:Y1[:CK]: PLL from K (PIN_E2): c0 = 48 MHz, c1 = 24 MHz.  cnt0 (26 bits, clock c0) pinned to row Y0, cnt1 (clock c1) to
        # row Y1, both in LABs X8/X9.  Q = C ? cnt1[25] : cnt0[25] (LUT sel, pinned at X10 Y0 N0).
        return f"""module fuzz_top(input wire A, B, C, D, K, output wire Q);
  wire [4:0] c;
  altpll #(.operation_mode("NORMAL"), .inclk0_input_frequency(20833), .intended_device_family("{fam}"),
    .lpm_type("altpll"), .pll_type("AUTO"), .compensate_clock("CLK0"),
    .clk0_multiply_by(1), .clk0_divide_by(1), .clk0_duty_cycle(50), .clk0_phase_shift("0"),
    .clk1_multiply_by(1), .clk1_divide_by(2), .clk1_duty_cycle(50), .clk1_phase_shift("0"),
    .port_inclk0("PORT_USED"), .port_clk0("PORT_USED"), .port_clk1("PORT_USED"),
    .port_areset("PORT_UNUSED"), .port_locked("PORT_UNUSED"))
    pll (.inclk({{1'b0, K}}), .clk(c));
  reg [25:0] cnt0 = 26'd0, cnt1 = 26'd0;
  always @(posedge c[0]) cnt0 <= cnt0 + 26'd1;
  always @(posedge c[{1 if job.design.count(":") < 3 else int(job.design.split(":")[3])}]) cnt1 <= cnt1 + 26'd1;
  {PRIM[fam]}_lcell_comb #(.lut_mask(16'hCACA), .sum_lutc_input("datac"), .dont_touch("on"))
    sel (.dataa(cnt0[25]), .datab(cnt1[25]), .datac(C), .datad(A), .combout(Q));
endmodule
"""
    if job.design.startswith("demo:"):
        # demo:SITE: combined patch demo.  ROM u (9x512, q[0], zero init) at SITE, address a counts on B when D;
        # PLL from K (PIN_E2, 48 MHz) -> 26-bit counter, p = cnt[25]; LUT mx (pinned) = C ? p : q[0] (A connected).
        mask = sum(((i >> 1 & 1) if i >> 2 & 1 else (i & 1)) << i for i in range(16))
        return f"""module fuzz_top(input wire A, B, C, D, K, output wire Q);
  reg [8:0] a = 9'd0;
  always @(posedge B) if (D) a <= a + 9'd1;
  wire [8:0] q;
  altsyncram #(.operation_mode("ROM"), .width_a(9), .widthad_a(9), .numwords_a(512),
    .lpm_type("altsyncram"), .ram_block_type("M9K"), .outdata_reg_a("UNREGISTERED"),
    .init_file("rom.mif"), .intended_device_family("{fam}")) u (
    .clock0(B), .address_a(a), .q_a(q));
  wire [4:0] c;
  altpll #(.operation_mode("NORMAL"), .inclk0_input_frequency(20833), .intended_device_family("{fam}"),
    .lpm_type("altpll"), .pll_type("AUTO"), .compensate_clock("CLK0"),
    .clk0_multiply_by(1), .clk0_divide_by(1), .clk0_duty_cycle(50), .clk0_phase_shift("0"),
    .port_inclk0("PORT_USED"), .port_clk0("PORT_USED"), .port_areset("PORT_UNUSED"), .port_locked("PORT_UNUSED"))
    pll (.inclk({{1'b0, K}}), .clk(c));
  reg [25:0] cnt = 26'd0;
  always @(posedge c[0]) cnt <= cnt + 26'd1;
  {PRIM[fam]}_lcell_comb #(.lut_mask(16'h{mask:04X}), .sum_lutc_input("datac"), .dont_touch("on"))
    mx (.dataa(q[0]), .datab(cnt[25]), .datac(C), .datad(A), .combout(Q));
endmodule
"""
    if job.design.startswith("rom:"):
        return f"""module fuzz_top(input wire A, B, C, D, output wire Q);
  reg [8:0] a = 9'd0;
  always @(posedge B) if (A) a <= a + 9'd1;
  wire [8:0] q;
  altsyncram #(.operation_mode("ROM"), .width_a(9), .widthad_a(9), .numwords_a(512),
    .lpm_type("altsyncram"), .ram_block_type("M9K"), .outdata_reg_a("UNREGISTERED"),
    .init_file("rom.mif"), .intended_device_family("{fam}")) u (
    .clock0(B), .address_a(a), .q_a(q));
  assign Q = C ? (D ? q[3] : q[2]) : (D ? q[1] : q[0]);
endmodule
"""
    if job.design.startswith(("romx:", "romxk:")):
        # M8 routing corpus: the address counter in one LAB, the data read by one LUT in another (romx:SITE:AX_AY:QX_QY)
        return f"""module fuzz_top(input wire A, B, C, D, output wire Q);
  reg [8:0] a = 9'd0;
  always @(posedge B) if (A) a <= a + 9'd1;
  wire [8:0] q;
  altsyncram #(.operation_mode("ROM"), .width_a(9), .widthad_a(9), .numwords_a(512),
    .lpm_type("altsyncram"), .ram_block_type("M9K"), .outdata_reg_a("UNREGISTERED"),
    .init_file("rom.mif"), .intended_device_family("{fam}")) u (
    .clock0(B), .address_a(a), .q_a(q));
  {PRIM[fam]}_lcell_comb #(.lut_mask(16'h6996), .sum_lutc_input("datac"), .dont_touch("on"))
    mx (.dataa(q[0]), .datab(q[1]), .datac(q[2]), .datad(q[3]), .combout(Q));
endmodule
"""
    if job.design.startswith("tpl:"):
        _, tname, spec = job.design.split(":")
        return tpl_verilog(tname, spec)
    if job.design.startswith("mux4d:"):
        # Three local sources; dst's ports = (t0, t0, t1, t2): two inputs share source 0.
        p = PRIM[fam]
        srcs = "\n".join(f"""  {p}_lcell_comb #(.lut_mask(16'h{m:04X}), .sum_lutc_input("datac"), .dont_touch("on"))
    s{i} (.dataa(A), .datab(B), .datac(C), .datad(D), .combout(t[{i}]));"""
                          for i, m in enumerate((0x6996, 0x96A5, 0x1E78)))
        return f"""module fuzz_top(input wire A, B, C, D, output wire Q);
  wire [2:0] t;
{srcs}
  {p}_lcell_comb #(.lut_mask(16'h3CEC), .sum_lutc_input("datac"), .dont_touch("on"))
    dst (.dataa(t[0]), .datab(t[0]), .datac(t[1]), .datad(t[2]), .combout(Q));
endmodule
"""
    if job.design.startswith("mux1c:"):
        # One local source (slot a) on dst logical port k; dst's other ports tied to 0 (dont_touch).
        _, sd, sa, k = job.design.split(":")
        p = PRIM[fam]
        ports = ["1'b0"] * 3
        ports.insert(int(k), "t")
        conn = ", ".join(f".data{c}({v})" for c, v in zip("abcd", ports))
        return f"""module fuzz_top(input wire A, B, C, D, output wire Q);
  wire t;
  {p}_lcell_comb #(.lut_mask(16'h6996), .sum_lutc_input("datac"), .dont_touch("on"))
    src (.dataa(A), .datab(B), .datac(C), .datad(D), .combout(t));
  {p}_lcell_comb #(.lut_mask(16'h3CEC), .sum_lutc_input("datac"), .dont_touch("on"))
    dst ({conn}, .combout(Q));
endmodule
"""
    if job.design.startswith("mux1p:"):
        # One local source (slot a, pins A..D) on dst logical port k; dst's other ports = pins B, C, D.
        _, sd, sa, k = job.design.split(":")
        p = PRIM[fam]
        ports = ["B", "C", "D"]
        ports.insert(int(k), "t")
        conn = ", ".join(f".data{c}({v})" for c, v in zip("abcd", ports))
        return f"""module fuzz_top(input wire A, B, C, D, output wire Q);
  wire t;
  {p}_lcell_comb #(.lut_mask(16'h6996), .sum_lutc_input("datac"), .dont_touch("on"))
    src (.dataa(A), .datab(B), .datac(C), .datad(D), .combout(t));
  {p}_lcell_comb #(.lut_mask(16'h3CEC), .sum_lutc_input("datac"), .dont_touch("on"))
    dst ({conn}, .combout(Q));
endmodule
"""
    if job.design.startswith(("mux4:", "mux4x:")):
        # Four sources at known slots drive dst's four inputs; dst's mask (3CEC) reveals which
        # physical input each source landed on.  Q = dst.
        p = PRIM[fam]
        srcs = "\n".join(f"""  {p}_lcell_comb #(.lut_mask(16'h{m:04X}), .sum_lutc_input("datac"), .dont_touch("on"))
    s{i} (.dataa(A), .datab(B), .datac(C), .datad(D), .combout(t[{i}]));"""
                          for i, m in enumerate((0x6996, 0x96A5, 0x1E78, 0x7BD2)))
        return f"""module fuzz_top(input wire A, B, C, D, output wire Q);
  wire [3:0] t;
{srcs}
  {p}_lcell_comb #(.lut_mask(16'h3CEC), .sum_lutc_input("datac"), .dont_touch("on"))
    dst (.dataa(t[0]), .datab(t[1]), .datac(t[2]), .datad(t[3]), .combout(Q));
endmodule
"""
    if job.design.startswith("mux1:"):
        # Like "mux", but only dst.dataa comes from the selected source; datab..d are pins B..D.
        # dst's mask is asymmetric (unique input order), so its LUT cells say which physical
        # input carries the selected source.
        sel = job.design.split(":")[3]
        t = "ta" if sel == "A" else "tb"
        p = PRIM[fam]
        return f"""module fuzz_top(input wire A, B, C, D, output wire Q);
  wire ta, tb, k, d;
  {p}_lcell_comb #(.lut_mask(16'h6996), .sum_lutc_input("datac"), .dont_touch("on"))
    srca (.dataa(A), .datab(B), .datac(C), .datad(D), .combout(ta));
  {p}_lcell_comb #(.lut_mask(16'h96A5), .sum_lutc_input("datac"), .dont_touch("on"))
    srcb (.dataa(A), .datab(B), .datac(C), .datad(D), .combout(tb));
  {p}_lcell_comb #(.lut_mask(16'h1E78), .sum_lutc_input("datac"), .dont_touch("on"))
    keep (.dataa(ta), .datab(tb), .datac(A), .datad(B), .combout(k));
  {p}_lcell_comb #(.lut_mask(16'h3CEC), .sum_lutc_input("datac"), .dont_touch("on"))
    dst (.dataa({t}), .datab(B), .datac(C), .datad(D), .combout(d));
  {p}_lcell_comb #(.lut_mask(16'h6666), .sum_lutc_input("datac"), .dont_touch("on"))
    outl (.dataa(d), .datab(k), .datac(C), .datad(D), .combout(Q));
endmodule
"""
    if job.design.startswith("mux:"):
        # srcA (slot a) and srcB (slot 30) both feed a keeper (slot 28); dst (slot d) takes all
        # four inputs from one of them (sel A/B); Q = out(dst, keeper) at slot 26.  Two builds
        # differing in sel differ only in dst's input-mux selects.
        sel = job.design.split(":")[3]
        t = "ta" if sel == "A" else "tb"
        p = PRIM[fam]
        return f"""module fuzz_top(input wire A, B, C, D, output wire Q);
  wire ta, tb, k, d;
  {p}_lcell_comb #(.lut_mask(16'h6996), .sum_lutc_input("datac"), .dont_touch("on"))
    srca (.dataa(A), .datab(B), .datac(C), .datad(D), .combout(ta));
  {p}_lcell_comb #(.lut_mask(16'h96A5), .sum_lutc_input("datac"), .dont_touch("on"))
    srcb (.dataa(A), .datab(B), .datac(C), .datad(D), .combout(tb));
  {p}_lcell_comb #(.lut_mask(16'h1E78), .sum_lutc_input("datac"), .dont_touch("on"))
    keep (.dataa(ta), .datab(tb), .datac(A), .datad(B), .combout(k));
  {p}_lcell_comb #(.lut_mask(16'h8001), .sum_lutc_input("datac"), .dont_touch("on"))
    dst (.dataa({t}), .datab({t}), .datac({t}), .datad({t}), .combout(d));
  {p}_lcell_comb #(.lut_mask(16'h6666), .sum_lutc_input("datac"), .dont_touch("on"))
    outl (.dataa(d), .datab(k), .datac(C), .datad(D), .combout(Q));
endmodule
"""
    if job.design.startswith("lab2:"):
        # src LUT (pins A..D) -> all four inputs of dst LUT, both in LAB (x, y): local routing.
        return f"""module fuzz_top(input wire A, B, C, D, output wire Q);
  wire t;
  {PRIM[fam]}_lcell_comb #(.lut_mask(16'h6996), .sum_lutc_input("datac"), .dont_touch("on"))
    src (.dataa(A), .datab(B), .datac(C), .datad(D), .combout(t));
  {PRIM[fam]}_lcell_comb #(.lut_mask(16'h8001), .sum_lutc_input("datac"), .dont_touch("on"))
    dst (.dataa(t), .datab(t), .datac(t), .datad(t), .combout(Q));
endmodule
"""
    if job.design.startswith("reg:"):
        # LUT -> register in one LE, with the register fed back into the LUT:
        # next = mask(a=A, b=C, c=D, d=state), clocked by B, state on Q.
        mask = int(job.design[4:], 16)
        return f"""module fuzz_top(input wire A, B, C, D, output wire Q);
  reg r;
  wire l;
  {PRIM[fam]}_lcell_comb #(
    .lut_mask(16'h{mask:04X}),
    .sum_lutc_input("datac"),
    .dont_touch("on")
  ) lut_inst (
    .dataa(A), .datab(C), .datac(D), .datad(r),
    .combout(l)
  );
  always @(posedge B) r <= l;
  assign Q = r;
endmodule
"""
    if job.design.startswith("ff:"):
        # One register at a pinned FF site: D = A, clock = B, C = enable or sync clear.
        body = {"base": "r <= A;", "hi": "r <= A;", "ena": "if (C) r <= A;",
                "sclr": "if (C) r <= 1'b0; else r <= A;"}[job.design[3:]]
        return ("module fuzz_top(input wire A, B, C, D, output wire Q);\n"
                "  reg r;\n"
                f"  always @(posedge B) {body}\n"
                "  assign Q = r;\nendmodule\n")
    mask = int(job.design.split(":")[1], 16)
    return f"""module fuzz_top(input wire A, B, C, D, output wire Q);
  wire lut_out;
  {PRIM[fam]}_lcell_comb #(
    .lut_mask(16'h{mask:04X}),
    .sum_lutc_input("datac"),
    .dont_touch("on")
  ) lut_inst (
    .dataa(A), .datab(B), .datac(C), .datad(D),
    .combout(lut_out)
  );
  assign Q = lut_out;
endmodule
"""


# I/O-cell probes (design io:VARIANT): extra assignments on top of the "vidor" pin set.
IO_VARIANTS = {
    "base": [],
    "q_cur_min": ['set_instance_assignment -name CURRENT_STRENGTH_NEW "MINIMUM CURRENT" -to Q'],
    "q_cur_4": ['set_instance_assignment -name CURRENT_STRENGTH_NEW 4MA -to Q'],
    "q_cur_8": ['set_instance_assignment -name CURRENT_STRENGTH_NEW 8MA -to Q'],
    "q_cur_16": ['set_instance_assignment -name CURRENT_STRENGTH_NEW 16MA -to Q'],
    "q_slew_0": ["set_instance_assignment -name SLEW_RATE 0 -to Q"],
    "q_slew_1": ["set_instance_assignment -name SLEW_RATE 1 -to Q"],
    "q_lvcmos": ['set_instance_assignment -name IO_STANDARD "3.3-V LVCMOS" -to Q'],
    "q_2v5": ['set_instance_assignment -name IO_STANDARD "2.5 V" -to Q'],
    "q_pu": ["set_instance_assignment -name WEAK_PULL_UP_RESISTOR ON -to Q"],
    "q_bushold": ["set_instance_assignment -name ENABLE_BUS_HOLD_CIRCUITRY ON -to Q"],
    "a_nopu": ["set_instance_assignment -name WEAK_PULL_UP_RESISTOR OFF -to A"],
    "a_bushold": ["set_instance_assignment -name WEAK_PULL_UP_RESISTOR OFF -to A",
                  "set_instance_assignment -name ENABLE_BUS_HOLD_CIRCUITRY ON -to A"],
    "b_nopu": ["set_instance_assignment -name WEAK_PULL_UP_RESISTOR OFF -to B"],
    "c_nopu": ["set_instance_assignment -name WEAK_PULL_UP_RESISTOR OFF -to C"],
    "d_nopu": ["set_instance_assignment -name WEAK_PULL_UP_RESISTOR OFF -to D"],
    "b_bushold": ["set_instance_assignment -name WEAK_PULL_UP_RESISTOR OFF -to B",
                  "set_instance_assignment -name ENABLE_BUS_HOLD_CIRCUITRY ON -to B"],
    "a_lvcmos": ['set_instance_assignment -name IO_STANDARD "3.3-V LVCMOS" -to A'],
    "a_2v5": ['set_instance_assignment -name IO_STANDARD "2.5 V" -to A'],
}


# M7: global settings of the empty design (Quartus Settings File assignments, names from Intel's documentation): which
# baseline cells follow unused-pin reservation, the dual-purpose configuration pins and the default I/O standard
ZQ_VARIANTS = {
    "base": [],
    "unused_gnd": ['set_global_assignment -name RESERVE_ALL_UNUSED_PINS_WEAK_PULLUP "AS OUTPUT DRIVING GROUND"'],
    "unused_tri": ['set_global_assignment -name RESERVE_ALL_UNUSED_PINS_WEAK_PULLUP "AS INPUT TRI-STATED"'],
    "unused_pu": ['set_global_assignment -name RESERVE_ALL_UNUSED_PINS_WEAK_PULLUP "AS INPUT TRI-STATED WITH WEAK PULL-UP"'],
    "unused_bushold": ['set_global_assignment -name RESERVE_ALL_UNUSED_PINS_WEAK_PULLUP "AS INPUT TRI-STATED WITH BUS-HOLD CIRCUITRY"'],
    "data0_io": ['set_global_assignment -name RESERVE_DATA0_AFTER_CONFIGURATION "USE AS REGULAR IO"'],
    "data1_io": ['set_global_assignment -name RESERVE_DATA1_AFTER_CONFIGURATION "USE AS REGULAR IO"'],
    "flash_nce_io": ['set_global_assignment -name RESERVE_FLASH_NCE_AFTER_CONFIGURATION "USE AS REGULAR IO"'],
    "dclk_io": ['set_global_assignment -name RESERVE_DCLK_AFTER_CONFIGURATION "USE AS REGULAR IO"'],
    "nceo_io": ['set_global_assignment -name CYCLONEII_RESERVE_NCEO_AFTER_CONFIGURATION "USE AS REGULAR IO"'],
    "std_2v5": ['set_global_assignment -name STRATIX_DEVICE_IO_STANDARD "2.5 V"'],
}


IO_VERILOG = {
    "q_plain": "  assign Q = lut_out;",
    "q_tri": "  assign Q = C ? lut_out : 1'bz;",
    "q_od": "  assign Q = lut_out ? 1'bz : 1'b0;",
    "q_oreg": "  reg r = 1'b0;\n  always @(posedge B) r <= lut_out;\n  assign Q = r;",
    "q_oreg_fast": "  reg r = 1'b0;\n  always @(posedge B) r <= lut_out;\n  assign Q = r;",
}
IO_VARIANTS.update({
    "q_plain": [], "q_tri": [], "q_od": [], "q_oreg": ["set_instance_assignment -name FAST_OUTPUT_REGISTER OFF -to Q"],
    "q_oreg_fast": ["set_instance_assignment -name FAST_OUTPUT_REGISTER ON -to Q"],
})


_REAL_LABS = None


def _real_labs() -> list:
    """The 963 real LAB positions (x, y) (mapping/basegen.labs(); imported only for rom2p, so no other design pays for it)."""
    global _REAL_LABS
    if _REAL_LABS is None:
        mp = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "mapping")
        if mp not in sys.path:
            sys.path.append(mp)
        import basegen
        _REAL_LABS = [xy for xy, _f, _b in basegen.labs()]
    return _REAL_LABS


def qsf(job: Job) -> str:
    fam, part = DEVICES[job.dev]
    vidor = job.pins in ("vidor", "vidorlo") or job.pins.startswith("vidor+")
    pins = VIDOR_PINS if vidor else AX301_PINS
    if job.pins.startswith("vidor+"):
        # #65: "vidor+D-PIN_A10[,A-PIN_B3]": the Vidor's pins with these inputs moved to other package pins (the pin set
        # is part of the build's name, so these builds never share a cache entry with the plain "vidor" ones).  For
        # Quartus builds that are only compiled, never loaded on the board (the board rules allow D1..D5 only)
        for o in job.pins[len("vidor+"):].split(","):
            sig, pin = o.split("-", 1)
            pins = dict(pins, **{sig: pin})
    if job.design.startswith("iopin:"):            # iopin:PIN:PU: input A moved to PIN, pull-up PU (0/1)
        pins = dict(pins, A=job.design.split(":")[1])
    if job.design.startswith(("pll:", "pllc:", "pll5:", "pllcnt:", "plllock:")):    # input clock on a dedicated clock pin (CLK1 = PIN_E2, the Vidor's 48 MHz)
        pins = dict(pins, B="PIN_E2")
    if job.design.startswith(("romxk:", "ramp:")):            # romx: with the clock B on the Vidor's 48 MHz pin (a global)
        pins = dict(pins, B="PIN_E2")
    if job.design.startswith(("demo:", "gsel:")):  # extra input K = the Vidor's 48 MHz clock pin
        pins = dict(pins, K="PIN_E2")
    if job.design.startswith("gclk:"):             # gclk:PIN: ffe2:ena:0 (4 registers clocked by B) with B moved to PIN
        pins = dict(pins, B=job.design.split(":")[1])
    if job.design.startswith(("iopinq:", "iox:")):  # iopinq:PIN:MA (drive MA) / iox:PIN:VARIANT (io:VARIANT): Q moved to PIN
        pins = dict(pins, Q=job.design.split(":")[1])
    L = [f'set_global_assignment -name FAMILY "{fam}"',
         f"set_global_assignment -name DEVICE {part}",
         "set_global_assignment -name TOP_LEVEL_ENTITY fuzz_top",
         "set_global_assignment -name VERILOG_FILE fuzz_top.v",
         "set_global_assignment -name PROJECT_OUTPUT_DIRECTORY output_files",
         "set_global_assignment -name MIN_CORE_JUNCTION_TEMP 0",
         "set_global_assignment -name MAX_CORE_JUNCTION_TEMP 85",
         "set_global_assignment -name ERROR_CHECK_FREQUENCY_DIVISOR 1",
         'set_global_assignment -name STRATIX_DEVICE_IO_STANDARD "3.3-V LVTTL"',
         "set_global_assignment -name SEED 1"]
    L += [f"set_global_assignment -name {k} {v}" for k, v in QSF_OPTIMIZATIONS_OFF]
    for sig, pin in pins.items():
        L.append(f"set_location_assignment {pin} -to {sig}")
    if job.design.startswith("plllock:"):          # the PLL at PLL_K (#65; the instance name per Quartus's altpll atom,
        L.append(f"set_location_assignment PLL_{job.design.split(':')[1]} -to *pll1")   # a wrong one: the fitter says so)
        if len(job.design.split(":")) > 2:             # plllock:K:X_Y[_S]: the LUT l in LAB (X, Y) (forced probes: pllmux.py;
            lx, ly = job.design.split(":")[2].split("_")[:2]   # "_" keeps build names unique once the colons are dropped;
            # S, a probe number, only makes the build's name unique: two probes with the same PLL and LAB shared one work
            # directory at once (Kepler on #65: 818 failed runs)
            L.append(f"set_location_assignment LCCOMB_X{lx}_Y{ly}_N0 -to l")
    if vidor:
        # Inputs float on the MKR header; pull-ups let a jumper to GND drive them.
        for sig in "ABCD":
            if job.design.startswith("plllock:") and sig == "B":
                continue                                 # the dedicated clock pin E2 has no weak pull-up (fitter error 169057)
            L.append(f"set_instance_assignment -name WEAK_PULL_UP_RESISTOR ON -to {sig}")
    if job.pins == "vidorlo":
        # Hardware-test variant: the header pins are shared with SAMD21 GPIOs, so
        # drive Q as weakly as the I/O standard allows to limit any contention.
        L.append('set_instance_assignment -name CURRENT_STRENGTH_NEW "MINIMUM CURRENT" -to Q')
    if job.design.startswith("iopinq:"):
        x, y, nn = job.loc
        L.append(f'set_location_assignment LCCOMB_X{x}_Y{y}_N{nn} -to "lut_inst"')
        L.append(f'set_instance_assignment -name CURRENT_STRENGTH_NEW {job.design.split(":")[2]}MA -to Q')
    elif job.design.startswith("iopin:"):
        x, y, nn = job.loc
        L.append(f'set_location_assignment LCCOMB_X{x}_Y{y}_N{nn} -to "lut_inst"')
        L.append(f'set_instance_assignment -name WEAK_PULL_UP_RESISTOR {"ON" if job.design.split(":")[2] == "1" else "OFF"} -to A')
    elif job.design.startswith("mulx:"):
        _, site, a, q = job.design.split(":")
        y = site.split("_Y")[1]
        L.append(f'set_location_assignment DSPMULT_{site}_N0 -to "mm"')
        L.append(f'set_location_assignment DSPOUT_{site}_N2 -to "mo"')
        L.append(f'set_location_assignment LAB_X{a.replace("_", "_Y")} -to "sh[*]"')
        L.append(f'set_location_assignment LCCOMB_X{q.replace("_", "_Y")}_N0 -to "mx"')
    elif job.design.startswith("macm:"):
        L.append(f'set_location_assignment DSPMULT_X{job.loc[0]}_Y{job.loc[1]}_N0 -to "mm"')
        if job.loc[2] >= 0:
            L.append(f'set_location_assignment DSPOUT_X{job.loc[0]}_Y{job.loc[1]}_N{job.loc[2]} -to "mo"')
        wa, wb = (int(v) for v in job.design.split(":")[1:3])
        for i in range(wa + wb):                       # pin the input shift register next to the multiplier
            xx, n = 17 - i // 16, i % 16
            L.append(f'set_location_assignment FF_X{xx}_Y{job.loc[1]}_N{2 * n + 1} -to "sh[{i}]"')
        L.append("set_global_assignment -name ALLOW_POWER_UP_DONT_CARE OFF")
    elif job.design.startswith("mul:"):
        L.append('set_global_assignment -name DSP_BLOCK_BALANCING "DSP BLOCKS"')
        L.append("set_global_assignment -name ALLOW_POWER_UP_DONT_CARE OFF")
    elif job.design.startswith(("pll:", "pllc:", "pll5:", "pllcnt:")):
        L.append("set_instance_assignment -name WEAK_PULL_UP_RESISTOR OFF -to B")
        L.append('set_location_assignment PLL_1 -to "pll"')
    elif job.design.startswith("gclk:"):
        x, y, _n = job.loc
        for i in range(4):
            L.append(f'set_location_assignment LCCOMB_X{x}_Y{y}_N{2 * i} -to "l{i}"')
            L.append(f'set_location_assignment FF_X{x}_Y{y}_N{2 * i + 1} -to "f{i}"')
        L.append(f'set_location_assignment LCCOMB_X{x}_Y{y}_N16 -to "par"')
        L.append("set_instance_assignment -name WEAK_PULL_UP_RESISTOR OFF -to B")   # clock pins have no pull-up
    elif job.design.startswith("iox:"):
        x, y, nn = job.loc
        L.append(f'set_location_assignment LCCOMB_X{x}_Y{y}_N{nn} -to "lut_inst"')
        L += IO_VARIANTS[job.design.split(":")[2]]
    elif job.design.startswith("io:"):
        x, y, nn = job.loc
        L.append(f'set_location_assignment LCCOMB_X{x}_Y{y}_N{nn} -to "lut_inst"')
        L += IO_VARIANTS[job.design.split(":")[1]]
    elif job.design.startswith("fz:"):
        for i, (sx_, sy_, sn_, tx, ty, tn) in enumerate(e[:6] for e in fz_entries(job)):
            L.append(f'set_location_assignment LCCOMB_X{sx_}_Y{sy_}_N{sn_} -to "src{i}"')
            L.append(f'set_location_assignment LCCOMB_X{tx}_Y{ty}_N{tn} -to "dst{i}"')
    elif job.design.startswith("mprobe:"):
        x, y, _n = job.loc
        tg = mprobe_targets(job)
        own = all(len(t.split("_")) == 5 for t in job.design.split(":")[1].split("-"))
        for i, (sx_, sy_, sn_, tx, ty) in enumerate(mprobe_entries(job)):
            L.append(f'set_location_assignment LCCOMB_X{sx_}_Y{sy_}_N{sn_} -to "src{i}"')
            dn = int(job.design.split(":")[2]) if len(job.design.split(":")) > 2 else 0   # mprobe:SPEC:DSTSLOT[:c]
            L.append(f'set_location_assignment LCCOMB_X{tx}_Y{ty}_N{dn} -to "dst{i}"')
            if job.design.split(":")[-1] == "c":
                L.append(f'set_location_assignment LCCOMB_X{tx + 1}_Y{ty}_N0 -to "col{i}"')
        nt, lv = 0, len(tg)                          # XOR-tree LEs, as verilog() builds them (4 inputs each)
        while lv > 1:
            lv = (lv + 3) // 4
            nt += lv
        for k in range(nt):                          # the tree in LAB loc (after the sources when they're there too)
            L.append(f'set_location_assignment LCCOMB_X{x}_Y{y}_N{2 * (k if own else len(tg) + k)} -to "x{k}"')
    elif job.design.startswith(("xr:", "xr3:")):
        _, ns, dx, nd, *dy = job.design.split(":")
        x, y, _n = job.loc
        L.append(f'set_location_assignment LCCOMB_X{x}_Y{y}_N{ns} -to "src"')
        L.append(f'set_location_assignment LCCOMB_X{x + int(dx)}_Y{y + int(dy[0]) if dy else y}_N{nd} -to "dst"')
    elif job.design.startswith("oreg:"):
        x, y, _n = job.loc
        f = job.design.split(":")
        sl = int(f[1])
        n1, n2, nq = (int(v) for v in f[3:6]) if len(f) > 3 else (20, 24, 28)
        L.append(f'set_location_assignment LCCOMB_X{x}_Y{y}_N{sl} -to "src"')
        L.append(f'set_location_assignment FF_X{x}_Y{y}_N{sl + 1} -to "fs"')
        L.append(f'set_location_assignment LCCOMB_X{x}_Y{y}_N{n1} -to "d1"')
        L.append(f'set_location_assignment LCCOMB_X{x}_Y{y}_N{n2} -to "d2"')
        L.append(f'set_location_assignment LCCOMB_X{x}_Y{y}_N{nq} -to "qo"')
    elif job.design.startswith("ffc:"):
        x, y, _n = job.loc
        for i in range(4):
            L.append(f'set_location_assignment LCCOMB_X{x}_Y{y}_N{2 * i} -to "l{i}"')
            L.append(f'set_location_assignment FF_X{x}_Y{y}_N{2 * i + 1} -to "f{i}"')
        L.append(f'set_location_assignment LCCOMB_X{x}_Y{y}_N16 -to "par"')
        L.append(f'set_location_assignment LCCOMB_X{x}_Y{y}_N{job.design.split(":")[2]} -to "ctl"')
    elif job.design.startswith("ffe2:"):
        x, y, _n = job.loc
        base = int((job.design.split(":") + ["0"])[3])
        for i in range(4):
            L.append(f'set_location_assignment LCCOMB_X{x}_Y{y}_N{2 * (base + i)} -to "l{i}"')
            L.append(f'set_location_assignment FF_X{x}_Y{y}_N{2 * (base + i) + 1} -to "f{i}"')
        L.append(f'set_location_assignment LCCOMB_X{x}_Y{y}_N{16 if base < 8 else 0} -to "par"')
        if job.design.split(":")[1] == "osel":
            L.append(f'set_location_assignment LCCOMB_X{x}_Y{y}_N18 -to "anyr"')
            L.append(f'set_location_assignment LCCOMB_X{x}_Y{y}_N20 -to "qo"')
    elif job.design.startswith("ffe:"):
        x, y, _n = job.loc
        for i in range(4):
            L.append(f'set_location_assignment LCCOMB_X{x}_Y{y}_N{2 * i} -to "l{i}"')
            L.append(f'set_location_assignment FF_X{x}_Y{y}_N{2 * i + 1} -to "r[{i}]"')
        L.append("set_global_assignment -name ALLOW_POWER_UP_DONT_CARE OFF")
    elif job.design.startswith(("chainy:", "chainz:")):
        x, y, n0 = job.loc
        _, dy, _brk, spec = job.design.split(":")
        for i, (cx, cy, cn) in enumerate(chainx_slots(x, y, n0, int(dy), len(spec.split("-")))):
            L.append(f'set_location_assignment LCCOMB_X{cx}_Y{cy}_N{cn} -to "e{i}"')
    elif job.design.startswith("chainx:"):
        x, y, n0 = job.loc
        _, _mode, dy, spec = job.design.split(":")
        for i, (cx, cy, cn) in enumerate(chainx_slots(x, y, n0, int(dy), len(spec.split("-")))):
            L.append(f'set_location_assignment LCCOMB_X{cx}_Y{cy}_N{cn} -to "e{i}"')
    elif job.design.startswith("chain:"):
        x, y, n0 = job.loc
        for i in range(4):
            L.append(f'set_location_assignment LCCOMB_X{x}_Y{y}_N{n0 + 2 * i} -to "e{i}"')
    elif job.design.startswith("rr:"):
        _, site, _mode = job.design.split(":")
        x, y = (int(v) for v in site[1:].split("_Y"))
        L.append(f'set_location_assignment M9K_{site}_N0 -to "u"')
        for i in range(9):
            L.append(f'set_location_assignment FF_X{x - 1}_Y{y}_N{2 * i + 1} -to "a[{i}]"')
        L.append("set_global_assignment -name ALLOW_POWER_UP_DONT_CARE OFF")
    elif job.design.startswith("ram:"):
        _, site, _spec = job.design.split(":")
        L.append(f'set_location_assignment M9K_{site}_N0 -to "u"')
        L.append("set_global_assignment -name ALLOW_POWER_UP_DONT_CARE OFF")
    elif job.design.startswith("rom2:"):
        _, _wd, site, _spec = job.design.split(":")
        L.append(f'set_location_assignment M9K_{site}_N0 -to "u"')
        L.append("set_global_assignment -name ALLOW_POWER_UP_DONT_CARE OFF")
    elif job.design.startswith("ramp:"):               # every register in a slot of a real LAB within +-6 columns / +-8 rows of the site
        import random as _random
        _, _mode, site, seed = job.design.split(":")
        sx, sy = (int(v) for v in site[1:].split("_Y"))
        near = sorted(xy for xy in _real_labs() if abs(xy[0] - sx) <= 6 and abs(xy[1] - sy) <= 8)
        slots = _random.Random(f"ramp:{site}:{seed}").sample([(x, y, n) for x, y in near for n in range(16)], 28)
        L.append(f'set_location_assignment M9K_{site}_N0 -to "u"')
        for r, (x, y, n) in zip([f"{v}[{i}]" for v in "awd" for i in range(9)] + ["we"], slots):
            L.append(f'set_location_assignment FF_X{x}_Y{y}_N{2 * n + 1} -to "{r}"')
        if _mode == "sdpoldq":                         # the read bits' registers: half in the block's row, the others to 4 rows away, to 12 columns away
            pick, taken = _random.Random(f"ramp:q:{site}:{seed}"), set(slots)
            labs = sorted(xy for xy in _real_labs() if abs(xy[0] - sx) <= 12 and abs(xy[1] - sy) <= 4)
            row = [xy for xy in labs if xy[1] == sy]
            for i in range(9):
                while (at := (*pick.choice(row if row and pick.random() < .5 else labs), pick.randrange(16))) in taken:
                    pass
                taken.add(at)
                L.append(f'set_location_assignment FF_X{at[0]}_Y{at[1]}_N{2 * at[2] + 1} -to "s[{i}]"')
        L.append("set_global_assignment -name ALLOW_POWER_UP_DONT_CARE OFF")
        L = [x for x in L if "WEAK_PULL_UP_RESISTOR ON -to B" not in x]                     # E2 has no weak pull-up
    elif job.design.startswith("rom2p:"):
        # rom2p (#106 F2 phase 2): the M9K at SITE; each counter bit a[i] in a register slot of a real LAB
        # (basegen.labs()) drawn from SEED within +-6 columns / +-8 rows of the site, and the enable LUT "en" likewise
        import random as _random
        _, wd, site, _spec, seed = job.design.split(":")
        ab = (int(wd.split("x")[1]) - 1).bit_length()
        sx, sy = (int(v) for v in site[1:].split("_Y"))
        near = sorted(xy for xy in _real_labs() if abs(xy[0] - sx) <= 6 and abs(xy[1] - sy) <= 8)
        rnd = _random.Random(f"rom2p:{site}:{seed}")
        slots = rnd.sample([(x, y, n) for x, y in near for n in range(16)], ab + 1)
        L.append(f'set_location_assignment M9K_{site}_N0 -to "u"')
        for i, (x, y, n) in enumerate(slots[:ab]):
            L.append(f'set_location_assignment FF_X{x}_Y{y}_N{2 * n + 1} -to "a[{i}]"')
        x, y, n = slots[ab]
        L.append(f'set_location_assignment LCCOMB_X{x}_Y{y}_N{2 * n} -to "en"')
        L.append("set_global_assignment -name ALLOW_POWER_UP_DONT_CARE OFF")
    elif job.design.startswith("xrkn:"):
        import random as _random
        _, k, dx, dy, seed = job.design.split(":")
        k, X, Y = int(k), job.loc[0] + int(dx), job.loc[1] + int(dy)
        x, y, _n = job.loc
        rnd = _random.Random(int(seed))
        ss = rnd.sample(range(0, 32, 2), k)
        ds = rnd.sample([v for v in range(0, 32, 2) if v != 30], k + 2)
        for i in range(k):
            L.append(f'set_location_assignment LCCOMB_X{x}_Y{y}_N{ss[i]} -to "s{i}"')
            L.append(f'set_location_assignment LCCOMB_X{X}_Y{Y}_N{ds[i]} -to "d{i}"')
        L.append(f'set_location_assignment LCCOMB_X{X}_Y{Y}_N{ds[k]} -to "g0"')
        if k > 4:
            L.append(f'set_location_assignment LCCOMB_X{X}_Y{Y}_N{ds[k + 1]} -to "g1"')
        L.append(f'set_location_assignment LCCOMB_X{X}_Y{Y}_N30 -to "q"')
    elif job.design.startswith("xrk:"):
        import random as _random
        _, dx, dy, seed = job.design.split(":")
        x, y, _n = job.loc
        rnd = _random.Random(int(seed))
        ss = rnd.sample(range(0, 32, 2), 4)
        ds = rnd.sample([v for v in range(0, 32, 2) if v != 30], 4)
        for i in range(4):
            L.append(f'set_location_assignment LCCOMB_X{x}_Y{y}_N{ss[i]} -to "s{i}"')
            L.append(f'set_location_assignment LCCOMB_X{x + int(dx)}_Y{y + int(dy)}_N{ds[i]} -to "d{i}"')
        L.append(f'set_location_assignment LCCOMB_X{x + int(dx)}_Y{y + int(dy)}_N30 -to "q"')
    elif job.design.startswith("xr2:"):
        _, na, nb, nd, _sel = job.design.split(":")
        x, y, _n = job.loc
        for inst, (xx, slot) in {"sa": (x, na), "sb": (x, nb), "k": (x, 28), "dst": (x + 1, nd), "qo": (x + 1, 30)}.items():
            L.append(f'set_location_assignment LCCOMB_X{xx}_Y{y}_N{slot} -to "{inst}"')
    elif job.design.startswith("gsel:"):
        _, y0, y1, *_ck = job.design.split(":")         # optional 4th field: PLL output clocking cnt1 (default 1)
        for name, yy in (("cnt0", y0), ("cnt1", y1)):
            for i in range(26):
                xx, n = (8, i) if i < 16 else (9, i - 16)
                L.append(f'set_location_assignment FF_X{xx}_Y{yy}_N{2 * n + 1} -to "{name}[{i}]"')
        L.append(f'set_location_assignment LCCOMB_X10_Y{y0}_N0 -to "sel"')
        L.append('set_location_assignment PLL_1 -to "pll"')
        L.append("set_instance_assignment -name WEAK_PULL_UP_RESISTOR OFF -to K")
        L.append("set_global_assignment -name ALLOW_POWER_UP_DONT_CARE OFF")
    elif job.design.startswith("demo:"):
        x, y, nn = job.loc
        L.append(f'set_location_assignment M9K_{job.design.split(":")[1]}_N0 -to "u"')
        L.append(f'set_location_assignment LCCOMB_X{x}_Y{y}_N{nn} -to "mx"')
        L.append('set_location_assignment PLL_1 -to "pll"')
        L.append("set_instance_assignment -name WEAK_PULL_UP_RESISTOR OFF -to K")
        L.append("set_global_assignment -name ALLOW_POWER_UP_DONT_CARE OFF")
    elif job.design.startswith("rom:"):
        _, site, _spec = job.design.split(":")
        L.append(f'set_location_assignment M9K_{site}_N0 -to "u"')
        L.append("set_global_assignment -name ALLOW_POWER_UP_DONT_CARE OFF")
    elif job.design.startswith(("romx:", "romxk:")):
        _, site, a, q = job.design.split(":")
        L.append(f'set_location_assignment M9K_{site}_N0 -to "u"')
        L.append(f'set_location_assignment LAB_X{a.replace("_", "_Y")} -to "a[*]"')
        L.append(f'set_location_assignment LCCOMB_X{q.replace("_", "_Y")}_N0 -to "mx"')
        L.append("set_global_assignment -name ALLOW_POWER_UP_DONT_CARE OFF")
        if job.design.startswith("romxk:"):         # E2 (a dedicated clock pin) has no weak pull-up
            L.append("set_instance_assignment -name WEAK_PULL_UP_RESISTOR OFF -to B")
    elif job.design.startswith(("mux1p:", "mux1c:")):
        _, sd, sa, _k = job.design.split(":")
        x, y, _n = job.loc
        L.append(f'set_location_assignment LCCOMB_X{x}_Y{y}_N{sa} -to "src"')
        L.append(f'set_location_assignment LCCOMB_X{x}_Y{y}_N{sd} -to "dst"')
    elif job.design.startswith(("mux4:", "mux4x:", "mux4d:")):
        _, sd, srcs = job.design.split(":")
        x, y, _n = job.loc
        for i, sp in enumerate(srcs.split("-")):
            if job.design.startswith("mux4x:"):            # dx_dy_slot (source in another LAB)
                dx, dy, slot = (int(v) for v in sp.replace("m", "-").split("_"))
                L.append(f'set_location_assignment LCCOMB_X{x + dx}_Y{y + dy}_N{slot} -to "s{i}"')
            else:
                L.append(f'set_location_assignment LCCOMB_X{x}_Y{y}_N{sp} -to "s{i}"')
        L.append(f'set_location_assignment LCCOMB_X{x}_Y{y}_N{sd} -to "dst"')
    elif job.design.startswith(("mux:", "mux1:")):
        _, sa, sd, _sel = job.design.split(":")
        x, y, _n = job.loc
        for inst, slot in (("srca", sa), ("srcb", 30), ("keep", 28), ("dst", sd), ("outl", 26)):
            L.append(f'set_location_assignment LCCOMB_X{x}_Y{y}_N{slot} -to "{inst}"')
    elif job.design.startswith("lab2:"):
        _, ns, nd = job.design.split(":")
        x, y, _n = job.loc
        sy = y + int(job.loc[2])          # loc[2] = row offset of src (0: same LAB)
        L.append(f'set_location_assignment LCCOMB_X{x}_Y{sy}_N{ns} -to "src"')
        L.append(f'set_location_assignment LCCOMB_X{x}_Y{y}_N{nd} -to "dst"')
    elif job.design.startswith("tpl:"):
        _, tname, spec = job.design.split(":")
        L.append("set_global_assignment -name ALLOW_POWER_UP_DONT_CARE OFF")
        extra = os.path.join(TEMPLATE_DIR, tname, "extra.qsf")   # template's own pins etc.
        if os.path.exists(extra):
            with open(extra) as f:
                L += [ln.rstrip("\n") for ln in f if ln.strip() and not ln.startswith("#")]
        if spec != "asis":
            with open(os.path.join(TEMPLATE_DIR, tname, "locs.qsf")) as f:
                L += [ln.rstrip("\n") for ln in f if ln.strip()]
    elif job.design.startswith("reg:"):
        x, y, n = job.loc
        L.append(f'set_location_assignment LCCOMB_X{x}_Y{y}_N{n} -to "lut_inst"')
        L.append(f'set_location_assignment FF_X{x}_Y{y}_N{n + 1} -to "r"')
        # Power up low, with no NOT-gate push-back that would invert the stored state.
        L.append("set_global_assignment -name ALLOW_POWER_UP_DONT_CARE OFF")
        L.append("set_instance_assignment -name POWER_UP_LEVEL LOW -to r")
    elif job.design.startswith("tree:"):
        for name, (x, y, n) in zip(["l0", "l1", "l2", "l3", "lf"], TREE_LOCS):
            L.append(f'set_location_assignment LCCOMB_X{x}_Y{y}_N{n} -to "{name}"')
    elif job.design.startswith("ff:"):
        x, y, n = job.loc
        L.append(f'set_location_assignment FF_X{x}_Y{y}_N{n} -to "r"')
        if job.design == "ff:hi":
            L.append("set_instance_assignment -name POWER_UP_LEVEL HIGH -to r")
    elif job.design != "wire":
        x, y, n = job.loc
        L.append(f'set_location_assignment LCCOMB_X{x}_Y{y}_N{n} -to "lut_inst"')
    return "\n".join(L) + "\n"


def rom_words(spec: str, width: int = 9, depth: int = 512) -> list[int]:
    """ROM contents for design spec: "zero", "w<word>b<bit>" (one bit set) or "r<seed>"."""
    words = [0] * depth
    if spec.startswith("w"):
        w, b = spec[1:].split("b")
        words[int(w)] = 1 << int(b)
    elif spec.startswith("r"):
        import random
        r = random.Random(int(spec[1:]))
        words = [r.randrange(1 << width) for _ in range(depth)]
    return words


def rom_mif(words: list[int], width: int = 9) -> str:
    hw, ha = (width + 3) // 4, (len(words) - 1).bit_length() // 4 + 1
    lines = [f"WIDTH = {width};", f"DEPTH = {len(words)};", "ADDRESS_RADIX = HEX;", "DATA_RADIX = HEX;",
             "CONTENT BEGIN"]
    lines += [f"  {w:0{ha}X} : {v:0{hw}X};" for w, v in enumerate(words)]
    return "\n".join(lines + ["END;"]) + "\n"


def extra_files(job) -> dict[str, str]:
    if job.design.startswith("tpl:"):
        tdir = os.path.join(TEMPLATE_DIR, job.design.split(":")[1])
        return {f: open(os.path.join(tdir, f)).read() for f in sorted(os.listdir(tdir)) if f.endswith(".mif")}
    if job.design.startswith("rom:"):
        return {"rom.mif": rom_mif(rom_words(job.design.split(":")[2]))}
    if job.design.startswith(("romx:", "romxk:")):
        return {"rom.mif": rom_mif(rom_words("r1"))}
    if job.design.startswith("rom2:"):
        _, wd, _site, spec = job.design.split(":")
        w, d = (int(v) for v in wd.split("x"))
        return {"rom.mif": rom_mif(rom_words(spec, w, d), w)}
    if job.design.startswith("rom2p:"):
        _, wd, _site, spec, _seed = job.design.split(":")
        w, d = (int(v) for v in wd.split("x"))
        return {"rom.mif": rom_mif(rom_words(spec, w, d), w)}
    if job.design.startswith("ram:"):
        return {"rom.mif": rom_mif(rom_words(job.design.split(":")[2]))}
    if job.design.startswith("ramp:"):
        if (mode := job.design.split(":")[1]).startswith("sdpn"):
            w, d = (int(v) for v in mode[4:].split("x"))
            return {"rom.mif": rom_mif(rom_words("r7", w, d), w)}
        return {"rom.mif": rom_mif(rom_words("r7"))}
    if job.design.startswith("rr:"):
        return {"rom.mif": rom_mif(rom_words("zero"))}
    if job.design.startswith("demo:"):
        return {"rom.mif": rom_mif(rom_words("zero"))}
    return {}



REPO_OUT = os.path.realpath(os.path.join(HERE, "out"))


def bfile(out: str, name: str, ext: str) -> str:
    """Where a build's file lives (issue #39): for the repo's out/, the build cache out/builds/ (git never scans it),
    falling back to out/ itself for a file not moved there; any other root unchanged.  A new file goes to builds/."""
    if os.path.realpath(out) != REPO_OUT:
        return os.path.join(out, name + ext)
    p = os.path.join(out, "builds", name + ext)
    if os.path.exists(p):
        return p
    q = os.path.join(out, name + ext)
    return q if os.path.exists(q) else p


def bglob(out: str, pattern: str) -> list:
    """glob over out/ and, for the repo's out/, its build cache out/builds/ (issue #39)."""
    import glob as _g
    r = _g.glob(os.path.join(out, pattern))
    if os.path.realpath(out) == REPO_OUT:
        r += _g.glob(os.path.join(out, "builds", pattern))
    return r

def tool(name: str) -> str:
    return os.path.join(QUARTUS_BIN, name)


def build_one(job: Job, out: str, keep: bool) -> dict:
    rbf = bfile(out, job.name, ".rbf")
    meta_path = bfile(out, job.name, ".json")
    os.makedirs(os.path.dirname(rbf), exist_ok=True)
    if os.path.exists(rbf) and os.path.exists(meta_path):
        return dict(json.load(open(meta_path)), cached=True)
    work = os.path.join(out, "work", job.name)
    shutil.rmtree(work, ignore_errors=True)
    os.makedirs(work)
    if job.pins == "repo":
        proj, v, q = repo_project(job)
        vfile = proj + ".v"
    else:
        proj, v, q, vfile = "fuzz", verilog(job), qsf(job), "fuzz_top.v"
        if job.design.startswith("zq:"):             # the baseline's project file plus one global setting
            q = qsf(Job(job.dev, "lut:0000", job.loc, job.pins)) + "\n".join(ZQ_VARIANTS[job.design[3:]]) + "\n"
    open(os.path.join(work, vfile), "w").write(v)
    for fname, content in extra_files(job).items():
        open(os.path.join(work, fname), "w").write(content)
    open(os.path.join(work, proj + ".qsf"), "w").write(q)
    open(os.path.join(work, proj + ".qpf"), "w").write(f'PROJECT_REVISION = "{proj}"\n')
    meta = dict(job=job.name, dev=job.dev, part=DEVICES[job.dev][1], design=job.design,
                loc=list(job.loc), pins=job.pins, ok=False, times={})
    steps = [["quartus_map", proj], ["quartus_fit", proj], ["quartus_asm", proj],
             ["quartus_cpf", "-c", "-o", "bitstream_compression=off",
              f"output_files/{proj}.sof", os.path.abspath(rbf)]]
    for cmd in steps:
        t0 = time.time()
        r = subprocess.run([tool(cmd[0])] + cmd[1:], cwd=work, capture_output=True,
                           text=True, timeout=900)
        meta["times"][cmd[0]] = round(time.time() - t0, 2)
        if r.returncode:
            lines = (r.stdout + r.stderr).splitlines()
            errs = [l for l in lines if "Error" in l] or lines[-3:] or [f"exit {r.returncode}"]
            meta["error"] = f"{cmd[0]}: " + " | ".join(errs[:4])
            open(os.path.join(work, "failed.log"), "w").write(r.stdout + r.stderr)
            break
    else:
        meta["ok"] = os.path.exists(rbf)
    meta["total_s"] = round(sum(meta["times"].values()), 2)
    if meta["ok"]:
        json.dump(meta, open(meta_path, "w"), indent=1)
        if not keep:
            shutil.rmtree(work, ignore_errors=True)
    return meta


def chainx_slots(x: int, y: int, n0: int, dy: int, n: int) -> list:
    """#98: the slots of a chainx: design: consecutive LCCOMB slots (N0, N2, ... N30) from (x, y, n0), continuing at N0
    of the LAB at y + dy when a LAB is full."""
    out, cx, cy, cn = [], x, y, n0
    for _ in range(n):
        out.append((cx, cy, cn))
        cn += 2
        if cn > 30:
            cy, cn = cy + dy, 0
    return out


def parse_loc(s: str) -> tuple[int, int, int]:
    x, y, n = (int(v) for v in s.split(","))
    return x, y, n


def make_jobs(a) -> list[Job]:
    jobs = []
    if not a.no_control:
        jobs += [Job(d, des, loc, pins) for d, des, loc, pins in CONTROL]
    for dev in a.device or DEFAULT_DEVICES:
        for des in a.design or DEFAULT_DESIGNS:
            jobs.append(Job(dev, des, a.loc))
    return list(dict.fromkeys(jobs))


def sweep_jobs(a) -> list[Job]:
    masks = ["lut:0000"] + [f"lut:{1 << i:04X}" for i in range(16)]
    return [Job(a.device_one, m, a.loc) for m in masks]


def history(out: str) -> list[float]:
    t = []
    for fp in (bglob(out, "*.json") if os.path.isdir(out) else []):
        if fp.endswith(".json"):
            m = json.load(open(fp))
            if m.get("ok"):
                t.append(m["total_s"])
    return t


def estimate(jobs: list[Job], out: str, nj: int) -> str:
    todo = [j for j in jobs if not os.path.exists(bfile(out, j.name, ".rbf"))]
    h = history(out)
    if h:
        per = sorted(h)[len(h) // 2]
        basis = f"median of {len(h)} earlier compiles = {per:.0f} s"
    else:
        per = 20.0
        basis = ("no measurements yet; assuming ~20 s (the repo measured 9-10 s on the "
                 "EP4CE6 die, the 10CL016 die is ~40% larger)")
    total = len(todo) * per / max(1, nj)
    return (f"{len(todo)} of {len(jobs)} compiles to run, {nj} parallel, "
            f"~{total / 60:.1f} min ({basis})")


def run_jobs(jobs: list[Job], out: str, nj: int, keep: bool) -> int:
    os.makedirs(out, exist_ok=True)
    if not os.path.exists(tool("quartus_map")):
        print(f"quartus_map not found in {QUARTUS_BIN}; set QUARTUS_BIN")
        return 1
    print(estimate(jobs, out, nj))
    fails = 0
    with cf.ThreadPoolExecutor(nj) as ex:
        futs = {ex.submit(build_one, j, out, keep): j for j in jobs}
        for f in cf.as_completed(futs):
            m = f.result()
            tag = "cached" if m.get("cached") else ("ok" if m["ok"] else "FAIL")
            print(f"  [{tag:6s}] {m['job']:45s} {m.get('total_s', 0):6.1f} s "
                  f"{m.get('error', '')}")
            fails += not m["ok"]
    return 1 if fails else 0


# ---------------------------------------------------------------- analysis

def load(out: str, name: str) -> bytes | None:
    p = bfile(out, name, ".rbf")
    return open(p, "rb").read() if os.path.exists(p) else None


def cells(a: bytes, b: bytes, g: rbfgeom.Geometry, include_crc: bool = False):
    """Differing bits outside the header, as (frame, byte_in_frame, bit)."""
    first = g.first_crc_frame or 0
    res = []
    start = g.preamble + first * g.frame
    for i in range(start, g.preamble + g.nframes * g.frame):
        x = a[i] ^ b[i]
        if not x:
            continue
        f, pos = divmod(i - g.preamble, g.frame)
        if pos >= g.frame - 2 and not include_crc:
            continue
        for bit in range(8):
            if x >> bit & 1:
                res.append((f, pos, bit))
    return res


def describe_cells(cs) -> str:
    if not cs:
        return "none"
    fr = sorted({c[0] for c in cs})
    pos = sorted({c[1] for c in cs})
    return (f"{len(cs)} bits in {len(fr)} frames {fr[0]}..{fr[-1]}, "
            f"byte-in-frame {pos[0]}..{pos[-1]} ({len(pos)} distinct)")


def shape(cs):
    """Translation-invariant fingerprint: cells relative to the first one."""
    if not cs:
        return ()
    f0 = min(c[0] for c in cs)
    p0 = min(c[1] for c in cs)
    return tuple(sorted((f - f0, p - p0, b) for f, p, b in cs))


def report(out: str, repo: str | None) -> int:
    names = sorted(os.path.basename(f)[:-4] for f in bglob(out, "*.rbf"))
    if not names:
        print("nothing built yet")
        return 1
    geo = {}
    print("== Geometry per build ==")
    for n in names:
        buf = load(out, n)
        g = rbfgeom.infer(buf)
        geo[n] = g
        print(f"  {n:45s} {len(buf):9,d} B  {g.nframes}x{g.frame}  init 0x{(g.init or 0):04X}"
              f"  CRC {g.crc_range}")

    print("\n== Cross-device diffs (same design, same pins) ==")
    designs = sorted({n.split("__", 1)[1] for n in names if "__" in n})
    for a, b in PAIRS:
        for d in designs:
            na, nb = f"{a}__{d}", f"{b}__{d}"
            if na in geo and nb in geo:
                A, B = load(out, na), load(out, nb)
                if len(A) != len(B):
                    print(f"  {d:28s} {a} vs {b}: different size ({len(A):,} vs {len(B):,}) "
                          "-> different die")
                    continue
                if A == B:
                    print(f"  {d:28s} {a} vs {b}: BYTE-IDENTICAL")
                    continue
                g = geo[na]
                regs: dict[str, int] = {}
                for i in range(len(A)):
                    if A[i] != B[i]:
                        r = rbfgeom.region_of(g, i)
                        regs[r] = regs.get(r, 0) + 1
                print(f"  {d:28s} {a} vs {b}: differ in "
                      + ", ".join(f"{k} {v} B" for k, v in regs.items()))

    print("\n== LUT pair-diffs (mask 0000 vs others, CRC bytes excluded) ==")
    fingerprints = {}
    for n in names:
        parts = n.split("__")
        if len(parts) != 3 or not parts[1].startswith("lut0000"):
            continue                      # hand-made files (lo_*, x8888*), FF builds
        dev, d, pins = parts
        if not d.startswith("lut0000"):
            continue
        loc = d[len("lut0000"):]
        z = load(out, n)
        for m in ("FFFF", "8888", "DEAD"):
            other = f"{dev}__lut{m}{loc}__{pins}"
            if other in geo:
                cs = cells(z, load(out, other), geo[n])
                fingerprints[(dev, m, loc, pins)] = cs
                print(f"  {dev:8s} {loc:10s} 0000->{m}: {describe_cells(cs)}")
    for a, b in PAIRS:
        for (dev, m, loc, pins), cs in sorted(fingerprints.items()):
            other = fingerprints.get((b, m, loc, pins))
            if dev != a or other is None:
                continue
            print(f"  mask {m} {loc}: {a} vs {b}: absolute "
                  f"{'SAME' if sorted(cs) == sorted(other) else 'different'}, relative shape "
                  f"{'SAME' if shape(cs) == shape(other) else 'different'}")

    if repo:
        print("\n== Control: your EP4CE6 build vs the repo's golden_rbf_modeH ==")
        gdir = os.path.join(repo, "results", "golden_rbf_modeH")
        g0 = os.path.join(gdir, "X10_Y2_N0_mask0000_q211.rbf")
        g1 = os.path.join(gdir, "X10_Y2_N0_maskDEAD_q211.rbf")
        m0 = load(out, "ce6__lut0000_X10Y2N0__repo")
        m1 = load(out, "ce6__lutDEAD_X10Y2N0__repo")
        if os.path.exists(g0) and os.path.exists(g1) and m0 and m1:
            G0, G1 = open(g0, "rb").read(), open(g1, "rb").read()
            gg = rbfgeom.infer(G0)
            gold = cells(G0, G1, gg)
            mine = cells(m0, m1, gg)
            print(f"  repo  pair-diff: {describe_cells(gold)}")
            print(f"  yours pair-diff: {describe_cells(mine)}")
            print(f"  LUT cells {'MATCH' if sorted(gold) == sorted(mine) else 'DIFFER'}")
            # The repo documents [0x29,0x35) and [0x49,0x4B) as per-build variable.
            var = set(range(0x29, 0x35)) | set(range(0x49, 0x4B))
            for tag, mine_f, gold_f in (("0000", m0, G0), ("DEAD", m1, G1)):
                d = [i for i in range(len(gold_f)) if mine_f[i] != gold_f[i]]
                rest = [i for i in d if i not in var]
                print(f"  mask {tag}: byte-identical {mine_f == gold_f}; {len(d)} B differ, "
                      f"{len(rest)} outside the variable header bytes"
                      + (f" (first {', '.join(hex(i) for i in rest[:8])})" if rest else ""))
        else:
            print("  control builds or golden files missing")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default=os.path.join(HERE, "out"))
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("parts")
    for name in ("plan", "build"):
        p = sub.add_parser(name)
        p.add_argument("--device", action="append", choices=sorted(DEVICES))
        p.add_argument("--design", action="append",
                       help="wire | lut:XXXX (hex mask); repeatable")
        p.add_argument("--loc", type=parse_loc, default=DEFAULT_LOC, help="X,Y,N")
        p.add_argument("--no-control", action="store_true")
        p.add_argument("--jobs", type=int, default=2)
        p.add_argument("--keep", action="store_true", help="keep Quartus work dirs")
    p = sub.add_parser("sweep")
    p.add_argument("--device", dest="device_one", required=True, choices=sorted(DEVICES))
    p.add_argument("--loc", type=parse_loc, required=True)
    p.add_argument("--jobs", type=int, default=2)
    p.add_argument("--keep", action="store_true")
    p.add_argument("--dry-run", action="store_true")
    p = sub.add_parser("report")
    p.add_argument("--repo", help="path to a Cyclone_CRAM_Mapper checkout (for the control)")
    a = ap.parse_args()

    if a.cmd == "parts":
        tcl = os.path.join(a.out, "parts.tcl")
        os.makedirs(a.out, exist_ok=True)
        open(tcl, "w").write(
            'load_package device\n'
            'foreach fam {"Cyclone IV E" "Cyclone 10 LP"} {\n'
            '  foreach p [get_part_list -family $fam] { puts "$fam|$p" }\n}\n')
        r = subprocess.run([tool("quartus_sh"), "-t", tcl], capture_output=True, text=True)
        keep = ("EP4CE6", "EP4CE10", "EP4CE15", "10CL006", "10CL010", "10CL016")
        for line in r.stdout.splitlines():
            if "|" in line and any(k in line for k in keep):
                print(line)
        return r.returncode
    if a.cmd in ("plan", "build"):
        jobs = make_jobs(a)
        if a.cmd == "plan":
            for j in jobs:
                print(f"  {j.name}  ({DEVICES[j.dev][1]})")
            print(estimate(jobs, a.out, a.jobs))
            return 0
        return run_jobs(jobs, a.out, a.jobs, a.keep)
    if a.cmd == "sweep":
        jobs = sweep_jobs(a)
        if a.dry_run:
            for j in jobs:
                print(" ", j.name)
            print(estimate(jobs, a.out, a.jobs))
            return 0
        return run_jobs(jobs, a.out, a.jobs, a.keep)
    return report(a.out, a.repo)


if __name__ == "__main__":
    sys.exit(main())
