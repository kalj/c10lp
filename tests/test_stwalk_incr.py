#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""#107 step 2: the incremental strict walk (lib/stwalk.py) equals a fresh walk after seeded membership changes, and
walks again only the LABs that asked about a changed hop.

Two LABs, A and B, goal D.  The membership lists are changed in memory (certify.Strict's class-level sets; no file is
touched) and the walk cache lives in a temporary directory.  After each change the cached walk of both LABs must equal
tile_pips with a fresh certifier, with only the expected LAB walked again:
  1. a hold on a certified hop of A              (assoc_hold "held")
  2. an exact hop of A removed from the evidence (exists_hops / existence files)
  3. the hold of step 1 released
  4. the hop of step 2 back in the evidence
  5. a hold on a certified hop that only B asks about
Controls: every change alters the changed LAB's PIPs (the changes are not empty); a change of anything else
(stwalk._rest) walks both LABs again; so does C10LP_WALK_INCR=0 (and with it on, an unchanged state walks none); and a cache whose lists are wrongly taken as
unchanged gives a result that differs from the fresh walk (the comparison can fail).
Also: the keys certify.py reads from the membership files are the ones tablefp.HOP_KEYS names.
  python3 tests/test_stwalk_incr.py        (exit 0 on pass)
"""
import json
import os
import re
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(HERE, d) for d in ("lib", "flow", "mapping", "nextpnr")]
os.environ["C10LP_GOALD"] = "1"
os.environ.pop("C10LP_WALK_INCR", None)
import stwalk  # noqa: E402
import tablefp  # noqa: E402

A_, B_ = (6, 10), (30, 20)


def main() -> int:
    import c10lp_arch_gen as A
    import certify
    import router
    import switchmodel as S
    St = certify.Strict
    m = S.Model()
    dw = json.load(open(os.path.join(HERE, "out", "limux_dw.json")))
    nb = router.seen_neighbour_pairs()
    ok = True

    # the keys certify.py reads from the membership files are the declared ones
    src = open(os.path.join(HERE, "flow", "certify.py")).read()
    held_keys = set(re.findall(r'\.get\("(_?held(?:_[a-z_0-9]*)?)"', src))
    want = set(tablefp.HOP_KEYS["assoc_hold.json"][0]) | set(tablefp.HOP_KEYS["assoc_hold.json"][1])
    named = all(f'"{k}"' in src for ks in tablefp.HOP_KEYS.values() for k in ks[0] + ks[1])
    keys_ok = held_keys == want and named and set(St.hop_sets()) == {
        "assoc_held", "mux_out", "observed", "validated", "exact", "position_confirmed", "corpus_swept"}
    ok &= keys_ok
    print(f"membership keys read by certify.py are the declared ones: {keys_ok}")

    class Rec:                                           # the hops a LAB asks about, with their status
        def __init__(self, st):
            self.st, self.seen = st, {}

        def status(self, u, v, *a, **k):
            r = self.st.status(u, v, *a, **k)
            self.seen[f"{u}->{v}"] = r
            return r

    def direct(xy, rec=False):
        st = Rec(St(m))
        r = A.tile_pips(m, dw, nb, *xy, st=st)
        m.clear_cache()
        return (r, st.seen) if rec else r

    tmp = tempfile.mkdtemp(prefix="stwalk_incr_")
    saved = (stwalk._path, stwalk._key, stwalk._compute, stwalk._rest, St._ASSOC, St._EXACT)
    calls = []
    try:
        base_key, tag = stwalk._key(True), [0]
        stwalk._path = lambda strict: os.path.join(tmp, f"walk_{stwalk._variant(strict)}.pkl")
        stwalk._key = lambda strict: f"{base_key}:{tag[0]}"
        orig = stwalk._compute

        def counted(xy, strict):
            calls.append(tuple(xy))
            return orig(xy, strict)
        stwalk._compute = counted

        def walk():
            """A new process's view: nothing in memory, the cache file and its lists on disk."""
            stwalk._mem.clear()
            stwalk._q.clear()
            stwalk._W = None
            stwalk.last_incremental = None
            calls.clear()
            return stwalk.fill([A_, B_], True, jobs=1)

        base = walk()
        ra, seen_a = direct(A_, rec=True)
        rb, seen_b = direct(B_, rec=True)
        first = base[A_] == ra and base[B_] == rb and sorted(calls) == [A_, B_]
        ok &= first
        print(f"first walk: both LABs walked, identical to tile_pips: {first}")
        good_a = sorted(h for h, r in seen_a.items() if not r.startswith("not") and h not in seen_b)
        good_b = sorted(h for h, r in seen_b.items() if not r.startswith("not") and h not in seen_a)
        h1, h2, h5 = good_a[0], good_a[len(good_a) // 2], good_b[0]
        held0 = set(St.assoc_held_set())
        exact0 = set(St.exact_exists())
        env_ = (os.environ.get("C10LP_GOALD"), os.environ.get("C10LP_RIM_RULE"))

        def state(held, exact):
            St._ASSOC = (env_, set(held))
            St._EXACT = set(exact)

        steps = [("hold on a hop of A", held0 | {h1}, exact0, [A_]),
                 ("exact hop of A removed", held0 | {h1}, exact0 - {h2}, [A_]),
                 ("hold released", held0, exact0 - {h2}, [A_]),
                 ("exact hop back", held0, exact0, [A_]),
                 ("hold on a hop of B", held0 | {h5}, exact0, [B_])]
        prev = dict(base)
        for name, held, exact, expect in steps:
            tag[0] += 1
            state(held, exact)
            got = walk()
            same = got[A_] == direct(A_) and got[B_] == direct(B_)
            only = sorted(calls) == expect
            moved = all(got[xy] != prev[xy] for xy in expect) and all(got[xy] == prev[xy] for xy in (A_, B_) if xy not in expect)
            ok &= same and only and moved
            print(f"{name}: identical to a fresh walk: {same}; walked again {sorted(calls)} (expected {expect}): {only}; "
                  f"that LAB's PIPs changed, the other's didn't: {moved}")
            prev = dict(got)
        # controls: the switch off -> everything walked; anything else changed -> everything walked
        tag[0] += 1
        os.environ["C10LP_WALK_INCR"] = "0"
        walk()
        c2 = sorted(calls) == [A_, B_]
        os.environ.pop("C10LP_WALK_INCR")
        tag[0] += 1
        walk()
        c0 = calls == []                                 # (and with it on, an unchanged state walks nothing)
        tag[0] += 1
        rest0 = stwalk._rest
        stwalk._rest = lambda: rest0() + ":other"
        walk()
        c1 = sorted(calls) == [A_, B_] and c0
        stwalk._rest = rest0
        tag[0] += 1
        walk()                                           # (back under the real "rest": a full walk, stored)
        # control: the comparison can fail.  The lists are changed but the stored snapshot is replaced by the new
        # lists ("nothing changed"), so A is wrongly kept: the cached walk must then differ from the fresh one
        tag[0] += 1
        state(held0 | {h5, h1}, exact0)
        import pickle
        p = stwalk._path(True) + ".sets"
        snap = pickle.load(open(p, "rb"))
        snap["sets"] = St.hop_sets()
        pickle.dump(snap, open(p, "wb"))
        got = walk()
        c3 = calls == [] and got[A_] != direct(A_)
        ok &= c1 and c2 and c3
        print(f"controls: other change walks all: {c1}; C10LP_WALK_INCR=0 walks all: {c2}; "
              f"a wrongly kept LAB is seen to differ: {c3}")
    finally:
        stwalk._path, stwalk._key, stwalk._compute, stwalk._rest, St._ASSOC, St._EXACT = saved
        stwalk._mem.clear()
        stwalk._q.clear()
        stwalk._dirty.clear()
        stwalk._W = None
        shutil.rmtree(tmp, ignore_errors=True)
    print("PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
