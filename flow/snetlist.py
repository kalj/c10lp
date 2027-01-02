#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Decoder (goal C, R5), step 4: a netlist from the bitstream alone, proven equivalent to the source (criterion C5).

From the decoded switches and rule bundles (flow/sdecode.py): every placed LE (its "used" cell) becomes a LUT4 with
the mask in its 16 cells (minterm bit j = physical input j) and, where its register pair-select cell is set, a
register on K (D = the LUT output; clock enable from the LAB control mux's enable line, traced like any LUT input).
Each LUT input is traced to its source as in flow/sconnect.py, keeping the path: an LE's direct (local) line or one
of its buffers (second path), whose output select says combinational (1) or registered (0) (le_output_select.json);
an LE's own register over the hard-wired input 0; or a pin (D1..D4 = A..D, by the pin path it starts on).  D5 is
the LE output driving the output path.  The netlist is written as Verilog and Yosys proves it equivalent to the
source (miter, SAT with temporal induction from all-zero registers).

  snetlist.py V TOP [RBF]       (default RBF: out/ypnr_TOP.rbf)
"""
import json
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping", "nextpnr")]
OUT = os.path.join(HERE, "out")
NODE = re.compile(r"(\w+?)_X(\d+)_Y(\d+)_N(\d+)_I(\d+)$")
PINS = {"PIN_N3": "A", "PIN_P3": "B", "PIN_R3": "C", "PIN_T3": "D"}



def _cell(f: int, b: int, p: int) -> tuple:
    """A cell normalised as asm.finish writes it (routegraph.cell_of). A checker refuses an address it can't normalise
    instead of falling back to the raw one (Kepler on #80, 2026-12-26; 0 such cells in the rule bundles and the strict
    table when added)."""
    import lutpos
    import routegraph as G
    c = G.cell_of(f, b + lutpos.PLANE_START[p])
    if c is None:
        raise SystemExit(f"cell ({f}, {b}, {p}) can't be normalised: refusing")
    return c

def source_index(net: dict, i: int) -> tuple:
    """(the source's index of a net's bit i, a width: over 1 if the name carries an index).  A vector needn't start at 0: SERV's `reg [4:2]
    o_cnt` (#96) was named o_cnt[0] here and o_cnt[2] in Yosys, and one register without its partner leaves all behind it unproven."""
    w, first = len(net["bits"]), net.get("offset", 0)
    return first + (w - 1 - i if net.get("upto") else i), max(w, 2) if first else w


def reg_names_yosys(top: str) -> dict:
    """(x, y, slot n) -> the register's net in Yosys's synthesized netlist (out/TOP.json), as name[index]: nextpnr's
    net nB is Yosys's bit B (c10lp_netlist.py), and the DFF at a bel drives its Q net."""
    r = json.load(open(os.path.join(OUT, f"npnr_{top}_routed.json")))
    mod = next(iter(r["modules"].values()))
    bitname = {}
    for nm, net in mod["netnames"].items():
        for b in net["bits"]:
            bitname[b] = nm
    y = json.load(open(os.path.join(OUT, f"{top}.json")))
    ym = y["modules"][top]
    yname = {}
    ports = set(ym.get("ports", {}))

    def rank(nm):                                        # prefer a plain register name over a port's (Q) or a $ name
        return (nm.startswith("$"), nm in ports)
    for nm, net in ym["netnames"].items():
        for i, b in enumerate(net["bits"]):
            if isinstance(b, int) and (b not in yname or rank(nm) < rank(yname[b][0])):
                yname[b] = (nm, *source_index(net, i))
    out = {}
    for _c, cell in mod["cells"].items():
        m = re.match(r"X(\d+)Y(\d+)/LE(\d+)_FF$", cell.get("attributes", {}).get("NEXTPNR_BEL", ""))
        if not (m and cell["connections"].get("Q")):
            continue
        nn = bitname.get(cell["connections"]["Q"][0], "")
        if re.match(r"n(\d+)$", nn) and int(nn[1:]) in yname:
            nm, i, w = yname[int(nn[1:])]
            out[(int(m[1]), int(m[2]), 2 * int(m[3]))] = (nm, i, w)
    return out


def reg_names(top: str) -> dict:
    """(x, y, slot n) -> the source design's name of the register placed there (nextpnr's routed design: the DFF at
    that bel, its Q net's name): a hint for the equivalence proof, which checks it (a wrong one fails the proof)."""
    r = json.load(open(os.path.join(OUT, f"npnr_{top}_routed.json")))
    mod = next(iter(r["modules"].values()))
    name_of = {}
    for nm, net in mod["netnames"].items():
        for i, b in enumerate(net["bits"]):
            if not nm.startswith("$") and (b not in name_of or "$" in name_of[b]):
                name_of[b] = f"{nm}[{i}]" if len(net["bits"]) > 1 else nm
    out = {}
    for _c, cell in mod["cells"].items():
        m = re.match(r"X(\d+)Y(\d+)/LE(\d+)_FF$", cell.get("attributes", {}).get("NEXTPNR_BEL", ""))
        if m and cell["connections"].get("Q"):
            nm = name_of.get(cell["connections"]["Q"][0])
            if nm:
                out[(int(m[1]), int(m[2]), 2 * int(m[3]))] = nm
    return out


def decompile(rbf: bytes, ports=("K", "A", "B", "C", "D", "Q"), names=None, decoded=None) -> str:
    import lutpos
    import m9kblock
    import sdecode as SD
    r = None
    if decoded and os.path.exists(decoded):
        # sdecode.py --save's result for this very file (issue #23: one decode per build); else decode here
        import hashlib
        import pickle
        sv = pickle.load(open(decoded, "rb"))
        if sv.get("sha256") == hashlib.sha256(rbf).hexdigest():
            r = sv["result"]
    if r is None:
        r = SD.Decoder().decode(rbf)
    rules = {k for (k, _v) in r["switches"] if isinstance(k, tuple)}
    back = {v: u for (u, v) in r["switches"] if isinstance(u, str)}
    lib = json.load(open(os.path.join(OUT, "iopaths.json")))
    pin_of = {}                                          # a pin path's nodes -> its pin
    for key, path in lib["input"].items():
        for nd in path:
            pin_of.setdefault(nd, key.split("|")[0])
    used = sorted((k[1], k[2], k[3]) for k in rules if k[0] == "used")

    def le_sig(x, y, n, path):
        """The signal an LE drives on `path` ('direct' or buffer parity 0 / 1): its LUT (F) or register (Q)."""
        key = ("osel", x, y, n, "direct_line") if path == "direct" else ("osel2", x, y, n, path)
        return f"f_{x}_{y}_{n}" if key in rules else f"q_{x}_{y}_{n}"

    blocks = r.get("m9k") or {}                          # #106: the ROMs in M9K blocks (flow/m9kdecode.py)

    def trace(w):
        seen = set()
        while w in back and w not in seen:
            seen.add(w)
            w = back[w]
        m = NODE.match(w)
        if m and m[1] == "LE_BUFFER":
            b = int(m[5])
            return le_sig(int(m[2]), int(m[3]), 2 * (b // 2), b % 2)
        if m and m[1] == "M4K_BUFFER" and (b := blocks.get(f"X{m[2]}_Y{m[3]}")):
            bit = m9kblock.data_bit(b.get("kind", "rom"), int(m[5]))
            if bit < (36 if b.get("wide") else 9):                             # another port's buffer: not traced, a problem
                return f"rom_{m[2]}_{m[3]}_q[{bit}]"
        for nd in (w,) + tuple(seen):
            if nd in pin_of and pin_of[nd] in PINS:
                return PINS[pin_of[nd]]
        return None

    lines, inputs, problems = [], {}, []
    for (k) in rules:
        if k[0] == "feedback":
            inputs[(k[1], k[2], k[3], 0)] = f"q_{k[1]}_{k[2]}_{k[3]}"
        elif k[0] == "lutin":
            _t, x, y, n, inp, kind, src = k
            if kind == "LL":
                s = le_sig(x, y, 2 * int(src), "direct")
            else:
                s = trace(f"LOCAL_INTERCONNECT_X{x}_Y{y}_N0_I{src}")
            if s is None:
                problems.append(f"LE X{x}Y{y} N{n} input {inp}: source not traced")
            inputs[(x, y, n, int(inp))] = s or "1'b1"
    # clock enables per LAB: the control mux's slot-2 line (ctlmux "k|2") when the LAB uses ENA
    ena = {}
    for k in rules:
        if k[0] == "ctlmux" and k[3].endswith("|2") and ("ctlport", k[1], k[2], "ENA") in rules:
            ena[(k[1], k[2])] = trace(f"LOCAL_INTERCONNECT_X{k[1]}_Y{k[2]}_N0_I{k[3].split('|')[0]}") or "1'b1"
    # clears per LAB (asm.py Asm.CONTROL): CLRN through the control mux's slot 0, SCLR through slot 2, each register
    # using one only when its own enable bit (aclr_en / sclr_en) is set; semantics as data/dffeas_equiv.v (the gold's
    # model): asynchronous clear (active low), then a synchronous clear (active high) under the clock enable
    clrn, sclr = {}, {}
    for k in rules:
        if k[0] == "ctlmux" and k[3].endswith("|0") and ("ctlport", k[1], k[2], "CLRN") in rules:
            clrn[(k[1], k[2])] = trace(f"LOCAL_INTERCONNECT_X{k[1]}_Y{k[2]}_N0_I{k[3].split('|')[0]}")
        if k[0] == "ctlmux" and k[3].endswith("|2") and ("ctlport", k[1], k[2], "SCLR") in rules:
            sclr[(k[1], k[2])] = trace(f"LOCAL_INTERCONNECT_X{k[1]}_Y{k[2]}_N0_I{k[3].split('|')[0]}")
    # every LAB with a register must be clocked (review T4: the decompiler assumed K for every register): the LAB's
    # clock through a line or straight from its buffer, and its row's clock select
    for (x, y) in sorted({(k[1], k[2]) for k in rules if k[0] == "pair"}):
        if ("clk_line", x, y) not in rules and ("clk_direct", x, y) not in rules:
            problems.append(f"LAB X{x}Y{y} has a register but no decoded LAB clock")
        region = max(r for r in (0, 13, 21, 30) if r <= x)  # the row clock region of the LAB's column (asm ROWSEL_FRAME)
        if ("rowclock", region, y) not in rules:
            problems.append(f"LAB X{x}Y{y} has a register but no row clock select for its region (X{region}, Y{y})")
    # F1 (#98): carry chains. An LE whose c-input select cells ('used', 'feedback') are both clear while its LUT cells
    # are set takes the carry: its c position (physical input 0) is the previous LE's carry-out (N-2; LE0's from LE15
    # of the LAB above). Every LE's carry-out is the stored mask's DATAD = 0 half (physical input 1 = 0) at its own
    # inputs and carry-in (docs/RESULTS.md "Arithmetic mode"; the stored masks carry Quartus's alternating polarity, so
    # the hardware needs no inversion). A carry-in that can't be traced to an LE is refused.
    import routegraph as G
    labs_ = {(k[1], k[2]) for k in rules if len(k) > 2 and isinstance(k[1], int) and isinstance(k[2], int)}
    def mask_of(x, y, n):
        try:
            cells = [_cell(f, b, p) for f, b, p in lutpos._predict_phys(x, y, n)]
        except (ValueError, KeyError):
            return None
        return sum(1 << i for i, (f, b, p) in enumerate(cells) if rbf[32 + f * 255 + b] >> p & 1)
    usedset = set(used)
    carry_le = sorted((x, y, n) for x, y in labs_ for n in range(0, 32, 2)
                      if (x, y, n) not in usedset and ("feedback", x, y, n) not in rules and mask_of(x, y, n))
    cdefs, cdone = [], set()
    def prev_of(x, y, n):
        return (x, y, n - 2) if n else ((x, y + 1, 30) if (x, y + 1) in labs_ or mask_of(x, y + 1, 30) is not None else None)
    def cout(x, y, n, depth=0):
        """The carry-out wire of LE (x, y, n), defined once."""
        nm = f"co_{x}_{y}_{n}"
        if (x, y, n) in cdone:
            return nm
        m = mask_of(x, y, n)
        if m is None or depth > 64:
            problems.append(f"carry-out of X{x}Y{y} N{n}: not an LE position (or the chain doesn't end): refused")
            cdone.add((x, y, n)); cdefs.append(f"  wire {nm} = 1'b0;")
            return nm
        lo = [m >> j & 1 for j in range(16) if not (j >> 1) & 1]           # phys1 (DATAD) = 0: j in 0,1,4,5,8,9,12,13
        dep_c = any(m >> j & 1 != m >> (j ^ 1) & 1 for j in range(16) if not (j >> 1) & 1)
        if dep_c and (x, y, n) not in carry_set:
            # Kepler on #98 (29 Dec): which signal a plain LE's carry half sees when it depends on c (its own data-c, or
            # the chain) isn't measured, and the two give different functions; the flow never makes one (a chain
            # start's mask doesn't depend on c): refused, not assumed
            problems.append(f"X{x}Y{y} N{n}: a plain LE whose carry half depends on c feeds a carry LE: refused")
            cdone.add((x, y, n)); cdefs.append(f"  wire {nm} = 1'b0;")
            return nm
        cin = cout(*prev_of(x, y, n), depth + 1) if dep_c and prev_of(x, y, n) else ("1'b0" if not dep_c else None)
        if cin is None:
            problems.append(f"carry-out of X{x}Y{y} N{n} depends on its carry-in, which has no LE before it: refused")
            cin = "1'b0"
        ins_ = [inputs.get((x, y, n, j), "1'b1") for j in range(4)]
        if (x, y, n) in carry_set:
            ins_[0] = cin
        cdone.add((x, y, n))
        cdefs.append(f"  wire {nm} = m_{x}_{y}_{n}[{{{ins_[3]}, {ins_[2]}, 1'b0, {ins_[0] if (x, y, n) in carry_set else cin}}}];"
                     if (x, y, n) in usedset or (x, y, n) in carry_set
                     else f"  wire {nm} = 16'h{m:04x} >> {{{ins_[3]}, {ins_[2]}, 1'b0, {cin}}} & 1'b1;")
        return nm
    carry_set = set(carry_le)
    for x, y, n in carry_le:
        if (x, y, n, 0) in inputs:
            problems.append(f"LE X{x}Y{y} N{n} takes the carry but also has a routed input 0: refused")
        pv = prev_of(x, y, n)
        if pv is None:
            problems.append(f"LE X{x}Y{y} N{n} takes the carry with no LE before it (stray carry select): refused")
            continue
        if pv not in usedset and pv not in carry_set:
            # #98 condition 3: below a chain's end Quartus leaves an empty LE ('00', no LUT cells: 448 of 476 chain
            # builds) or a plain one ('10'); a carry LE after an LE that isn't placed never occurs: a stray select
            problems.append(f"LE X{x}Y{y} N{n} takes the carry from an LE that isn't placed (stray carry select): refused")
            continue
        inputs[(x, y, n, 0)] = cout(*pv)
    roms = []
    for site, b in sorted(blocks.items()):
        nm = "rom_" + site[1:].replace("_Y", "_")
        pins = []
        if b.get("kind") == "ram":                       # #106: every input is connected (m9kdecode.decode_ram), except the
            # data pins of a narrower RAM: undefined here, so a design that reads such a bit can't be proven
            at = {}
            for pin in [f"{c}{k}" for c in "ABD" for k in range(36 if c == "D" and b.get("wide") else 9)] + ["WE"]:
                if pin in b["pins"] and b["pins"][pin] is None:          # an address pin (16 to 256 words, m9kdecode.decode_ram): 0 reads 0, the top ones 1
                    at[pin] = None if pin[0] == "D" else "1'b0" if pin[1] == "0" else "1'b1"
                    continue
                at[pin] = trace(f"LOCAL_INTERCONNECT_{site}_N0_I{b['pins'].get(pin)}")
                if at[pin] is None:
                    problems.append(f"M9K {site} pin {pin}: source not traced")
            if b.get("wide"):                                # #96: 256 x 36, its eight address bits on pins 1-8
                bus = lambda c: "{" + ", ".join(at[f"{c}{k}"] or "1'bx" for k in (range(35, -1, -1) if c == "D" else range(8, 0, -1))) + "}"  # noqa: E731
                init, unknown = sum(w << (36 * a) for a, w in enumerate(b["words"])), "1'bx"
                roms.append(f"  wire [35:0] {nm}_q;\n  C10LP_M9K_RAMW #(.INIT(9216'h{init:x})) {nm} (.CLK_C(K), .PORT_R_CLK(K), .PORT_W_CLK(K), .PORT_R_ADDR({bus('B')}), "
                            f".PORT_R_RD_DATA({nm}_q), .PORT_W_ADDR({bus('A')}), .PORT_W_WR_EN({at['WE'] or unknown}), .PORT_W_WR_DATA({bus('D')}));")
                continue
            bus = lambda c: "{" + ", ".join(at[f"{c}{k}"] or "1'bx" for k in reversed(range(9))) + "}"  # noqa: E731
            init, unknown = sum(w << (9 * a) for a, w in enumerate(b["words"])), "1'bx"
            roms.append(f"  wire [8:0] {nm}_q;\n  C10LP_M9K_RAM #(.INIT(4608'h{init:x})) {nm} (.CLK_C(K), .PORT_R_CLK(K), .PORT_W_CLK(K), .PORT_R_ADDR({bus('B')}), "
                        f".PORT_R_RD_DATA({nm}_q), .PORT_W_ADDR({bus('A')}), .PORT_W_WR_EN({at['WE'] or unknown}), .PORT_W_WR_DATA({bus('D')}));")
            continue
        for k in range(9):
            if k in b["address"] and b["address"][k] is None:
                pins.append("1'b1")                      # unconnected (flow/m9kdecode.py): reads 1
                continue
            s_ = trace(f"LOCAL_INTERCONNECT_{site}_N0_I{b['address'].get(k)}")
            pins.append(s_ or "1'b1")
            if s_ is None:
                problems.append(f"M9K {site} address pin {k}: source not traced")
        init = sum(w << (9 * a) for a, w in enumerate(b["words"]))
        roms.append(f"  wire [8:0] {nm}_q;\n  C10LP_M9K_ROM #(.INIT(4608'h{init:x})) {nm} (.PORT_R_CLK(K), "
                    f".PORT_R_ADDR({{{', '.join(reversed(pins))}}}), .PORT_R_RD_DATA({nm}_q));")
    regs = []
    for x, y, n in sorted(usedset | carry_set):
        # normalised as asm.finish writes them (a plane-boundary LE's mask bits at raw byte 253 are in the next plane:
        # rd188169's two N24 LEs at Y22 read as other functions, "not proven equivalent", 2026-12-26)
        import routegraph as G
        cells = [_cell(f, b, p) for f, b, p in lutpos._predict_phys(x, y, n)]
        mask = sum(1 << i for i, (f, b, p) in enumerate(cells) if rbf[32 + f * 255 + b] >> p & 1)
        ins = [inputs.get((x, y, n, j), "1'b1") for j in range(4)]
        lines.append(f"  wire f_{x}_{y}_{n}; wire [15:0] m_{x}_{y}_{n} = 16'h{mask:04x};")
        lines.append(f"  assign f_{x}_{y}_{n} = m_{x}_{y}_{n}[{{{ins[3]}, {ins[2]}, {ins[1]}, {ins[0]}}}];")
        if ("pair", x, y, n) in rules:
            en = ena.get((x, y), "1'b1")
            q_, f_ = f"q_{x}_{y}_{n}", f"f_{x}_{y}_{n}"
            cl = clrn.get((x, y)) if ("aclr_en", x, y, n) in rules else None
            sc = sclr.get((x, y)) if ("sclr_en", x, y, n) in rules else None
            for kind, sig in (("aclr_en", cl), ("sclr_en", sc)):
                if (kind, x, y, n) in rules and sig is None:
                    problems.append(f"LE X{x}Y{y} N{n}: {kind} set but its LAB's control line not traced")
            nxt = f"({sc}) ? 1'b0 : {f_}" if sc else f_
            if cl:
                regs.append(f"  reg {q_} = 1'b0;\n  always @(posedge K or negedge {cl}) if (!{cl}) {q_} <= 1'b0; "
                            f"else if ({en}) {q_} <= {nxt};")
            else:
                regs.append(f"  reg {q_} = 1'b0;\n  always @(posedge K) if ({en}) {q_} <= {nxt};")
        else:
            lines.append(f"  wire q_{x}_{y}_{n} = 1'b0;")
    # D5: the output path's line in the I/O block at X6Y0, traced back
    q = None
    for v in back:
        if v.startswith("LOCAL_INTERCONNECT_X6_Y0_"):
            q = trace(v)
    if q is None:
        problems.append("D5's driver not traced")
    # the source module's ports (the miter needs the same interface); a pin the source lacks reads 0
    decl = ", ".join(f"output wire {p_}" if p_ == "Q" else f"input wire {p_}" for p_ in ports)
    extra = [f"  wire {p_} = 1'b0;" for p_ in ("A", "B", "C", "D") if p_ not in ports]
    # registers under the design's names (vectors rebuilt from name[i]), so the proof can pair them with the source's
    # one single-bit wire per decoded register, named as the gold's bit after splitnets (name[i]); vectors aren't
    # declared, so bits we don't decode (a vector bit that is another net, e.g. r[0] = Q) aren't left undriven
    alias, decl_alias = [], []
    for (x, y, n), (nm, i, w) in (names or {}).items():
        if nm in ports:                                  # a register named after a port (Q): the D5 trace drives it
            continue
        bit = f"\\{nm}[{i}] " if w > 1 else (nm if re.match(r"[A-Za-z_]\w*$", nm) else f"\\{nm} ")
        decl_alias.append(f"  wire {bit};")
        alias.append(f"  assign {bit} = q_{x}_{y}_{n};")
        if w == 1:
            # the gold may keep a one-bit net as name[0] (cnt_en under Yosys 0.66: "c_dffeas_q_6_d_$lut_Y.A[0]"); an
            # alias for both spellings, the unmatched one is ignored by equiv_make (bit 0 unpaired left all 24 unproven)
            decl_alias.append(f"  wire \\{nm}[0] ;")
            alias.append(f"  assign \\{nm}[0]  = q_{x}_{y}_{n};")
    src = f"module decoded({decl});\n"
    src += "\n".join(extra + roms + lines + cdefs + regs + decl_alias + alias) + f"\n  assign Q = {q or "1'b0"};\nendmodule\n"
    return src, problems, len(usedset | carry_set)



def _methods(eqproof) -> list:
    """[(name, commands)] of the ways to prove modules gold and gate equal, tried in turn."""
    # 1) registers paired by name, the pairing proven (induction depth 10: depth 2 left true points unproven, rd9645; depth 5 in a 25-LE design, rd39251);
    # 2) else a miter of the outputs, SAT with temporal induction from all-zero registers (both power up 0)
    # #88: depth 2 first, depth 10 only if something is left unproven: a point proven at any depth is proven (the depth
    # bounds completeness, not soundness), and depth 10 took ~4.8 s where depth 2 proved the same design in ~0.2 s
    return [("equiv_make / equiv_simple / equiv_induct, registers paired by name and the pairing proven, depth 2",
             eqproof.commands(2)),
            ("equiv_make / equiv_induct, registers paired by name and the pairing proven, all at once",
             eqproof.commands(1, joint=True)),
            ("equiv_make / equiv_simple / equiv_induct, registers paired by name and the pairing proven",
             eqproof.commands(10)),
            ("miter of the outputs, SAT with temporal induction from all-zero registers",
             "miter -equiv -flatten -make_outputs gold gate miter; hierarchy -top miter; async2sync; "
             "sat -verify -tempinduct -prove trigger 0 -set-init-zero -maxsteps 40 miter")]


def prove(top: str, path: str):
    """Is the decompiled netlist at `path` (module `decoded`) equivalent to Yosys's synthesized netlist out/TOP.json?
    (ok, how, the last Yosys run).  The standing assumption of every stage: both sides power up with all registers 0
    (the base case of the induction, itself proven since 2026-12-31: flow/eqproof.py; the device clears every register at configuration: on silicon, hwtests/regtest.py
    checks D5 = 0 right after loading, 12 / 12, and hwtests/fsmtest.py starts from state 0, 6 / 6; docs/RESULTS.md),
    so states unreachable from all-zero are not compared.  tests/test_proof_controls.py: a mutated LUT mask and a mutated register enable must
    stay unproven at every stage (Kepler on #88)."""
    import eqproof
    if "C10LP_M9K_R" in open(path).read() or any(
            c["type"] in ("C10LP_M9K_ROM", "C10LP_M9K_RAM", "C10LP_M9K_RAMW") for c in json.load(open(f"out/{top}.json"))["modules"][top]["cells"].values()):
        return prove_roms(top, path)
    # gold: the source with unused ports padded to the decoded module's interface
    # gold: Yosys's synthesized netlist (what the flow placed), its cells through Yosys's own simulation models
    load = (f"read_json out/{top}.json; read_verilog -overwrite +/intel/cyclone10lp/cells_sim.v; read_verilog -overwrite data/dffeas_equiv.v; read_verilog -overwrite yosys/c10lp_alu_sim.v; hierarchy -top {top}; proc; "
            f"flatten; opt_clean; splitnets; rename {top} gold; "
            f"read_verilog {path}; rename decoded gate; proc; opt_clean; ")
    for how, cmd in _methods(eqproof):
        p = eqproof.run(load, cmd)
        ok = p.returncode == 0
        if ok:
            break
    return ok, how, p



def prove_roms(top: str, path: str):
    """prove() for a design with M9K ROMs (#106): the blocks are cut out of both sides, contents compared here, clock and
    address proven equal (flow/m9kproof.py).  Same models and register pairing as above."""
    import m9kproof
    models = ("read_verilog -overwrite -lib yosys/c10lp_m9k_bb.v yosys/c10lp_m9kram_bb.v yosys/c10lp_m9kramw_bb.v; read_verilog -overwrite +/intel/cyclone10lp/cells_sim.v; "
              "read_verilog -overwrite data/dffeas_equiv.v; read_verilog -overwrite yosys/c10lp_alu_sim.v; ")
    mods = []
    with tempfile.TemporaryDirectory() as td:
        for name, read in ((top, f"read_json out/{top}.json"), ("decoded", f"read_verilog {path}")):
            f = os.path.join(td, name + ".json")
            p = subprocess.run(["yosys", "-q", "-p", f"{read}; {models}hierarchy -top {name}; proc; flatten; opt_clean; splitnets; "
                                f"write_json {f}"], capture_output=True, text=True)
            if p.returncode:
                return False, "M9K proof", p
            mods.append(json.load(open(f))["modules"][name])
    try:
        ok, how = m9kproof.prove(*mods)
    except (ValueError, RuntimeError) as e:
        ok, how = False, str(e)
    return ok, how, subprocess.CompletedProcess([], 0 if ok else 1, how, "")


class Reason(str):
    """Why prove_source() answers as it does: the text for the reader, and .kind, which the decision rests on:
    "proven", "different", "failed" (a proof was tried and failed), "timeout" (no proof in time, but the first cycles and a
    long simulation were compared) or "not compared" (one of those two didn't finish either)."""
    kind = "not compared"

    def __new__(cls, kind, text):
        r = super().__new__(cls, text)
        r.kind = kind
        return r


def _source_load(src: str, top: str, net: str | None) -> tuple:
    """(commands that read the cells' models, commands that leave the source as gold and the netlist as gate, the netlist's cell types)"""
    import srcrom
    models = ("read_verilog -overwrite +/intel/cyclone10lp/cells_sim.v; read_verilog -overwrite data/dffeas_equiv.v; "
              "read_verilog -overwrite yosys/c10lp_alu_sim.v; ")
    cells = {c["type"] for c in json.load(open(net or f"out/{top}.json"))["modules"][top]["cells"].values()}
    if "C10LP_M9K_RAM" in cells:
        models += "read_verilog -overwrite yosys/c10lp_m9kram_sim.v; "
    if "C10LP_M9K_RAMW" in cells:
        models += "read_verilog -overwrite yosys/c10lp_m9kramw_sim.v; "
    if "C10LP_M9K_ROM" in cells:
        models += "read_verilog -overwrite yosys/c10lp_m9k_sim.v; "      # #106: the block as a memory with an output register
    load = (f"{models}read_verilog -overwrite {src}; hierarchy -top {top}; proc; flatten; memory -nomap; memory_map; opt_clean; splitnets; "
            f"rename {top} gold; design -stash gold; read_json {net or f'out/{top}.json'}; {models}hierarchy -top {top}; proc; "
            f"{srcrom.MODEL_X if cells & set(srcrom.RAMS) else ''}flatten; memory -nomap; memory_map; opt_clean; splitnets; rename {top} gate; "
            "design -stash gate; design -copy-from gold -as gold gold; design -copy-from gate -as gate gate; ")
    return models, load, cells


def simulate_source(src: str, top: str, net: str | None = None, cycles: int = 100_000, limit: int = 600) -> tuple:
    """Icarus Verilog runs the source and the synthesized netlist side by side with random inputs, each held for 1 to 200 cycles, from power-up.  It shares
    nothing with the joint proof but the cells' models, so it can catch a fault in the proof (Kepler, #96).  Outputs are compared where the source
    gives 0 or 1.  -> (equal?, what it saw); None: it couldn't run or compared nothing."""
    import jointproof
    with tempfile.TemporaryDirectory() as td:
        try:
            models, _, _ = _source_load(src, top, net)
            jointproof._yosys(f"read_verilog {src}; hierarchy -top {top}; proc; write_json {td}/ports.json", limit)
            d = json.load(open(net or f"out/{top}.json"))
            for c in d["modules"][top]["cells"].values():                    # contents left open are 0 on the chip (ynet.rams, roms)
                if isinstance(c.get("parameters", {}).get("INIT"), str):
                    c["parameters"]["INIT"] = c["parameters"]["INIT"].replace("x", "0")
            json.dump(d, open(f"{td}/net.json", "w"))
            jointproof._yosys(f"read_json {td}/net.json; {models}hierarchy -top {top}; proc; flatten; opt_clean; rename {top} the_netlist; "
                              f"write_verilog -noattr {td}/gate.v", limit)
            ports = {p: (x["direction"], len(x["bits"])) for p, x in json.load(open(f"{td}/ports.json"))["modules"][top]["ports"].items()}
            ins, outs = ([(p, n) for p, (d, n) in ports.items() if d == way and p != "K"] for way in ("input", "output"))
            if ports.get("K") != ("input", 1) or not outs or len(ins) + len(outs) + 1 != len(ports):
                return None, "simulation: it needs the clock K, inputs and outputs"
            wire = lambda side: ", ".join([".K(K)"] + [f".{p}(i_{p})" for p, _ in ins] + [f".{p}({side}_{p})" for p, _ in outs])  # noqa: E731
            new = " ".join(f"i_{p} = {{{(n + 31) // 32}{{$urandom(seed)}}}};" for p, n in ins)
            look = " ".join(f"for (k = 0; k < {n}; k = k + 1) if (a_{p}[k] !== 1'bx && a_{p}[k] !== 1'bz) begin seen = seen + 1; "
                            f"if (a_{p}[k] !== b_{p}[k]) begin if (!bad) first = t; bad = bad + 1; end end" for p, n in outs)
            open(f"{td}/tb.v", "w").write(
                "`timescale 1ns/1ps\nmodule side_by_side; reg K = 0; integer t, k, left = 0, seed = 96, seen = 0, bad = 0, first = -1;\n"
                + "".join(f"reg [{n - 1}:0] i_{p} = 0;\n" for p, n in ins) + "".join(f"wire [{n - 1}:0] a_{p}, b_{p};\n" for p, n in outs)
                + f"{top} a({wire('a')}); the_netlist b({wire('b')});\n"
                + f"initial begin #1; for (t = 0; t < {cycles}; t = t + 1) begin\n"
                + f"if (left == 0) begin {new} left = 1 + ($urandom(seed) % 200); end left = left - 1;\n#5 {look}\n#5 K = 1; #5 K = 0; end\n"
                + '$display("SEEN %0d BAD %0d FIRST %0d", seen, bad, first); $finish; end endmodule\n')
            for cmd in (["iverilog", "-g2012", "-s", "side_by_side", "-o", f"{td}/x", f"{td}/tb.v", src, f"{td}/gate.v"], ["vvp", "-n", f"{td}/x"]):
                p = subprocess.run(cmd, capture_output=True, text=True, timeout=limit)
                if p.returncode:
                    return None, f"simulation: {cmd[0]}: {(p.stderr or p.stdout).strip()[-200:]}"
        except (jointproof.Unfit, subprocess.TimeoutExpired, FileNotFoundError) as e:
            return None, f"simulation: {str(e)[-200:]}"
    m = re.search(r"SEEN (\d+) BAD (\d+) FIRST (-?\d+)", p.stdout)
    total = cycles * sum(n for _, n in outs)
    if not m or 2 * int(m[1]) < total:                   # an output that the source leaves undefined most of the time
        return None, f"simulation: too little was compared ({m[1] if m else 0} of {total} output values)"
    if m[2] != "0":
        return False, f"simulation side by side: an output differs from the source in cycle {m[3]} after power-up"
    return True, f"simulated side by side for {cycles} cycles, {m[1]} output values compared"


def prove_source_joint(src: str, top: str, net: str | None = None, limit: int = 1800) -> tuple:
    """The source proof through relations between the registers of both sides (flow/jointproof.py, #96), for designs where no pairing of registers closes the
    usual one: (True, how, run), (None, Reason "failed", run), or (False, Reason "different", run) if a simulation by another program, run first, shows a
    difference.  No proof is accepted without that simulation."""
    same, seen = simulate_source(src, top, net)
    if not same:
        return same, Reason("different" if same is False else "failed", f"joint proof: {seen}"), subprocess.CompletedProcess([], 1, "", "")
    import jointproof
    import srcrom
    models, load, cells = _source_load(src, top, net)
    none, why = subprocess.CompletedProcess([], 1, "", ""), "no comparison of the memories"
    with tempfile.TemporaryDirectory() as td:
        try:
            arrays = cells & {"C10LP_M9K_ROM", *srcrom.RAMS}
            jointproof._yosys(f"read_verilog {src}; hierarchy -top {top}; proc; write_json {td}/ports.json", limit)
            design = {"gold": jointproof.ports(json.load(open(f"{td}/ports.json"))["modules"][top]),
                      "gate": jointproof.ports(json.load(open(net or f"out/{top}.json"))["modules"][top])}
            for ld in (x for x, _ in srcrom.loads(models, src, top, net or f"out/{top}.json", td, limit, early=True)) if arrays else (load,):
                good, why = jointproof.prove(ld, limit, design)          # each pairing of the memories is a whole comparison: the first one proven is enough
                if good:
                    return True, f"{'memory contents compared, arrays cut out; ' if arrays else ''}joint proof, relations checked: {why}; {seen}", subprocess.CompletedProcess([], 0, why, "")
        except (srcrom.Unpaired, jointproof.Unfit, subprocess.TimeoutExpired) as e:
            why = str(e)
    return None, Reason("failed", f"joint proof: {why}"), none


def prove_source(src: str, top: str, net: str | None = None, limit: int = 60, cycles: int = 20):
    """Is Yosys's synthesized netlist (net, default out/TOP.json) equivalent to the Verilog source, read without synthesis?  prove()
    starts from that netlist, and so does Quartus's build in the cross-check, so neither sees what synthesis itself changes
    (Kepler, #108).  -> (answer, how or why, the last Yosys run):
      True   proven;
      False  different: an input sequence of at most `cycles` cycles from power-up shows it, or a long random simulation (#113), or the
             clocks differ, or Yosys can't read it;
      None   undecided, and why: "no proof in time" (a step ran into `limit`), or "proof attempted and failed": synthesis can drop the names
             that pair the registers, but a difference that shows later than the simulation got looks the same (Kepler, #113).
             Which of them refuse the design: source_refused().
    Source registers without a starting value count as 0, what the device gives them."""
    import eqproof
    import srcrom
    models, load, cells = _source_load(src, top, net)
    rom = bool(cells & {"C10LP_M9K_ROM", *srcrom.RAMS})

    def run(cmd, limit=limit, load=None):
        try:
            return eqproof.run(load or whole_load(), cmd, timeout=limit)
        except subprocess.TimeoutExpired:
            return subprocess.CompletedProcess([], None, "", f"stopped after {limit} s\n")
    whole_load = lambda: load  # noqa: E731               # `load` grows below (the register pairs)
    compare = 5 * limit                                  # for the two comparisons a certificate without a proof rests on
    two, joint, ten, miter = _methods(eqproof)
    if rom:
        # Kepler, #106 1a: contents compared exactly, the rest proven with the arrays cut out.  Contents that don't match: refused; a
        # proof tried and failed: refused, unless the whole designs are proven equal below
        answer, why, p = _source_roms(models, src, top, net or f"out/{top}.json", limit, run)
        if answer is not None:
            return answer, why, p
        for how, cmd in (two, joint, ten) if why.kind == "failed" else ():
            q = run(cmd)
            if q.returncode == 0:
                return True, how, q
        if why.kind == "failed":
            return None, why, p
    # Kepler, #106: what the note of a design with a ROM says that the general one doesn't
    known = "memory contents compared, addresses not proven in time; " if rom else ""
    simulated = 100_000                                  # cycles of the long simulation
    late = False                                         # did a step run out of time?
    for how, cmd in (two, joint):                        # the quick ones first; the searches below can take minutes on a large design
        p = run(cmd)
        late |= p.returncode is None
        if p.returncode == 0:
            return True, how, p
        if loose := re.search(r"^undriven: (.*)$", p.stderr or "", re.M):
            return False, Reason("undriven", f"it reads a signal that nothing drives ({loose[1][:200]})"), p
    def without_gone(quiet, ways):
        nonlocal late
        done, out = _removed(load, ways, limit, compare if quiet else limit, quiet)
        late |= out
        return done
    if done := without_gone(False, (joint, two)):
        return True, *done
    p = run("miter -equiv -flatten -make_outputs gold gate miter; hierarchy -top miter; async2sync; "
            f"sat -verify -tempinduct-baseonly -prove trigger 0 -set-init-zero -maxsteps {cycles} miter", compare)
    slow = p.returncode is None                          # no answer in time: only the pairing by simulation is tried after it
    if p.returncode:
        return False, Reason("different", "it differs from the source within the first cycles, or can't be compared"), p
    # a design that random inputs hold in its reset (SERV's board program, #96): what those registers are after many cycles of quiet inputs
    if done := without_gone(True, (joint, two)):
        return True, *done
    for how, cmd in () if slow else (ten, miter):
        p = run(cmd)
        late |= p.returncode is None
        if p.returncode == 0:
            return True, how, p
    # registers whose names synthesis dropped, paired by their values in a simulation; the proof has to confirm every pair
    try:
        pairs = eqproof.pairs_by_simulation(load, "K", timeout=limit)
    except (subprocess.SubprocessError, KeyError, StopIteration):
        pairs = []
    if pairs:
        for side, mod in enumerate(("gold", "gate")):
            load += f"cd {mod}; " + "".join(f"rename {p[side]} pair_{i}; " for i, p in enumerate(pairs)) + "cd ..; "
        for how, cmd in (two, joint, ten):
            p = run(cmd)
            late |= p.returncode is None
            if p.returncode == 0:
                return True, how.replace("registers paired by name", "registers paired by simulation"), p
    found, far = eqproof.late_difference(load, "K", simulated, timeout=compare)
    if found:
        return False, Reason("different", f"it differs from the source at {far} of a simulation with random inputs"), p
    seen = f"no difference in {far} of simulation" if found is False else far
    # Kepler, #113: out of time is a note only if something was compared: the first cycles, and the whole long simulation
    if (slow or late) and (slow or found is not False or far != f"{simulated} cycles"):
        return None, Reason("not compared", "the source could not be compared in time: " + (f"the first {cycles} cycles weren't searched in {compare} s; "
                                                                                             if slow else "") + seen), p
    return None, (Reason("timeout", f"no proof in time ({limit} s a step); " + known + seen) if late
                  else Reason("failed", "proof attempted and failed; " + seen)), p


def _removed(load: str, ways, limit: int, sim_limit: int, quiet: bool = False) -> tuple:
    """Registers that synthesis removed (a constant, or a copy of another): what each is, by a simulation, as further points to prove.
    ((how, run) of a proof with those points, or None; did a step run out of time?)"""
    import eqproof
    late = False
    with tempfile.TemporaryDirectory() as td:
        try:
            gone = eqproof.pairs_by_simulation(load, "K", removed=True, quiet=quiet, timeout=sim_limit)
            more = eqproof.with_hints(load, gone, os.path.join(td, "hints.json"), timeout=limit) if gone else ""
        except (subprocess.SubprocessError, KeyError, StopIteration):
            return None, late
        for how, cmd in ways if gone else ():
            try:
                p = eqproof.run(more, cmd, timeout=limit)
            except subprocess.TimeoutExpired:
                late = True
                continue
            if p.returncode == 0:
                n = sum(1 for _, b in gone if b)
                return (how + (f"; {n} registers that synthesis removed, proven constant, or equal to another or its inverse" if n else ""), p), late
    return None, late


def _source_roms(models: str, src: str, top: str, net: str, limit: int, run) -> tuple:
    """prove_source() of a netlist with ROM blocks, their arrays cut out of both sides (flow/srcrom.py): (True, how, run), (False, ..) if a
    block's contents are no source memory's, else (None, Reason "failed" or "timeout", run)."""
    import eqproof
    import srcrom
    none = subprocess.CompletedProcess([], 1, "", "")
    late, p, ways = False, none, 0
    with tempfile.TemporaryDirectory() as td:
        try:
            for load, last in srcrom.loads(models, src, top, net, td, limit):
                ways += 1
                two, joint, ten, miter = _methods(eqproof)
                for how, cmd in (two, joint):
                    p = run(cmd, load=load)
                    late |= p.returncode is None
                    if p.returncode == 0:
                        return True, f"memory contents compared, arrays cut out; {how}", p
                    if loose := re.search(r"^undriven: (.*)$", p.stderr or "", re.M):
                        return False, Reason("undriven", f"it reads a signal that nothing drives ({loose[1][:200]})"), p
                # SERV's register file in a RAM (#106): 7 of 302 points are open at depth 1, none at depth 3
                deep = ("equiv_make / equiv_induct, registers paired by name and the pairing proven, all at once, depth 4", eqproof.commands(4, joint=True))
                # then what those registers are after many cycles of quiet inputs, as in prove_source(): SERV's board program with its registers in a
                # RAM needs that and depth 4 (#96)
                for quiet in (False, True):
                    done, out = _removed(load, (joint, deep, two), limit, max(limit, 300) if quiet else limit, quiet)
                    late |= out
                    if done:
                        return True, f"memory contents compared, arrays cut out; {done[0]}", done[1]
                if not last:
                    continue
                for how, cmd in (ten, miter):
                    p = run(cmd, load=load)
                    late |= p.returncode is None
                    if p.returncode == 0:
                        return True, f"memory contents compared, arrays cut out; {how}", p
                try:
                    pairs = eqproof.pairs_by_simulation(load, "K", timeout=limit)
                except (subprocess.SubprocessError, KeyError, StopIteration):
                    pairs = []
                for side, mod in enumerate(("gold", "gate")) if pairs else ():
                    load += f"cd {mod}; " + "".join(f"rename {q[side]} pair_{i}; " for i, q in enumerate(pairs)) + "cd ..; "
                for how, cmd in (two, joint, ten) if pairs else ():
                    p = run(cmd, load=load)
                    late |= p.returncode is None
                    if p.returncode == 0:
                        return True, "memory contents compared, arrays cut out; " + how.replace("by name", "by simulation"), p
        except srcrom.Unpaired as e:
            return False, Reason("different", f"memory contents: {e}"), none
        except subprocess.TimeoutExpired:
            return False, Reason("not compared", f"memory contents: not read in {limit} s"), none
    if not ways:
        return False, Reason("different", "memory contents: two blocks for one memory of the source"), none
    return None, (Reason("timeout", f"no proof in time ({limit} s a step), memory contents equal") if late
                  else Reason("failed", "proof attempted and failed, memory contents equal")), p


def _registers(top: str) -> int:
    """the synthesized netlist's registers (no netlist: 0)"""
    return 0 if not os.path.exists(f"out/{top}.json") else sum(c["type"] == "dffeas" for c in json.load(open(f"out/{top}.json"))["modules"][top]["cells"].values())


def prove_source_patiently(src: str, top: str, limit: int = 60, prove=prove_source):
    """prove_source(), repeated once with ten times the limit if it ran out of time, so that a busy machine doesn't decide (#113)"""
    joint = os.environ.get("C10LP_JOINT") == "1"
    if joint and _registers(top) > 300:                                  # the usual proof tries for over an hour on PicoRV32 (448) before it gives up
        print("source proof: a large design, the joint proof first (C10LP_JOINT=1)", flush=True)
        more = prove_source_joint(src, top)
        if more[0] is not None:                          # proven, or a simulation shows a difference
            return more
        print(more[1], flush=True)
        joint = False
    first = prove(src, top, limit=limit)
    if first[0] is None and joint:        # #96, off by default: in development
        print("source proof by pairs of registers didn't close: joint proof (C10LP_JOINT=1)", flush=True)
        more = prove_source_joint(src, top)
        if more[0] is not None:                          # proven, or a simulation shows a difference
            return more
        print(more[1], flush=True)
    if first[0] is not None or getattr(first[1], "kind", None) not in ("timeout", "not compared"):
        return first
    print(f"source proof out of time ({limit} s a step): once more with {10 * limit} s a step", flush=True)
    return prove(src, top, limit=10 * limit)


def source_refused(answer, _why: str = "") -> bool:
    """Is the design refused on prove_source()'s answer?  Everything but a proof: different, tried and failed (it may hide a late
    difference), and out of time too (#113): the verdict must not depend on how fast or busy the machine is."""
    return answer is not True


def main() -> int:
    a = sys.argv[1:]
    if len(a) < 2:
        raise SystemExit(__doc__)
    v, top = a[0], a[1]
    os.chdir(HERE)
    rbf = open(a[2] if len(a) > 2 and not a[2].startswith("--") else os.path.join(OUT, f"ypnr_{top}.rbf"), "rb").read()
    hdr = re.search(r"module\s+" + re.escape(top) + r"\s*\((.*?)\);", open(v).read(), re.S)
    ports = tuple(re.findall(r"\b([A-Z])\b(?=\s*[,)]|\s*$)", hdr.group(1) + ")")) if hdr else ("K", "A", "B", "C", "D", "Q")
    src, problems, n = decompile(rbf, ports, reg_names_yosys(top) if "--no-hints" not in a else None,
                                 a[a.index("--decoded") + 1] if "--decoded" in a else None)
    path = os.path.join(OUT, f"decoded_{top}.v")
    open(path, "w").write(src)
    print(f"{top}: {n} LEs decompiled -> {path}" + (f"; {len(problems)} problems" if problems else ""))
    for p in problems[:8]:
        print("  ", p)
    ok, how, p = prove(top, path)
    print(f"EQUIVALENT (Yosys: {how})" if ok else "NOT PROVEN EQUIVALENT")
    if not ok:
        print("\n".join((p.stdout + p.stderr).strip().splitlines()[-8:]))
    sok, show, sp = prove_source_patiently(v, top)
    if sok is False:
        print("\n".join((sp.stdout + sp.stderr).strip().splitlines()[-4:]))
        print(f"NOT PROVEN: the synthesized netlist: {show} (a register that an asynchronous control sets needs a starting value of 1)")
        return 1
    if source_refused(sok, show):
        print(f"NOT PROVEN: the synthesized netlist against the source: {show}")
        return 1
    print(f"SOURCE EQUIVALENT to the synthesized netlist (Yosys: {show})")
    # problems (an untraced source became 1'b1) make the proof meaningless: not proven (review T3)
    if problems:
        print(f"NOT PROVEN: {len(problems)} decompile problems")
        return 1
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
