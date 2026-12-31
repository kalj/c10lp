#!/usr/bin/env python3
"""ptcontrol.py TOP...: is a wrong pass-through LUT noticed? (#106, Kepler's control)

A strict ROM can have pass-through LUTs in front of an address bit (ra<k>) or behind a data bit (rx<k>).  For each of them in
finished, certified builds TOP, every one of its 16 mask bits is flipped in the bitstream, the netlist is decompiled again and
proven against the synthesised one.  A bit the LUT can reach (its unconnected inputs read 1) must make the proof fail; one it
can't reach must not.  Only the mask is changed; the switches are the build's own (decoded_TOP.pkl).  Exit 1 if any answer is wrong."""
import hashlib
import json
import os
import pickle
import re
import sys
import tempfile

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [HERE, os.path.join(HERE, "flow"), os.path.join(HERE, "lib")]
os.chdir(HERE)
import lutpos  # noqa: E402
import snetlist as S  # noqa: E402


def reachable(src: str, x: int, y: int, n: int) -> set:
    """Mask bits LUT (x, y, n) can read in the decompiled source: inputs written 1'b1 are constant."""
    pins = re.search(rf"assign f_{x}_{y}_{n} = m_{x}_{y}_{n}\[\{{(.*?)\}}\];", src)[1].split(", ")
    assert len(pins) == 4, pins
    return {i for i in range(16) if all(i >> (3 - k) & 1 for k, p in enumerate(pins) if p == "1'b1")}


def main() -> int:
    bad = n = 0
    for top in sys.argv[1:]:
        cells = list(json.load(open(f"out/npnr_{top}_routed.json"))["modules"].values())[0]["cells"]
        rbf = open(f"out/ypnr_{top}.rbf", "rb").read()
        hdr = re.search(r"module\s+" + re.escape(top) + r"\s*\((.*?)\);", open(f"out/{top}.v").read(), re.S)
        ports = tuple(re.findall(r"\b([A-Z])\b(?=\s*[,)]|\s*$)", hdr[1] + ")"))
        names, saved = S.reg_names_yosys(top), pickle.load(open(f"out/decoded_{top}.pkl", "rb"))
        assert saved["sha256"] == hashlib.sha256(rbf).hexdigest(), f"out/decoded_{top}.pkl is another file's"

        def proven(data):
            with tempfile.TemporaryDirectory() as td:    # the build's own switches, under the changed file's hash
                pickle.dump({**saved, "sha256": hashlib.sha256(data).hexdigest()}, open(f"{td}/d.pkl", "wb"))
                src, problems, _ = S.decompile(data, ports, names, f"{td}/d.pkl")
                open(f"{td}/d.v", "w").write(src)
                return S.prove(top, f"{td}/d.v")[0] and not problems, src
        ok, src = proven(rbf)
        print(f"{top}: unchanged build {'proven' if ok else 'NOT PROVEN'}")
        bad += not ok
        for name in sorted(c for c in cells if re.fullmatch(r"r[xa]\d+", c)):
            x, y, le = map(int, re.match(r"X(\d+)Y(\d+)/LE(\d+)_LUT", cells[name]["attributes"]["NEXTPNR_BEL"]).groups())
            live, seen = reachable(src, x, y, 2 * le), set()
            for i, cell in enumerate(lutpos._predict_phys(x, y, 2 * le)):
                f, b, p = S._cell(*cell)
                data = bytearray(rbf)
                data[32 + f * 255 + b] ^= 1 << p
                if not proven(bytes(data))[0]:
                    seen.add(i)
            n += 16
            bad += len(seen ^ live)
            print(f"  {name} at X{x}_Y{y} LE{le}: refused for bits {sorted(seen)}, reachable {sorted(live)}: {'ok' if seen == live else 'WRONG'}")
    print(f"{n} flips, {bad} wrong answers")
    return 1 if bad or not n else 0


if __name__ == "__main__":
    sys.exit(main())
