# SPDX-License-Identifier: GPL-3.0-or-later
"""One cache of the whole-die tile walk (issue #23): nextpnr/c10lp_arch_gen.tile_pips per LAB position, shared by the
strict chip database, the decoder's cache build, coverage, strictgap, classsolve validate and the region tools, which
each walked all 963 LABs themselves.

Two variants: strict (tile_pips with certify.Strict: the pips a strict database holds) and all (every modelled pip).
A variant's file (out/walk_<variant>[_goald].pkl) holds {"key", "tiles": {(x, y): [(src, dst), ...]}}; the key is the
table fingerprint (lib/tablefp.py, with C10LP_STRICT set to the variant) and a hash of every tracked Python file of lib/,
flow/, mapping/ and nextpnr/, so a changed table, setting or line of code starts it afresh.  Positions not yet in the
file are computed (in a process pool for many) and added.

  stwalk.fill(positions, strict, jobs) -> {(x, y): pips}     the walk for these positions
  stwalk.tile(x, y, strict)            -> pips               one position (computed and cached if missing)
"""
from __future__ import annotations

import hashlib
import os
import pickle
import subprocess
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(HERE, "out")
for _d in ("lib", "flow", "mapping", "nextpnr"):
    if os.path.join(HERE, _d) not in sys.path:
        sys.path.append(os.path.join(HERE, _d))

_mem: dict = {}            # variant -> (key, tiles), this process
_W = None                  # per worker process: (model, dw, neighbour pairs, Strict or None)


def _code_hash() -> str:
    r = subprocess.run(["git", "ls-files", "--", "lib/*.py", "flow/*.py", "mapping/*.py", "nextpnr/*.py"], cwd=HERE,
                       capture_output=True, text=True)
    h = hashlib.sha256()
    for f in sorted(r.stdout.split()):
        p = os.path.join(HERE, f)
        if os.path.exists(p):
            h.update(f.encode() + open(p, "rb").read())
    return h.hexdigest()[:16]


def _variant(strict: bool) -> str:
    goald = os.environ.get("C10LP_GOALD") == "1"
    # both variants per goal (#107, 30 Dec): goal C (the test suite) and goal D shared walk_all.pkl, so each test run
    # evicted goal D's 'all' walk and the next table tripwire rebuilt it (~7 min)
    return ("strict" if strict else "all") + ("_goald" if goald else "")


def _key(strict: bool) -> str:
    import tablefp
    env = dict(os.environ, C10LP_STRICT="1" if strict else "0")
    # the 'all' walk doesn't consult the certifier (tile_pips with st=None), so holds and evidence don't key it (#107)
    return f"{tablefp.fingerprint(env, certifier=strict)}:{_code_hash()}"


def _path(strict: bool) -> str:
    return os.path.join(OUT, f"walk_{_variant(strict)}.pkl")


def _load(strict: bool) -> dict:
    v = _variant(strict)
    if v not in _mem:
        key, tiles = _key(strict), {}
        p = _path(strict)
        if os.path.exists(p):
            try:
                d = pickle.load(open(p, "rb"))
                if d.get("key") == key:
                    tiles = d["tiles"]
            except Exception:                            # noqa: BLE001  (a torn or old file: start afresh)
                tiles = {}
        _mem[v] = (key, tiles)
    return _mem[v][1]


def _save(strict: bool) -> None:
    key, tiles = _mem[_variant(strict)]
    p = _path(strict)
    tmp = f"{p}.{os.getpid()}.tmp"
    pickle.dump({"key": key, "tiles": tiles}, open(tmp, "wb"))
    os.replace(tmp, p)                                   # atomic: a parallel reader sees the old or the new file


def _compute(xy, strict: bool):
    global _W
    import json
    import c10lp_arch_gen as A
    import router
    import switchmodel as S
    if _W is None or (_W[3] is not None) != strict:
        m = S.Model()
        st = None
        if strict:
            import certify
            st = certify.Strict(m)
        _W = (m, json.load(open(os.path.join(OUT, "limux_dw.json"))), router.seen_neighbour_pairs(), st)
    r = A.tile_pips(*_W[:3], *xy, st=_W[3])
    _W[0].clear_cache()                                  # review P2: per tile (the model caches every miss)
    return xy, r


def _compute_strict(xy):
    return _compute(xy, True)


def _compute_all(xy):
    return _compute(xy, False)


def fill(positions, strict: bool, jobs: int = 6) -> dict:
    """The walk for these positions: from the cache, the missing ones computed (a pool when there are many)."""
    tiles = _load(strict)
    miss = sorted({tuple(p) for p in positions} - set(tiles))
    if miss:
        fn = _compute_strict if strict else _compute_all
        if len(miss) > 8 and jobs > 1:
            import multiprocessing as mp
            with mp.get_context("fork").Pool(jobs) as pool:
                got = pool.map(fn, miss, chunksize=4)
        else:
            got = [fn(xy) for xy in miss]
        for xy, r in got:
            tiles[xy] = r
        _save(strict)
        _dirty.discard(strict)
    return {tuple(p): tiles[tuple(p)] for p in positions}


_dirty: set = set()


def _save_dirty() -> None:
    for strict in sorted(_dirty):
        _save(strict)


def tile(x: int, y: int, strict: bool = False):
    """One position; a computed one is saved when the process exits (a loop over tiles writes the file once)."""
    tiles = _load(strict)
    if (x, y) not in tiles:
        if not _dirty:
            import atexit
            atexit.register(_save_dirty)
        tiles[(x, y)] = _compute((x, y), strict)[1]
        _dirty.add(strict)
    return tiles[(x, y)]
