#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""#106, RAM: which cells of an M9K block tell its modes apart, from ramp: builds (lib/xdev.py: the same logic and places in every mode).

  m9kram.py            all ramp: builds in the build cache

Per mode, the cells of the block's band (contents left out) that are set in every build, clear in every build, or vary (routing and port
codes).  A mode cell is constant in each of two modes, with different values, at every site: offsets relative to the block (lib/m9kblock.py)."""
import collections
import os
import re
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping")]
import m9kblock as B  # noqa: E402
import m9kpatch  # noqa: E402
import xdev  # noqa: E402

OUT = os.path.join(HERE, "out")


def band(rbf: bytes, site: str) -> frozenset:
    """the offsets set in the block's band, the contents' array left out"""
    x, y = B._site(site)
    f0 = m9kpatch.F[x]
    at = {(f - f0, u): (f, b, p) for f in range(f0 + B.FIRST, B.END[x]) for u, (b, p) in B._positions(y).items()}
    array = {m9kpatch.cell(site, a, b, B.X36) for a in range(256) for b in range(36)}
    return frozenset(o for o, c in at.items() if c not in array and B.is_set(rbf, c))


def builds() -> dict:
    out = collections.defaultdict(dict)
    for p in xdev.bglob(OUT, "*__ramp-*.rbf"):
        m = re.search(r"__ramp-(\w+)-(X\d+_Y\d+)-s(\d+)__", p)
        out[m[1]][m[2], int(m[3])] = p
    return out


def main() -> int:
    on, sites = {}, collections.defaultdict(set)
    for mode, bs in sorted(builds().items()):
        seen = [band(open(p, "rb").read(), site) for (site, _seed), p in sorted(bs.items())]
        on[mode] = (frozenset.intersection(*seen), frozenset.union(*seen), len(seen))
        sites[mode] = {site for site, _seed in bs}
        print(f"{mode:7s} {len(seen)} builds, {len(sites[mode])} sites: {len(on[mode][0])} cells set in all, {len(on[mode][1]) - len(on[mode][0])} vary")
    for i, a in enumerate(on):
        for b in list(on)[i + 1:]:
            print(f"{a} / {b}: always set only in {a}: {sorted(on[a][0] - on[b][1])}; only in {b}: {sorted(on[b][0] - on[a][1])}")
    known = B.config((18, 512), "BUF")
    print("the ROM's known configuration against", {m: (sorted(known - v[0]), sorted(v[0] - known)) for m, v in on.items()})
    return 0


if __name__ == "__main__":
    sys.exit(main())
