#!/usr/bin/env python3
"""rc106-run/cmp/ready_table.py: per position and input pin, the number of ready lines (m9kram_strict.json "pins") with the pushed X13
entry (c10lp-x13o) and with c5 (c10lp-x13n); both loaded by mapping/m9kramentry.py at e9893b6 with the same X25 entry and out files."""
import json, ast
W = "/home/kalle/claude-c10lp-workdir"
o = json.load(open(W + "/c10lp-x13o/out/m9kram_strict.json")); n = json.load(open(W + "/c10lp-x13n/out/m9kram_strict.json"))
def P(d, s):
    x = d["sites"][s]; ev = lambda v: ast.literal_eval(v) if isinstance(v, str) else v
    return ev(x["pins"]), set(ev(x["from"])), ev(x["ready"]), ev(x["missing"])
SITES = ["X13_Y9", "X13_Y10", "X13_Y11", "X25_Y9", "X25_Y10", "X25_Y11"]
PINS = [f"A{k}" for k in range(9)] + [f"B{k}" for k in range(9)] + [f"D{k}" for k in range(9)] + ["WE"]
po = {s: P(o, s) for s in SITES}; pn = {s: P(n, s) for s in SITES}
def cell(p, pin):
    pins, frm, ready, miss = p
    return f"{len(pins.get(pin, []))}" + (" (LUT)" if pin in frm else "")
print("| pin | " + " | ".join(f"{s} old | {s} c5" for s in SITES[:3]) + " | " + " | ".join(f"{s} (both)" for s in SITES[3:]) + " |")
print("|---" * 10 + "|")
for pin in PINS:
    row = [cell(po[s], pin) + " | " + cell(pn[s], pin) for s in SITES[:3]]
    row += [cell(pn[s], pin) + ("" if cell(po[s], pin) == cell(pn[s], pin) else f" (old {cell(po[s], pin)})") for s in SITES[3:]]
    print(f"| {pin} | " + " | ".join(row) + " |")
print("| ready | " + " | ".join(f"{po[s][2]} | {pn[s][2]}" for s in SITES[:3]) + " | " + " | ".join(f"{pn[s][2]}" for s in SITES[3:]) + " |")
print("| pins through a LUT | " + " | ".join(f"{len(po[s][1])} | {len(pn[s][1])}" for s in SITES[:3]) + " | " + " | ".join(f"{len(pn[s][1])}" for s in SITES[3:]) + " |")
