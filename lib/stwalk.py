# SPDX-License-Identifier: GPL-3.0-or-later
"""One cache of the whole-die tile walk (issue #23): nextpnr/c10lp_arch_gen.tile_pips per LAB position, shared by the
strict chip database, the decoder's cache build, coverage, strictgap, classsolve validate and the region tools, which
each walked all 963 LABs themselves.

Two variants: strict (tile_pips with certify.Strict: the pips a strict database holds) and all (every modelled pip).
A variant's file (out/walk_<variant>[_goald].pkl) holds {"key", "tiles": {(x, y): [(src, dst), ...]}}; the key is the
table fingerprint (lib/tablefp.py, with C10LP_STRICT set to the variant) and a hash of every tracked Python file of lib/,
flow/, mapping/ and nextpnr/, so a changed table, setting or line of code starts it afresh.  Positions not yet in the
file are computed (in a process pool for many) and added.

Incremental strict walk (#107 step 2, goal D): the strict file also holds, per LAB, the hops the walk asked the
certifier about ("q": 64-bit hashes), the fingerprint of everything but the exact-hop membership lists ("rest":
tablefp.fingerprint(hops=False) + the code hash), and beside it (<file>.sets) the lists themselves
(certify.Strict.hop_sets()) as they were.  When the key differs but "rest" is the same, only those lists changed: the
hops that entered or left a list are the only ones whose status can differ, so the LABs that asked about one of them
are walked again and the rest are kept.  Any other change (a code, a class key, a line of Python) walks everything.
C10LP_WALK_INCR=0 turns it off (the full walk; the table tripwire uses it once a day as the cross-check).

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
_q: dict = {}              # strict variants: variant -> {(x, y): sorted uint64 array of the hops asked about}
_restv: dict = {}          # strict variants: variant -> _rest() as it was when this process loaded the cache
last_incremental = None    # (hops changed, LABs dropped, LABs kept) of this process's last incremental load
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


def _rest() -> str:
    """Everything the strict walk depends on except the exact-hop membership lists."""
    import tablefp
    return f"{tablefp.fingerprint(dict(os.environ, C10LP_STRICT='1'), hops=False)}:{_code_hash()}"


def _hh(hop: str) -> int:
    return int.from_bytes(hashlib.blake2b(hop.encode(), digest_size=8).digest(), "little")


class _Asked:
    """A certify.Strict that notes every hop tile_pips asks about (tile_pips uses status() only)."""

    def __init__(self, st):
        self.st, self.q = st, set()

    def status(self, u, v, *a, **k):
        self.q.add(_hh(f"{u}->{v}"))
        return self.st.status(u, v, *a, **k)


def _hop_sets():
    import certify
    return certify.Strict.hop_sets()


def _incremental(d: dict, p: str, key: str):
    """The tiles (and their asked-about hops) of an older strict file that the change of tables cannot have touched,
    or None when everything must be walked: see the module text."""
    global last_incremental
    import numpy as np
    if os.environ.get("C10LP_WALK_INCR", "1") == "0" or "q" not in d or d.get("rest") != _rest():
        return None
    cur = _hop_sets()
    try:
        old = pickle.load(open(p + ".sets", "rb"))
    except Exception:                                    # noqa: BLE001  (no snapshot, or a torn one: walk everything)
        return None
    if cur is None or old.get("key") != d.get("key") or set(old["sets"]) != set(cur):
        return None
    changed = set()
    for n in cur:
        changed |= old["sets"][n] ^ cur[n]
    ch = np.array(sorted(_hh(h) for h in changed), dtype=np.uint64)
    tiles, q = {}, {}
    for xy, t in d["tiles"].items():
        if xy in d["q"] and not np.isin(d["q"][xy], ch, assume_unique=True).any():
            tiles[xy], q[xy] = t, d["q"][xy]
    last_incremental = (len(changed), len(d["tiles"]) - len(tiles), len(tiles))
    print(f"stwalk: only membership lists changed ({len(changed)} hops): {len(d['tiles']) - len(tiles)} of "
          f"{len(d['tiles'])} LABs to walk again", file=sys.stderr, flush=True)
    return tiles, q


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
                    if strict:
                        _q[v] = {xy: a for xy, a in d.get("q", {}).items() if xy in tiles}
                elif strict:
                    inc = _incremental(d, p, key)
                    if inc:
                        tiles, _q[v] = inc
            except Exception:                            # noqa: BLE001  (a torn or old file: start afresh)
                tiles = {}
        if strict:
            # taken now, with the key: a file edited while the walk runs must not be recorded as what it was built from
            _restv[v] = _rest()
            _q.setdefault(v, {})
            _q[v] = {xy: a for xy, a in _q[v].items() if xy in tiles}
        _mem[v] = (key, tiles)
    return _mem[v][1]


def _save(strict: bool) -> None:
    v = _variant(strict)
    key, tiles = _mem[v]
    p = _path(strict)
    tmp = f"{p}.{os.getpid()}.tmp"
    d = {"key": key, "tiles": tiles}
    if strict:
        sets = _hop_sets()
        if sets is not None and _key(True) != key:
            # the tables or the code changed while this process walked: its result is still saved under the key it
            # started from (as before #107), but without what an incremental walk would build on
            print("stwalk: tables or code changed during the walk: saved without the incremental record",
                  file=sys.stderr, flush=True)
            sets = None
        if sets is not None:
            # the lists first, under the key they belong to: a walk file whose .sets carries another key is never
            # used incrementally (a crash between the two writes costs a full walk, nothing else)
            try:
                have = pickle.load(open(p + ".sets", "rb")).get("key") == key
            except Exception:                            # noqa: BLE001
                have = False
            if not have:
                pickle.dump({"key": key, "sets": sets}, open(tmp + "s", "wb"), protocol=pickle.HIGHEST_PROTOCOL)
                os.replace(tmp + "s", p + ".sets")
            d.update(q={xy: a for xy, a in _q.get(v, {}).items() if xy in tiles}, rest=_restv[v])
    pickle.dump(d, open(tmp, "wb"))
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
    asked = _Asked(_W[3]) if strict else None
    r = A.tile_pips(*_W[:3], *xy, st=asked)
    _W[0].clear_cache()                                  # review P2: per tile (the model caches every miss)
    if strict:
        import numpy as np
        return xy, r, np.array(sorted(asked.q), dtype=np.uint64)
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
        for xy, r, *a in got:
            tiles[xy] = r
            if strict:
                _q[_variant(True)][xy] = a[0]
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
        got = _compute((x, y), strict)
        tiles[(x, y)] = got[1]
        if strict:
            _q[_variant(True)][(x, y)] = got[2]
        _dirty.add(strict)
    return tiles[(x, y)]
