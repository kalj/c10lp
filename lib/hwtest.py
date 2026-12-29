#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Guided first hardware test on the MKR Vidor 4000 (10CL016).

Loads the low-drive test bitstreams one by one into the FPGA's SRAM over JTAG
(openFPGALoader through the SAMD21's USB-Blaster emulator, never into flash:
a power cycle restores the Arduino image), asks you what D5 reads for each
D1/D2 combination, and logs every answer to out/hwtest_<time>.jsonl.

Wiring: meter (or LED + 330 ohm) from D5 to GND; a jumper from D1 and/or D2
to GND when asked.  D1..D4 have weak pull-ups, so "open" means 1.

  python3 hwtest.py             run the first test (single LUT, D1/D2)
  python3 hwtest.py tree        5-LUT designs patched by multipatch.py (D1..D4)
  python3 hwtest.py --check     only the preflight checks (board, cable, files)
  python3 hwtest.py --dry-run   walk through without touching hardware
  python3 hwtest.py --auto [first|tree|all]
                                no jumpers, no meter: the SAMD21 runs
                                sketch/VidorTestBench (USB-Blaster + serial test
                                bench), drives D1..D4 and reads D5 itself
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import select
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # the repo root
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping", "hwtests")]
import rbfgeom  # noqa: E402

OUT = os.path.join(HERE, "out")
IDCODE = 0x020F20DD          # 10CL016
SIZE = 510_856
AND = lambda d1, d2, d3, d4: d1 & d2  # noqa: E731  mask 8888 = dataa AND datab
ZERO = lambda *d: 0                   # noqa: E731
ATLEAST2 = lambda *d: int(sum(d) >= 2)  # noqa: E731
PARITY = lambda d1, d2, d3, d4: d1 ^ d2 ^ d3 ^ d4  # noqa: E731

# (file, function D5 should follow, what a pass/fail tells us)
TESTS = {
    "quartus8888": ("lo_quartus_8888.rbf", AND,
                    "Quartus's own build: cable, loading and pin wiring work"),
    "quartus0000": ("lo_quartus_0000.rbf", ZERO,
                    "control: D5 held low proves the FPGA really is configured"),
    "x8888": ("lo_x8888.rbf", AND,
              "patched LUT with the header checksum left stale"),
    "x8888_far": ("lo_x8888_X30Y20N12.rbf", AND,
                  "patched by the position model at X30Y20N12, stale header"),
    "x8888_hdr": ("lo_x8888_hdr.rbf", AND,
                  "patched LUT with the header checksum fixed"),
    "tree_atleast2": ("lo_tree_atleast2.rbf", ATLEAST2,
                      "5 patched LUTs: D5 high when at least two of D1..D4 are open"),
    "tree_parity": ("lo_tree_parity.rbf", PARITY,
                    "5 patched LUTs: D5 high when an odd number of D1..D4 are open"),
}
TREE = ["quartus8888", "tree_atleast2", "tree_parity"]
# D1, D2 with D3/D4 open; and all 16 D1..D4 combinations in Gray-code order
# (one jumper moves per step).
COMBOS2 = [(1, 1, 1, 1), (0, 1, 1, 1), (1, 0, 1, 1), (0, 0, 1, 1)]
COMBOS4 = [tuple(1 - ((g ^ g >> 1) >> k & 1) for k in range(4)) for g in range(16)]
WORD = {1: "open", 0: "GND "}


def run(cmd: list[str], dry: bool) -> tuple[int, str]:
    if dry:
        print(f"  (dry run) {' '.join(cmd)}")
        return 0, f"idcode 0x{IDCODE:08x}"
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    except FileNotFoundError:
        return 127, f"{cmd[0]} not installed"
    except subprocess.TimeoutExpired:
        return 124, "timed out"
    return r.returncode, r.stdout + r.stderr


def check_file(path: str) -> str | None:
    if not os.path.exists(path):
        return "missing"
    b = open(path, "rb").read()
    if len(b) != SIZE:
        return f"size {len(b)}, expected {SIZE}"
    g = rbfgeom.infer(b)
    if g.frame != 255 or g.crc_frames != list(range(37, 2003)):
        return f"frame CRCs invalid ({len(g.crc_frames)} of 1966 good)"
    return None


def preflight(dry: bool, need: list[str]) -> bool:
    ok = True
    print("== Preflight")
    bad = {k: check_file(os.path.join(OUT, TESTS[k][0])) for k in need}
    for k, err in bad.items():
        f = TESTS[k][0]
        sha = "" if err else hashlib.sha256(open(os.path.join(OUT, f), "rb").read()).hexdigest()[:12]
        print(f"  {f:28s} {'ERROR: ' + err if err else 'ok, sha256 ' + sha}")
        ok &= err is None
    rc, txt = run(["lsusb", "-d", "09fb:6001"], dry)
    if rc:
        print("  USB-Blaster 09fb:6001 not on USB. Upload the USBBlaster example sketch "
              "(README, 'Loading bitstreams', Route A) and replug.")
        return False
    print("  USB-Blaster emulator on USB: ok")
    rc, txt = run(["openFPGALoader", "-c", "usb-blaster", "--detect"], dry)
    low = txt.lower()
    if rc or f"{IDCODE:x}" not in low:
        print(f"  openFPGALoader --detect did not report IDCODE 0x{IDCODE:08X} (exit {rc}):")
        print("    " + "\n    ".join(txt.strip().splitlines()[-6:]))
        return False
    print(f"  JTAG sees IDCODE 0x{IDCODE:08X} (10CL016): ok")
    return ok


class Bench:
    """sketch/VidorTestBench over the board's USB serial port (stdlib only)."""

    def __init__(self, port: str):
        import termios
        import tty
        self.fd = os.open(port, os.O_RDWR | os.O_NOCTTY)
        tty.setraw(self.fd)
        attr = termios.tcgetattr(self.fd)
        attr[4] = attr[5] = termios.B115200
        termios.tcsetattr(self.fd, termios.TCSANOW, attr)
        termios.tcflush(self.fd, termios.TCIOFLUSH)
        self.buf = b""
        if not self.cmd("?").startswith("vidor-testbench"):
            raise SystemExit(f"{port}: no VidorTestBench sketch answering (upload it first)")

    def cmd(self, c: str, timeout: float = 2.0) -> str:
        os.write(self.fd, (c + "\n").encode())
        end = time.time() + timeout
        while b"\n" not in self.buf:
            r, _, _ = select.select([self.fd], [], [], max(0.0, end - time.time()))
            if not r:
                raise SystemExit(f"test bench did not answer {c!r}")
            self.buf += os.read(self.fd, 256)
        line, self.buf = self.buf.split(b"\n", 1)
        return line.decode(errors="replace").strip()

    def read(self, ds) -> tuple[str, str]:
        """Drive D1..D4 = ds, return (D5 'h'/'l', D1..D4 as seen on the pins)."""
        if self.cmd("S " + "".join(map(str, ds))) != "ok":
            raise SystemExit("test bench refused S")
        time.sleep(0.005)
        r = self.cmd("R")                     # "D5=1 D1..4=1011"
        return ("h" if r[3] == "1" else "l"), r.split("=")[2]


BENCH: Bench | None = None


def ask(prompt: str, dry: bool, script: list[str]) -> str:
    while True:
        if dry:
            a = script.pop(0) if script else "h"
            print(f"{prompt}{a}")
        else:
            a = input(prompt).strip().lower()
        if a in ("h", "l", "m", "s", "q"):
            return a
        print("    answer h (high, ~3.3 V / LED on), l (low, ~0 V / LED off), "
              "m (in between), s (skip), q (quit)")


def one_test(key: str, dry: bool, log, script: list[str]) -> str:
    f, fn, what = TESTS[key]
    print(f"\n== {f}: {what}")
    if BENCH:
        BENCH.cmd("I")                        # D1..D4 back to inputs while loading
    t0 = time.time()
    rc, txt = run(["openFPGALoader", "-c", "usb-blaster", os.path.join(OUT, f)], dry)
    rec = dict(test=key, file=f, load_rc=rc, load_s=round(time.time() - t0, 1),
               load_tail=txt.strip().splitlines()[-3:], readings=[])
    if rc:
        print(f"  load FAILED (exit {rc}):\n    " + "\n    ".join(rec["load_tail"]))
        rec["result"] = "load-failed"
        log.write(json.dumps(rec) + "\n")
        return "fail"
    print(f"  loaded in {rec['load_s']} s. "
          + ("Test bench drives D1..D4 and reads D5." if BENCH else
             "For each line set the jumpers, then type what D5 reads."))
    if BENCH:
        BENCH.cmd("A")
    verdict = "pass"
    four = key.startswith("tree") or BENCH is not None
    for ds in (COMBOS4 if four else COMBOS2):
        want = "h" if fn(*ds) else "l"
        shown = ds if four else ds[:2]
        lab = "  ".join(f"D{i + 1} {d if BENCH else WORD[d]}" for i, d in enumerate(shown))
        if BENCH:
            a, seen = BENCH.read(ds)
            if seen != "".join(map(str, ds)):
                # Something else is driving an input pin: stop driving at once.
                BENCH.cmd("I")
                print(f"  {lab}  -> D1..D4 read back {seen}: another driver on the header! "
                      "Disarmed; check the board before going on.")
                rec["result"] = "contention"
                log.write(json.dumps(rec) + "\n")
                return "quit"
            print(f"  {lab}  -> D5 {a}{'' if a == want else '   (expected ' + want + ')'}")
        else:
            a = ask(f"  {lab}  -> D5 [h/l/m/s/q]? ", dry, script)
        if a == "q":
            rec["result"] = "quit"
            log.write(json.dumps(rec) + "\n")
            return "quit"
        rec["readings"].append(dict(d=list(ds), want=want, got=a))
        if a == "m":
            print("  !! An in-between voltage can mean two drivers on D5. Unplug USB now and "
                  "check the wiring before going on.")
            verdict = "fail"
        elif a != "s" and a != want:
            verdict = "fail"
    if all(r["got"] == "s" for r in rec["readings"]):
        verdict = "skipped"
    if BENCH:
        BENCH.cmd("I")
    rec["result"] = verdict
    log.write(json.dumps(rec) + "\n")
    log.flush()
    print(f"  -> {verdict.upper()}")
    return verdict


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("group", nargs="?", default="first", choices=["first", "tree", "all"])
    ap.add_argument("--check", action="store_true", help="preflight only")
    ap.add_argument("--dry-run", action="store_true", help="no hardware; fake answers")
    ap.add_argument("--answers", default="", help="dry run: answers, e.g. hlll,llll,...")
    ap.add_argument("--auto", action="store_true",
                    help="use the VidorTestBench sketch instead of jumpers and a meter")
    ap.add_argument("--port", default="/dev/ttyACM0", help="test bench serial port")
    a = ap.parse_args()
    global BENCH
    if a.auto and not a.dry_run:
        BENCH = Bench(a.port)
        BENCH.cmd("I")
    script = list(a.answers.replace(",", ""))

    need = (TREE if a.group == "tree" else list(TESTS) if a.group == "all"
            else [k for k in TESTS if k not in TREE[1:]])
    if not preflight(a.dry_run, need):
        print("\nPreflight failed; nothing was loaded.")
        return 1
    if a.check:
        return 0
    print("\nNote: an unconfigured FPGA leaves D5 floating with a weak pull-up, which a meter\n"
          "also reads as high. That is why every file is checked with D1/D2 grounded too, and\n"
          "why the all-zero control must read low.")
    path = os.path.join(OUT, time.strftime("hwtest_%Y%m%d_%H%M%S.jsonl"))
    res = {}
    with open(path, "w") as log:
        if a.group in ("tree", "all"):
            for k in (TREE if a.group == "tree" else list(TESTS)):
                res[k] = one_test(k, a.dry_run, log, script)
                if res[k] != "pass" and k == "quartus8888" or res[k] == "quit":
                    break
            return summary(res, path)
        order = ["quartus8888", "quartus0000", "x8888"]
        for k in order:
            res[k] = one_test(k, a.dry_run, log, script)
            if res[k] == "quit":
                break
            if k in ("quartus8888", "quartus0000") and res[k] != "pass":
                print("\nThe Quartus-built files must pass before patched files mean anything. "
                      "Stopping here; see the README troubleshooting notes.")
                break
        else:
            nxt = "x8888_far" if res["x8888"] == "pass" else "x8888_hdr"
            if res["x8888"] != "quit":
                res[nxt] = one_test(nxt, a.dry_run, log, script)
    return summary(res, path)


def summary(res: dict, path: str) -> int:
    print("\n== Summary")
    for k, v in res.items():
        print(f"  {TESTS[k][0]:28s} {v.upper()}")
    concl = []
    if res.get("x8888") == "pass":
        concl.append("The chip accepts a hand-patched LUT and does NOT check the header sum.")
    if res.get("x8888") == "fail" and res.get("x8888_hdr") == "pass":
        concl.append("The chip checks the header sum; patched files need --fix-header.")
    if res.get("x8888") == "fail" and res.get("x8888_hdr") == "fail":
        concl.append("Patched files fail even with the header fixed: compare the two loads' "
                     "openFPGALoader output in the log.")
    if res.get("x8888_far") == "pass":
        concl.append("The lutpos.py position model works on silicon.")
    if res.get("tree_atleast2") == "pass" and res.get("tree_parity") == "pass":
        concl.append("multipatch.py works on silicon: 5 LUTs across the die rewritten at once, "
                     "for mask combinations Quartus never compiled.")
    for c in concl:
        print("  " + c)
    print(f"  Log: {path}")
    print("  Power-cycle the board (or double-tap reset) to get the Arduino image back.")
    return 0 if all(v == "pass" for v in res.values()) else 2


if __name__ == "__main__":
    sys.exit(main())


def c6_check(top: str) -> list:
    """Goal C's C6 (silicon, never cross-checked): instead of the Quartus gate, the file must be strict-certified by
    construction, decode with no unexplained cell, decompile to a netlist proven equivalent to the design, and keep
    its periphery identical to the same design's earlier Quartus-cross-checked build (out/c6ref/, saved 2026-12-09).
    User's OK for C6 2026-12-09 (an exception to board rule 2, for these files only)."""
    import subprocess as _sp
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    errs = []
    # #102 (Kepler, 29 Dec, point 3): a file built with the rim rule off (an evidence run) is safe only through its
    # same-run Quartus comparison; it never loads on its certificate alone
    sp_ = os.path.join(here, "out", f"ypnr_{top}.settings.json")
    built_off = os.path.exists(sp_) and (json.load(open(sp_)).get("settings") or {}).get("C10LP_RIM_RULE") == "0"
    if os.environ.get("C10LP_RIM_RULE") == "0" or built_off:
        return ["an evidence run (C10LP_RIM_RULE=0): not loadable without a same-run Quartus comparison"]
    r = _sp.run([sys.executable, "flow/certify.py", "--strict", top], cwd=here, capture_output=True, text=True)
    if "certified by construction" not in r.stdout:
        errs.append("not strict-certified")
    r = _sp.run([sys.executable, "flow/sdecode.py", f"out/ypnr_{top}.rbf"], cwd=here, capture_output=True, text=True)
    if "unknown" in r.stdout or not r.stdout.strip():
        errs.append(f"decode: {r.stdout.strip()[:120]}")
    r = _sp.run([sys.executable, "flow/snetlist.py", f"examples/{top}.v", top], cwd=here, capture_output=True, text=True)
    if "EQUIVALENT (" not in r.stdout:
        errs.append("decompiled netlist not proven equivalent")
    ref = os.path.join(here, "out", "c6ref", f"ypnr_{top}.rbf")
    if not os.path.exists(ref):
        errs.append("no periphery reference")
    else:
        import explain as _E
        n = _E.periph_diff(open(ref, "rb").read(), open(os.path.join(here, "out", f"ypnr_{top}.rbf"), "rb").read())
        if n:
            errs.append(f"periphery differs from the cross-checked build in {n} bits")
    return errs
