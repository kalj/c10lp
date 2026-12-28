#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Pre-load safety gate for patched 10CL016 bitstreams.

A patched file may differ from its Quartus template only in
  - the LUT cells of the LEs it declares (lutpos.py positions),
  - frame CRC bytes (frames 37..2002), which must all be valid,
  - the header sum bits (bit 0 of 0x29..0x48), which must equal those of a named reference build that must have the
    same header (#70: e.g. Quartus's build of the same placement and routing); without one, a changed file is
    refused; and the header CRC (0x49..0x4A),
  - when declared (periph_bits): those logical periphery bits (all 4 copies, periph.py) and the
    periphery CRC bytes, which must then all be valid.
Anything else (routing, undeclared I/O, periphery) means the file is not gold-anchored
and must not be loaded.

  gate.py TEMPLATE.rbf CANDIDATE.rbf X,Y,N [X,Y,N ...]
"""
from __future__ import annotations

import json
import os
import sys

sys.path[:0] = [os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), d) for d in ("lib", "flow", "mapping", "hwtests")]
import lutpatch  # noqa: E402
import lutpos  # noqa: E402
import rbfgeom  # noqa: E402

SIZE = 510_856


def xcheck_ref(ours: bytes, top: str | None = None) -> bytes:
    """#70: the header reference for a file of the flow's own: Quartus's build of the same placement and routing, saved
    by flow/ycheck.py (out/quartus_yblink_forced.rbf, the last cross-check run).  It must be byte-identical to the file
    to load (ycheck.whole_file), which also proves it is this file's cross-check; else SystemExit (don't load)."""
    import ycheck
    p = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "out", "quartus_yblink_forced.rbf")
    # top: this design's own copy (flow/ycheck.py writes both; parallel builds overwrote the shared one, 2026-12-26);
    # the identity check below is the same either way
    if top and os.path.exists(os.path.join(os.path.dirname(p), f"quartus_{top}_forced.rbf")):
        p = os.path.join(os.path.dirname(p), f"quartus_{top}_forced.rbf")
    if not os.path.exists(p):
        raise SystemExit("STOP: no cross-check build (out/quartus_yblink_forced.rbf): run the design's cross-check first (#70)")
    q = open(p, "rb").read()
    wf = ycheck.whole_file(ours, q)
    if wf:
        raise SystemExit(f"STOP: the last cross-check build is not this file's (or differs): {'; '.join(wf)[:200]} (#70)")
    return q


LAST_HEADER_NOTE = ""                                   # how the last check validated the header sum (#101)


def _periph_exercised() -> set:
    p = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "out", "hsum_periphery_exercised.json")
    if not os.path.exists(p):
        raise SystemExit(f"{p} is missing: the header-sum check of a certified file needs it (#101)")
    return {tuple(b) for b in json.load(open(p))["bits"]}


def header_by_formula(cand: bytes, g: rbfgeom.Geometry) -> list[str]:
    """#101 (Kepler's conditions): a certified file's header sum checked from its own bits: the stored sum must equal
    the formula's (lib/hsum.py), and every periphery bit it sets must be one whose weight a Quartus build validated (out/
    hsum_periphery_exercised.json; the periphery weights are a fit). Core weights are a closed form: positions no
    Quartus build set are extrapolated, which LAST_HEADER_NOTE states."""
    global LAST_HEADER_NOTE
    import hsum
    import periph
    errs = hsum.check(cand, g)
    ex = _periph_exercised()
    s = periph._stream_offset(g)
    bad = []
    for k in range(periph.NFRAMES * 255 // (periph.REP * periph.LOGICAL)):
        for p_ in range(periph.LOGICAL - 2):
            x = cand[s + periph.REP * (k * periph.LOGICAL + p_)]
            for b in range(8):
                if x >> b & 1 and (k, p_, b) not in ex:
                    bad.append((k, p_, b))
    if bad:
        errs.append(f"{len(bad)} periphery bit(s) whose header weight no Quartus build has validated, e.g. {bad[:3]} "
                    "(the periphery weights are a fit: needs a Quartus build behind it, #101)")
    LAST_HEADER_NOTE = ("header sum: computed from the file's bits (certified file); periphery weights validated for every "
                        "bit it sets; core weights by the closed form" if not errs else "")
    return errs


def check(template: bytes, cand: bytes, les, extra_cells=(), periph_bits=(), header_ref: bytes | None = None,
          certified: bool = False) -> list[str]:
    """Problems found; empty means safe to load.  extra_cells: (frame, byte, bit) cells that may also
    differ (the select bits of an approved single-input rewire, rewire.py); empty by default.
    periph_bits: logical periphery bits (k, byte, bit) that may differ (periph.py); empty by default."""
    if len(template) != SIZE or len(cand) != SIZE:
        return [f"size {len(cand)} / template {len(template)}, expected {SIZE}"]
    g = rbfgeom.infer(template)
    gc = rbfgeom.infer(cand)
    errs = []
    if gc.crc_frames != g.crc_frames or gc.frame != 255:
        errs.append(f"frame CRCs: {len(gc.crc_frames)} valid, template {len(g.crc_frames)}")
    # the candidate's CRC parameters are inferred from its own frames: they must be the template's (review T6: CRCs
    # recomputed under another init or byte order passed)
    if (gc.init, gc.byteorder) != (g.init, g.byteorder):
        errs.append(f"CRC init / byte order {hex(gc.init)} {gc.byteorder}, template {hex(g.init)} {g.byteorder}")
    # the periphery is stored four times; every copy must equal the first, and every logical frame's CRC be valid
    # (review T6: only copy 0 was checked, and only with periph_bits declared)
    import periph
    s0p = g.preamble + periph.FIRST * g.frame
    plog = periph.logical(cand, gc)
    for k in range(len(plog)):
        for q in range(periph.LOGICAL):
            base = s0p + periph.REP * (k * periph.LOGICAL + q)
            if len({cand[base + r] for r in range(periph.REP)}) != 1:
                errs.append(f"periphery logical frame {k} byte {q}: the four copies differ")
                break
        blk = plog[k]
        if rbfgeom.crc16(blk[:periph.LOGICAL - 2], g.init) != int.from_bytes(blk[-2:], g.byteorder):
            errs.append(f"periphery logical frame {k}: CRC invalid")
    allowed: set[tuple[int, int]] = set()
    for x, y, n in les:
        for f, p, b in lutpos._predict_phys(x, y, n):
            allowed.add((g.preamble + f * g.frame + p, b))
    for f, p, b in extra_cells:
        allowed.add((g.preamble + f * g.frame + p, b))
    crc_bytes = {g.preamble + f * g.frame + g.frame - k for f in g.crc_frames for k in (1, 2)}
    if periph_bits:
        import periph
        s0 = g.preamble + periph.FIRST * g.frame
        for k, p, b in periph_bits:
            for r in range(periph.REP):
                allowed.add((s0 + periph.REP * (k * periph.LOGICAL + p) + r, b))
        nlog = len(periph.logical(cand, gc))
        crc_bytes |= {s0 + periph.REP * (k * periph.LOGICAL + periph.LOGICAL - 2 + j) + r
                      for k in range(nlog) for j in (0, 1) for r in range(periph.REP)}
    bad = []
    for i, (a, c) in enumerate(zip(template, cand)):
        d = a ^ c
        if not d or i in crc_bytes:
            continue
        if lutpatch.HDR_SUM <= i < lutpatch.HDR_SUM + 32 and d == 1:
            continue
        if lutpatch.HDR_CRC <= i < lutpatch.HDR_CRC + 2:
            continue
        for b in range(8):
            if d >> b & 1 and (i, b) not in allowed:
                bad.append((i, b))
    if bad:
        errs.append(f"{len(bad)} bits differ outside the declared LUT cells, e.g. "
                    + ", ".join(f"0x{i:05X}.{b}" for i, b in bad[:5]))
    # #70: the header sum (bit 0 of 0x29..0x48) must be what the configuration implies, not just carry a valid CRC.
    # No formula for it is validated (two Quartus compiles always differ in the periphery as well, so a per-bit model
    # couldn't be checked on real pairs; 2026-12-20), so it is validated only against a reference build that must have
    # the same header sum (header_ref: e.g. Quartus's build of the same placement and routing, the cross-check build).
    # Without one, a candidate whose configuration differs from the template is refused: fail-closed.
    changed = any(a != c for i_, (a, c) in enumerate(zip(template, cand)) if i_ >= g.preamble and i_ not in crc_bytes)
    if header_ref is not None:
        # the reference is Quartus's cross-check build: it lacks our RCF-mode bit, whose weight in the sum is known
        # (ycheck.RCF_MODE_WEIGHT, +32 in 31 / 31 pairs); exactly that one adjustment, as in ycheck.whole_file
        import ycheck
        f_, by_, b_ = ycheck.RCF_MODE_BIT
        o_ = g.preamble + f_ * g.frame + by_
        want = (lutpatch.header_sum(header_ref)
                + ycheck.RCF_MODE_WEIGHT * ((cand[o_] >> b_ & 1) - (header_ref[o_] >> b_ & 1))) % (1 << 32)
        if lutpatch.header_sum(cand) != want:
            errs.append(f"header sum 0x{lutpatch.header_sum(cand):08X} is not the reference build's adjusted for the RCF-mode "
                        f"bit (0x{want:08X}) (#70)")
        import hsum
        errs += hsum.check(cand, g)                  # Kepler's nit on #101: the formula in this branch too (costs nothing)
    elif certified:
        # #101: no reference build, but the file is certified (and independently decoded / proven by the caller; Kepler:
        # a caller must derive `certified` in-process from certify's and the decoder's result, never from a flag): the
        # sum from its own bits stands in (Kepler: computed sum AND (certified OR reference agrees)); a developer-flow
        # file never gets here (certified=False) and keeps needing a reference build
        errs += header_by_formula(cand, g)
    elif changed or lutpatch.header_sum(cand) != lutpatch.header_sum(template):
        errs.append("header sum can't be validated without a reference build (header_ref) whose header must match (#70)")
    hc = rbfgeom.crc16(cand[33:lutpatch.HDR_CRC], 0xFFFF).to_bytes(2, "little")
    if cand[lutpatch.HDR_CRC:lutpatch.HDR_CRC + 2] != hc:
        errs.append("header CRC (0x49..0x4A) invalid")
    return errs


def main() -> int:
    if len(sys.argv) < 4:
        print(__doc__)
        return 2
    t, c = (open(p, "rb").read() for p in sys.argv[1:3])
    les = [tuple(int(v) for v in s.split(",")) for s in sys.argv[3:]]
    errs = check(t, c, les)
    print("GATE PASS" if not errs else "GATE FAIL: " + "; ".join(errs))
    return 1 if errs else 0


if __name__ == "__main__":
    sys.exit(main())
