#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""flow/design.py: a second build with the same top name in the same checkout stops before it touches a file of the first one; another
name isn't held up, and the name is free again when the first build ends, killed or not."""
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(HERE)
HOLD = ("import sys, time; sys.path[:0] = ['flow', 'lib']; import design; f = design.alone(sys.argv[1]); print('held', flush=True); time.sleep(60)")
ok, top = True, f"tlock{os.getpid()}"
rbf = os.path.join("out", f"ypnr_{top}.rbf")


def check(what, good, info=""):
    global ok
    ok &= bool(good)
    print(f"{'ok:  ' if good else 'FAIL:'} {what}{'' if good else f' ({info})'}")


def build(name):
    with tempfile.TemporaryDirectory() as td:
        f = os.path.join(td, "t.v")
        open(f, "w").write("not verilog")                # stops at Yosys, if it gets that far
        p = subprocess.run([sys.executable, "flow/design.py", f, name, "--strict"], capture_output=True, text=True)
        return p.returncode, p.stdout + p.stderr


first = subprocess.Popen([sys.executable, "-c", HOLD, top], stdout=subprocess.PIPE, text=True)
try:
    first.stdout.readline()
    open(rbf, "w").write("the first build's file")
    rc, said = build(top)
    check("a second build of the same name is refused", rc != 0 and "another build of" in said, said[-200:])
    check("and leaves the first one's file alone", os.path.exists(rbf) and open(rbf).read() == "the first build's file")
    rc, said = build(top + "b")
    check("another name goes ahead", "another build of" not in said, said[-200:])
    first.kill()
    first.wait()
    rc, said = build(top)
    check("after the first build was killed the name is free", "another build of" not in said, said[-200:])
finally:
    first.kill()
    for n in (top, top + "b"):
        for f in (f"out/.building_{n}.lock", f"out/ypnr_{n}.rbf", f"out/{n}.json"):
            if os.path.exists(f):
                os.remove(f)
print("PASS" if ok else "FAIL")
sys.exit(0 if ok else 1)
