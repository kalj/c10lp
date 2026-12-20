#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""#70: the pre-load gate must validate the header sum, not only the header CRC.

With a real pair of Quartus builds at one LE (template mask 0000, candidate another mask), every differing cell declared:
1. with the candidate's own Quartus build as the reference (header_ref): accepted (positive control on real data);
2. one header-sum bit flipped and the header CRC recomputed, same reference: refused;
3. without a reference: refused (a changed file's header sum can't be validated, fail-closed).
Skips (exit 0 with a note) when the cached Quartus builds aren't present (a fresh clone)."""
import glob
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping")]
import gate          # noqa: E402
import lutpatch as L  # noqa: E402
import rbfgeom       # noqa: E402


def main() -> int:
    zs = sorted(glob.glob(os.path.join(HERE, "out", "builds", "c10_016__lut0000_X*Y*N*__vidor.rbf")))
    pair = None
    for z in zs:
        others = [f for f in sorted(glob.glob(z.replace("lut0000", "lut[0-9A-F][0-9A-F][0-9A-F][0-9A-F]"))) if f != z]
        if others:
            pair = (z, others[0])
            break
    if not pair:
        print("no cached pair of Quartus builds (fresh clone) -> SKIP (no evidence either way)")
        return 0
    zb, mb = (open(p, "rb").read() for p in pair)
    g = rbfgeom.infer(zb)
    crc = {g.preamble + f * g.frame + g.frame - k for f in g.crc_frames for k in (1, 2)}
    cells = [divmod(off - g.preamble, g.frame) + (bit,) for off in range(g.preamble, len(zb))
             if off not in crc and zb[off] != mb[off] for bit in range(8) if (zb[off] ^ mb[off]) >> bit & 1]
    ok1 = not any("header" in e for e in gate.check(zb, mb, [], extra_cells=cells, header_ref=mb))
    bad = bytearray(mb)
    L.set_header_sum(bad, L.header_sum(mb) ^ 1)          # one header-sum bit flipped, CRC recomputed
    ok2 = any("header sum" in e for e in gate.check(zb, bytes(bad), [], extra_cells=cells, header_ref=mb))
    ok3 = any("header sum" in e for e in gate.check(zb, mb, [], extra_cells=cells))
    ok = ok1 and ok2 and ok3
    print(f"{os.path.basename(pair[1])[:40]} vs its mask-0000 template: real header accepted with the reference {ok1}; "
          f"flipped header bit refused {ok2}; no reference refused {ok3} -> {'PASS' if ok else 'FAIL'}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
