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


def cells_of(a: bytes, b: bytes):
    g = rbfgeom.infer(a)
    crc = {g.preamble + f * g.frame + g.frame - k for f in g.crc_frames for k in (1, 2)}
    return [divmod(off - g.preamble, g.frame) + (bit,) for off in range(g.preamble, len(a))
            if off not in crc and a[off] != b[off] for bit in range(8) if (a[off] ^ b[off]) >> bit & 1]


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
    L.set_header_sum(bad, L.header_sum(mb) ^ 1, cross_check=False)        # one header-sum bit flipped, CRC recomputed
    ok2 = any("header sum" in e for e in gate.check(zb, bytes(bad), [], extra_cells=cells, header_ref=mb))
    ok3 = any("header sum" in e for e in gate.check(zb, mb, [], extra_cells=cells))
    # 4. a real (our file, its cross-check build) pair: the cross-check lacks our RCF-mode bit, whose weight the gate must
    # allow for exactly (#70: the first fix didn't, and refused every file of the flow; caught by the examples tripwire)
    ok4 = True
    yp, qp = os.path.join(HERE, "out", "ypnr_pins.rbf"), os.path.join(HERE, "out", "quartus_yblink_forced.rbf")
    if os.path.exists(yp) and os.path.exists(qp):
        import ycheck
        ours, q = open(yp, "rb").read(), open(qp, "rb").read()
        if not ycheck.whole_file(ours, q):              # only if q is this file's cross-check (same run)
            ok4 = not any("header" in e for e in gate.check(q, ours, [], extra_cells=[c for c in cells_of(q, ours)], header_ref=q))
            wrong = bytearray(ours)
            L.set_header_sum(wrong, (L.header_sum(ours) + 1) % (1 << 32), cross_check=False)
            ok4 &= any("header sum" in e for e in gate.check(q, bytes(wrong), [], extra_cells=cells_of(q, ours), header_ref=q))
    ok = ok1 and ok2 and ok3 and ok4
    print(f"{os.path.basename(pair[1])[:40]} vs its mask-0000 template: real header accepted with the reference {ok1}; "
          f"flipped header bit refused {ok2}; no reference refused {ok3}; real cross-check pair (RCF-mode bit) {ok4} -> {'PASS' if ok else 'FAIL'}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
