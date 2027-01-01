#!/usr/bin/env python3
"""ram106-run/finalq.py: the sdpoldq OUT run's final files (same step as the 56-position run's, 1 Jan 02:4x):
Tycho's ROM-window checks 1+2 (outq_check.json) applied to the pooled verdicts, per column; coverage per position."""
import json, gzip, collections
R = "/home/kalle/claude-c10lp-workdir/ram106-run"
CK = json.load(open(f"{R}/outq_check.json"))["hops"]
tot = collections.Counter()
for col in ("13", "25"):
    E = json.load(gzip.open(f"{R}/x{col}_outq_candidates.json.gz", "rt"))
    H = {h: e for h, e in E["hops"].items() if f"BUFFER_X{col}_" in h}
    for h, e in H.items():
        ck = CK.get(h)
        e["ROM-window checks (Tycho 1 Jan)"] = {k: ck[k] for k in ("block from", "check 1", "check 2")} if ck else "not checked (not a 2-cell code with >= 10 uses)"
        if e["verdict"] == "in" and not (ck and ck["ok"]):
            e["verdict"] = "out"; e["reason"] = "ROM-window check: " + (ck["check 1"] if ck and not ck["check 1"] == "pass" else ck["check 2"] if ck else "not checked")
            tot[(col, "in -> out by check")] += 1
    E["hops"] = H
    E["counts (this column, after the checks)"] = dict(collections.Counter(e["verdict"] + (": " + e["reason"] if e.get("reason") else "") for e in H.values()))
    json.dump(E, gzip.open(f"{R}/x{col}_outq_candidates_final.json.gz", "wt"), indent=0)
    print(f"== X{col}", E["counts (this column, after the checks)"])
    full = 0
    for y in range(1, 29):
        row = [len({h.split("->")[1] for h, e in H.items() if h.startswith(f"M4K_BUFFER_X{col}_Y{y}_N0_I{k}->") and e["verdict"] == "in"}) for k in range(18, 27)]
        ok = all(n >= 2 for n in row); full += ok
        print(f"  Y{y:<2} {'OK   ' if ok else 'short'} in per buffer I18..I26: {row}")
    print(f"  positions with every buffer >= 2: {full} of 28")
print({f"X{c} {k}": n for (c, k), n in tot.items()})
