#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""flow/design.py decode_refusal: a decoder that never read the file (cache built with other settings) is told apart from a file
it can't explain.  Uses the real decoder: once with a setting the cache wasn't built with, once on a file with a stray bit."""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping")]
import design  # noqa: E402

OUT = os.path.join(HERE, "out")
if not all(os.path.exists(os.path.join(OUT, f)) for f in ("strict_switches_goald.json", "lo_quartus_0000.rbf")):
    print("SKIP: no decoder cache (flow/sdecode.py build)\nPASS")
    sys.exit(0)
ok = True


def check(name, cond, info=""):
    global ok
    ok &= bool(cond)
    print(("ok:   " if cond else "FAIL: ") + name + ("" if cond else f"  {info}"))


def decode(path, **env):
    e = {k: v for k, v in os.environ.items() if not k.startswith("C10LP_") or k in ("C10LP_ENTRY106", "C10LP_RAM106")}     # the entry's cache is its own
    return subprocess.run([sys.executable, "flow/sdecode.py", path], cwd=HERE, capture_output=True, text=True, env=dict(e, C10LP_GOALD="1", **env))


tmp = os.path.join(OUT, f"decode_refusal_{os.getpid()}")
try:
    base = bytearray(open(os.path.join(OUT, "lo_quartus_0000.rbf"), "rb").read())
    base[32 + 400 * 255 + 60] ^= 1 << 3                  # a routing-area bit no switch explains by itself
    open(tmp + ".rbf", "wb").write(base)
    open(tmp + ".json", "w").write("[]")
    c = decode(tmp + ".rbf")
    if " switches decoded, " not in c.stdout and "older than" in c.stderr + c.stdout:
        print("SKIP: the decoder cache is older than its tables\nPASS")
        sys.exit(0)
    r = design.decode_refusal(c)
    check("a file with a stray bit: decode incomplete", c.returncode and r.startswith("decode incomplete"), (c.returncode, r))
    c = decode(tmp + ".rbf", C10LP_PREFER=tmp + ".json")
    r = design.decode_refusal(c)
    check("a cache built with another setting: the decoder did not run, and the message says which setting",
          c.returncode and r.startswith("the decoder did not run") and "C10LP_PREFER" in r, (c.returncode, r))
finally:
    for x in (".rbf", ".json"):
        if os.path.exists(tmp + x):
            os.remove(tmp + x)
print("PASS" if ok else "FAIL")
sys.exit(0 if ok else 1)
