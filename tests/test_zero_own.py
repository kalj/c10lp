#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Issue #43 (Kepler): the strict decoder must still refuse a file in which the empty design's own D5 driver is left
(out/zero_own_bits.json, 46 cells the assembler clears), now that cells the decoded configuration sets are exempt.

1. A certified example (out/ypnr_cnt_en.rbf, built by make examples / the strict flow) with the driver's cells set
   again (all 46; the 9 in the LE area; the 27 routing ones; the 10 others) must decode with unknown cells, the
   independent check's refusal; the clean file must decode clean.
2. The exemption is only for LUT-input selects of decoded LEs ("lutin" elements, rd84073's case): a zero_own cell set in
   the file and claimed by a lutin element isn't required clear; the same cell claimed by any other element is.

  python3 tests/test_zero_own.py        (exit 0 on pass; skipped, exit 0, without the example file)
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping")]
OUT = os.path.join(HERE, "out")


def main() -> int:
    p = os.path.join(OUT, "ypnr_cnt_en.rbf")
    if not os.path.exists(p):
        print("SKIP: out/ypnr_cnt_en.rbf not built (make examples)")
        return 0
    # decode in the mode the file was built in (its settings record, flow/design.py): the example on disk may be a
    # goal-D strict build, a goal-C one, or a standard-mode build from make regress (not decodable strictly)
    sp = os.path.join(OUT, "ypnr_cnt_en.settings.json")
    st = (json.load(open(sp)) if os.path.exists(sp) else {}).get("db settings", {})
    if st.get("C10LP_STRICT") != "1":
        print("SKIP: out/ypnr_cnt_en.rbf is not a strict build (run flow/examples_check.py, or make examples)")
        return 0
    if st.get("C10LP_GOALD") == "1":
        os.environ["C10LP_GOALD"] = "1"
    else:
        os.environ.pop("C10LP_GOALD", None)
    import sdecode
    dec = sdecode.Decoder()
    clean = open(p, "rb").read()
    zown = [tuple(c) for c in json.load(open(os.path.join(OUT, "zero_own_bits.json")))]
    groups = {"all 46": zown, "LE area": [c for c in zown if dec.zone(c) == "le" or c in dec.lutcells],
              "routing": [c for c in zown if dec.zone(c) == "routing" and c not in dec.lutcells],
              "other": [c for c in zown if dec.zone(c) == "other" and c not in dec.lutcells]}

    def with_cells(cells):
        b = bytearray(clean)
        for f, i, pl in cells:
            b[32 + f * 255 + i] |= 1 << pl
        return bytes(b)

    ok = True
    r = dec.decode(clean)
    if r.get("unknown"):
        print(f"FAIL: the clean example decodes with unknown cells: {r['unknown'][:4]}")
        ok = False
    for name, cells in groups.items():
        r = dec.decode(with_cells(cells))
        n = len(r.get("unknown") or [])
        print(f"driver cells set again ({name}, {len(cells)}): {n} unknown -> {'refused' if n else 'ACCEPTED'}; "
              f"{ {k: v for k, v in r['cells'].items() if 'unknown' in k or 'required' in k} }")
        ok &= n > 0
    # 2. the exemption's scope, on required_missing directly
    c0 = groups["LE area"][0]
    rbf = with_cells([c0])
    d5 = json.load(open(os.path.join(OUT, "d5mux.json")))
    as_lutin = dec.required_missing(rbf, {(("lutin", 10, 10, 0, "0", "LI", "0"), ("rule", "lutin", 10, 10, 0, "0")): frozenset([c0])}, set(), d5)
    as_other = dec.required_missing(rbf, {("LE_BUFFER_X10_Y10_N0_I0", "C4_X10_Y6_N0_I0"): frozenset([c0])}, set(), d5)
    flagged = lambda res: any(x[1] == c0 for x in res)
    print(f"cell {c0} set: claimed by a lutin element -> {'required clear' if flagged(as_lutin) else 'exempt'}; "
          f"by another element -> {'required clear' if flagged(as_other) else 'EXEMPT'}")
    ok &= not flagged(as_lutin) and flagged(as_other)
    print("PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
