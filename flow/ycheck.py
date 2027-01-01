#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Cross-check a ypnr.py build against Quartus: build the same netlist (template yblink) with our placement and our
routing forced (RCF), report RCF errors (illegal hops) and honoured branches, and diff the two bitstreams.

Quartus is only the check here; the file we load is ypnr.py's.  Writes out/quartus_yblink_forced.rbf.

  ycheck.py NETLIST.json TOP [--timing] [--fresh]   (--timing: setup/hold slack at 48 MHz, every corner;
                                                     --fresh: a template from ypnr's current output, not yblink)
"""
from __future__ import annotations

import json
import os
import re
import shutil
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # the repo root
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping", "hwtests")]
import explain as E  # noqa: E402
import rcfforce as F  # noqa: E402
import tpatch  # noqa: E402
import xdev  # noqa: E402
import ynet  # noqa: E402

OUT = os.path.join(HERE, "out")


STA = """project_open fuzz
create_timing_netlist
create_clock -name K -period 20.833 [get_ports {K}]
update_timing_netlist
foreach_in_collection op [get_available_operating_conditions] {
  set_operating_conditions $op
  update_timing_netlist
  set s [lindex [report_timing -setup -npaths 1 -panel_name s] 1]
  set h [lindex [report_timing -hold -npaths 1 -panel_name h] 1]
  puts "CORNER [get_operating_conditions_info $op -display_name] setup $s hold $h"
}
"""


# Quartus would move a register that only drives Q into the I/O block's output register (and one fed only by a pin into
# its input register), which our flow keeps in the LE: forbidden in the check build (random designs rd102 / rd107 /
# rd113: r[0] -> Q only, the clock branch to r_le0 missing in Quartus's build)
# and a clock with few loads would not be promoted to a global clock (rd102: one register left after Yosys's
# optimisation, Quartus routed K over R24 / C16 / C4 into the LAB's slot 1), while our flow always uses the global one
CHECK_QSF = ('set_instance_assignment -name GLOBAL_SIGNAL "GLOBAL CLOCK" -to K\n'
             # issue #38: Quartus promoted a high-fan-out async clear to a global network, overriding the routing the
             # check forces (26 "false certificates", each bit-identical with this off); our flow never uses globals
             # for register controls
             "set_global_assignment -name AUTO_GLOBAL_REGISTER_CONTROLS OFF\n"
             "set_instance_assignment -name FAST_OUTPUT_REGISTER OFF -to Q\n"
             + "".join(f"set_instance_assignment -name FAST_INPUT_REGISTER OFF -to {p}\n" for p in "ABCD"))



RCF_MODE_BIT = (47, 197, 4)


RCF_MODE_WEIGHT = 32   # the RCF-mode bit's weight in the header sum (#70: ours - Quartus's = +32 in 31 / 31 pairs)
WHOLE_OK = "whole file: identical to Quartus's except the RCF-mode bit and the checksums it changes"


def whole_file(mine: bytes, q: bytes) -> list[str]:
    """Every byte of the two files compared (issue #9: the comparison skipped the header, frame 0, the CRC bytes and a
    length difference).  Quartus's file is brought to ours' RCF-mode bit, its frame CRCs recomputed, the header's
    header sum shifted by the RCF-mode bit's weight only (#70: no longer forgiven), and its header CRC recomputed;
    then the files must be byte-identical.  Returns the problems (empty: identical but for the RCF-mode bit's consequences)."""
    import lutpatch
    import rbfgeom
    if len(mine) != len(q):
        return [f"length {len(mine)}, Quartus's {len(q)}"]
    g = rbfgeom.infer(q)
    adj = bytearray(q)
    f, by, b = RCF_MODE_BIT
    o = g.preamble + f * g.frame + by
    adj[o] = (adj[o] & ~(1 << b)) | (mine[o] & (1 << b))
    lutpatch.patch_crc(adj, g)
    # #70 (Kepler): the header sum is no longer forgiven.  Only the RCF-mode bit's own effect is applied to Quartus's
    # sum: RCF_MODE_WEIGHT, measured as ours - Quartus's = +32 in 31 of 31 cross-check pairs (out/hdrpairs70.json and
    # pins, 2026-12-20), with carries; then all 32 sum bits must be equal (before, every bit-0 difference was copied over)
    qset, mset = q[o] >> b & 1, mine[o] >> b & 1          # (q: Quartus's own bit, before adj took ours above)
    want = (lutpatch.header_sum(q) + RCF_MODE_WEIGHT * (int(mset) - int(qset))) % (1 << 32)
    for i in range(32):
        adj[lutpatch.HDR_SUM + i] = (adj[lutpatch.HDR_SUM + i] & 0xFE) | (want >> i & 1)
    adj[lutpatch.HDR_CRC:lutpatch.HDR_CRC + 2] = rbfgeom.crc16(bytes(adj[33:lutpatch.HDR_CRC]), 0xFFFF).to_bytes(2, "little")
    bad = [i for i in range(len(mine)) if mine[i] != adj[i]]

    def where(i):
        if i < g.preamble:
            return "header"
        fr, p = divmod(i - g.preamble, g.frame)
        return f"frame {fr} byte {p}" + (" (CRC)" if p >= g.frame - 2 else "")
    return [f"{len(bad)} bytes differ beyond the RCF-mode bit, e.g. " + ", ".join(f"0x{i:05X} {where(i)}" for i in bad[:6])] if bad else []


def only_rcf_bit(out: str) -> bool:
    """ycheck's output says the core is identical but for Quartus's RCF-mode bit: no core bit differing, or exactly one,
    (47, 197, 4), set in ours and not in Quartus's (external review T6: "core bits differing 1" alone didn't say which),
    and the whole file compares equal apart from that bit's checksums (issue #9)."""
    import re as _re
    if WHOLE_OK not in out:
        return False
    d = _re.search(r"core bits differing (\d+)", out)
    if not d:
        return False
    if d[1] == "0":
        return True
    m = _re.search(r"ours 1: (\[.*?\]) \| Quartus 1: (\[.*?\])", out)
    return d[1] == "1" and bool(m) and m[1] == str([RCF_MODE_BIT]) and m[2] == "[]"

def fresh_template(top: str):
    """The --fresh template's name (by a hash of netlist, placement and settings: the oracle caches its Quartus
    project by template name) and its extra settings.  Also used by the board tests' gate."""
    import hashlib
    mif = os.path.join(OUT, f"ypnr_{top}.mif")               # M8: a ROM's contents
    h = hashlib.sha1((open(os.path.join(OUT, f"ypnr_{top}.v")).read()
                      + open(os.path.join(OUT, f"ypnr_{top}_locs.qsf")).read() + CHECK_QSF
                      + (open(mif).read() if os.path.exists(mif) else "")).encode()).hexdigest()[:8]
    return f"ycheck_{top}_{h}", CHECK_QSF


def timing(work: str):
    """Setup and hold slack of the 48 MHz clock K at every operating corner (Quartus's forced build = our placement
    and routing).  Prints one line per corner; all slacks must be positive."""
    import subprocess
    open(os.path.join(work, "_sta.tcl"), "w").write(STA)
    r = subprocess.run([xdev.tool("quartus_sta"), "-t", "_sta.tcl"], cwd=work, capture_output=True, text=True,
                       timeout=600)
    lines = [ln for ln in r.stdout.splitlines() if "CORNER" in ln]
    for ln in lines:
        print(" ", ln.split("CORNER ", 1)[1])
    ok = bool(lines) and all(float(ln.split("setup ")[1].split()[0]) > 0 and float(ln.split("hold ")[1]) > 0
                             for ln in lines)
    print("timing:", "PASS" if ok else f"FAIL {(r.stdout + r.stderr)[-300:] if not lines else ''}")


def main() -> int:
    path, top = sys.argv[1], sys.argv[2]
    luts, regs, _ports, _dirs = ynet.read(path, top)
    design, _ = ynet.pack(luts, regs, carry=os.environ.get("C10LP_CARRY", "1") != "0", ports=_ports,   # F1 (#98)
                          blocks=ynet.block_reads(path, top))
    # Quartus names a register-output net by the register's name
    qname = {d["q"]: f"r_{i}" for i, d in design.items() if d["registered"]}
    ours = re.sub(r"signal_name = (\S+) \{", lambda m: f"signal_name = {qname.get(m.group(1), m.group(1))} {{",
                  open(os.path.join(OUT, f"ypnr_{top}.rcf")).read())
    tpl = "yblink"
    if "--fresh" in sys.argv:
        # a template from ypnr's current output (netlist, placement), e.g. after --labs: templates/ycheck_TOP_HASH
        # named by a hash of netlist and placement: the oracle caches its Quartus project by template name, so a
        # reused name would check against an older placement
        import hashlib
        tpl, extra = fresh_template(top)
        if os.environ.get("C10LP_YCHECK_QSF"):
            # extra Quartus settings for the check, ";"-separated (issue #38: AUTO_GLOBAL_REGISTER_CONTROLS OFF)
            extra += "".join(f"{ln.strip()}\n" for ln in os.environ["C10LP_YCHECK_QSF"].split(";") if ln.strip())
            tpl += "_q" + __import__("hashlib").sha256(os.environ["C10LP_YCHECK_QSF"].encode()).hexdigest()[:6]
        d = os.path.join(HERE, "templates", tpl)
        os.makedirs(d, exist_ok=True)
        open(os.path.join(d, "top.v"), "w").write(
            f"// ypnr.py output for {top} (ycheck --fresh): our packed netlist, placement in locs.qsf.\n"
            + open(os.path.join(OUT, f"ypnr_{top}.v")).read())
        shutil.copy(os.path.join(OUT, f"ypnr_{top}_locs.qsf"), os.path.join(d, "locs.qsf"))
        if os.path.exists(os.path.join(OUT, f"ypnr_{top}.mif")):
            shutil.copy(os.path.join(OUT, f"ypnr_{top}.mif"), os.path.join(d, "rom.mif"))
        open(os.path.join(d, "extra.qsf"), "w").write(open(os.path.join(HERE, "templates", "yblink", "extra.qsf")).read()
                                                     + extra)
    pr = F.Project(tpatch.job(tpl, [m for _, m in xdev.tpl_luts(tpl)]), E.ROOT)
    keep = [m.group(0) for m in re.finditer(r"signal_name = (\S+) \{(.*?)\n\}", pr.base_rcf, re.S)
            if m.group(1) in ("K", "K~input", "Q~output")]
    full = pr.base_rcf[:pr.base_rcf.index("signal_name")] + ours + "\n".join(keep) + "\n"
    open(pr.work + "/fuzz.rcf", "w").write(full)
    pr._qsf(True)
    # no earlier run's output may stand in for this one (issue #9: pr.rbf() converts whatever SOF is there)
    for old in ("output_files/fuzz.sof", "current.rbf"):
        if os.path.exists(os.path.join(pr.work, old)):
            os.remove(os.path.join(pr.work, old))
    try:
        rc, out = F.run(pr.work, tool="quartus_fit")
        errs = re.findall(r"Error on line number (\d+) in Routing Constraints File", out)
        if rc:
            print(f"FAIL: quartus_fit exit code {rc}: {out.strip().splitlines()[-1][:200] if out.strip() else ''}")
            return 2
        rca, outa = F.run(pr.work, tool="quartus_asm")
        if rca:
            print(f"FAIL: quartus_asm exit code {rca}: {outa.strip().splitlines()[-1][:200] if outa.strip() else ''}")
            return 2
        q = pr.rbf()
        if "--timing" in sys.argv:
            timing(pr.work)
        rcb, outb = F.run(pr.work, "--back_annotate=routing")
        if rcb:
            print(f"FAIL: back-annotation exit code {rcb}: {outb.strip().splitlines()[-1][:200] if outb.strip() else ''}")
            return 2
        got = open(pr.work + "/fuzz.rcf").read()
        if "--save-got" in sys.argv:                    # Quartus's back-annotated routing, for diagnosis (not committed)
            open(sys.argv[sys.argv.index("--save-got") + 1], "w").write(got)
    finally:
        pr._qsf(False)
        shutil.copy(pr.work + "/base.rcf", pr.work + "/fuzz.rcf")
    L = full.splitlines()
    # Quartus's back-annotation leaves out the IO_DATAIN node of some pads (X3Y0's): compare without it
    strip = lambda p: tuple(nd for nd in p if not nd.startswith("IO_DATAIN"))
    want = {(s, strip(p), d[0]) for s, bl in F.branches(full).items() for p, d in bl}
    have = {(s, strip(p), d[0]) for s, bl in F.branches(got).items() for p, d in bl}
    print(f"fit rc {rc}; RCF errors {len(errs)} {[L[int(e) - 1].strip() for e in errs[:3]]}; "
          f"branches honoured {len(want & have)} / {len(want)}")
    # refused hops as node pairs (the resource on the error line, and the one before it in its branch or the branch
    # point it starts from), for hopfix.json "refused" (mapping/designcheck.py learns them)
    ref = []
    res = re.compile(r"^\t(?:label = Label_\S+, )?(\w+:X\d+Y\d+S\d+I\d+);")
    for e in errs:
        i = int(e) - 1
        m0 = res.match(L[i]) if i < len(L) else None
        if not m0:
            continue
        j = i - 1
        while j >= 0 and not L[j].startswith("signal_name"):
            mp = res.match(L[j])
            bp = re.match(r"^\tbranch_point = Label_(\S+);", L[j])
            if mp or bp:
                ref.append([F.node_name((mp or bp).group(1)), F.node_name(m0.group(1))])
                break
            if L[j].strip() == "":
                break
            j -= 1
    json.dump(ref, open(os.path.join(OUT, f"ycheck_{top}_refused.json"), "w"))
    # every branch Quartus didn't follow, in full (#89, Kepler: a branch of certified PIPs only would be a false-certificate
    # risk; the printout below shows six): [signal, our path, sink]
    json.dump([[w[0], list(w[1]), w[2]] for w in sorted(want - have)], open(os.path.join(OUT, f"ycheck_{top}_unhonoured.json"), "w"))
    if ref:
        print("  refused hops:", ref)
    for w in sorted(want - have)[:6]:
        alt = [h for h in have if h[0] == w[0] and h[2] == w[2]]
        print(f"  not honoured: {w[0]} -> {w[2]}: ours {' '.join(w[1])}; Quartus {' '.join(alt[0][1]) if alt else '(none)'}")
    open(os.path.join(OUT, "quartus_yblink_forced.rbf"), "wb").write(q)
    # per design too (2026-12-26, #85's baseline): parallel builds overwrote the shared file between one design's
    # cross-check and its gate, a false STOP; design.py's gate reads this one (lib/gate.py xcheck_ref(top=...))
    open(os.path.join(OUT, f"quartus_{top}_forced.rbf"), "wb").write(q)
    mine = open(os.path.join(OUT, f"ypnr_{top}.rbf"), "rb").read()
    d = sorted(E.core_diff(mine, q))
    on = lambda b, c: b[32 + c[0] * 255 + c[1]] >> c[2] & 1  # noqa: E731
    print(f"core bits differing {len(d)} | ours 1: {[c for c in d if on(mine, c)][:15]} "
          f"| Quartus 1: {[c for c in d if on(q, c)][:15]}  ((47,197,4) is the RCF-mode bit)")
    print("periphery bytes differing:", sum(1 for i in range(32 + 255, 32 + 37 * 255) if mine[i] != q[i]))
    wf = whole_file(mine, q)
    print(WHOLE_OK if not wf else "whole file: NOT identical: " + "; ".join(wf))
    return 0


if __name__ == "__main__":
    sys.exit(main())
