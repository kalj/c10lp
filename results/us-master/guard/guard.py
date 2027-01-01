#!/usr/bin/env python3
"""Release guard for wires u whose far bits were read as "clean: u has no certified driver" (us602, us978; Kepler / Tycho 1 Jan 2027).

When a driver x -> u of such a wire u becomes certified, its feature bits must contain every far bit that was set in all of x's probe
builds. Otherwise x -> u must not be released at that position. A driver never seen in the probes is "not ok (driver not seen)": the far
bits can't be checked for it without a probe.

Usage (cwd = the worktree whose switch model goes with NEW, C10LP_GOALD=1 as for the table):
  guard.py GUARD_U.json NEW_STRICT.json [OLD_STRICT.json]      lists every driver x -> u in NEW (and not in OLD) on a guarded u
  guard.py GUARD_U.json --selftest                             control: a driver whose feature bits lack a far bit must read not ok
GUARD_U.json holds bit positions and stays with the worker (not on GitHub). Output: names, ok / not ok, counts only.
"""
import sys, json
sys.path[:0] = ["lib", "flow", "mapping"]

def check(rec, x, fbits):
    """rec: the guard records of wire u; fbits: x -> u's feature bits as (frame, row + PLANE_START). -> (ok, reason)."""
    bad, seen = 0, False
    for k, p in rec["pips"].items():
        d = p["drivers"].get(x)
        if d is None:
            continue
        seen = True
        bad += sum(1 for c in d["set_always"] if tuple(c) not in fbits)
    if not seen:
        return False, "driver not seen in the probes"
    return (bad == 0), ("far bits in its feature bits" if bad == 0 else f"{bad} far bit(s) set with this driver missing from its feature bits")

def main():
    a = sys.argv[1:]
    guard = json.load(open(a[0]))
    if a[1] == "--selftest":
        # control: take every recorded (u, x) with far bits set always; feature bits = those bits -> ok; minus one -> not ok; unseen -> not ok
        n = bad = 0
        for u, rec in guard.items():
            for k, p in rec["pips"].items():
                for x, d in p["drivers"].items():
                    if not d["set_always"]:
                        continue
                    full = {tuple(c) for pp in rec["pips"].values() for c in pp["drivers"].get(x, {}).get("set_always", [])}
                    ok1, _ = check(rec, x, full); ok2, _ = check(rec, x, full - {tuple(d["set_always"][0])}); ok3, _ = check(rec, "NOT_A_DRIVER", full)
                    n += 1; bad += (not ok1) + ok2 + ok3
        print(f"selftest: {n} (u, driver) cases; complete bits -> ok, one far bit removed -> not ok, unseen driver -> not ok; failures: {bad}")
        return 1 if bad else 0
    import switchmodel as S, lutpos
    new = set(json.load(open(a[1]))); old = set(json.load(open(a[2]))) if len(a) > 2 else set()
    M = S.Model(); rows = []
    for h in sorted(new - old):
        x, u = h.split("->")
        if u not in guard:
            continue
        try:
            fb = {(f, i + lutpos.PLANE_START[p]) for f, i, p in (M.bits(x, u) or [])}
        except Exception:
            fb = set()
        ok, why = check(guard[u], x, fb)
        rows.append((h, "ok" if ok else "not ok", why))
    for r in rows:
        print("\t".join(r))
    print(f"guarded wires: {len(guard)}; newly certified drivers on them: {len(rows)}; not ok: {sum(1 for r in rows if r[1] != 'ok')}")
    return 0

if __name__ == "__main__":
    sys.exit(main())
