# carryflow: one record per design from its log and out/ files (research/100-bench worktree):
#   record.py WORKTREE LOGDIR TOP=LOGNAME ...  -> JSON lines on stdout
# certified, identical (RCF-mode bit only), source check, pass elements, registers stored inverted (init-1 bits in the
# source's pre-pass), sums at LE13 / LE15 (a chain LE there whose sum is read, in a chain with / without pass elements)
import json, os, re, sys
C, L = sys.argv[1], sys.argv[2]
def sums_at(top):
    v = os.path.join(C, "out", f"ypnr_{top}.v"); q = os.path.join(C, "out", f"ypnr_{top}_locs.qsf")
    if not (os.path.exists(v) and os.path.exists(q)): return None
    locs = {m[2]: m[1] for m in re.finditer(r'LCCOMB_(X\d+_Y\d+_N\d+) -to "([^"]+)"', open(q).read())}
    src = open(v).read(); labs = {}
    for line in src.splitlines():
        if 'sum_lutc_input("cin")' not in line: continue
        mk = re.search(r"lut_mask\(16'h([0-9A-Fa-f]+)\)", line)[1].upper()
        name = re.search(r'\)\s+(\w+)\s+\(\.', line)[1]
        lab, n = re.match(r'(X\d+_Y\d+)_N(\d+)', locs[name]).groups()
        co = re.search(r'\.combout\((\w+)\)', line)
        read = co and len(re.findall(r'\(' + co[1] + r'\)', src)) > 1
        labs.setdefault(lab, {})[int(n) // 2] = (mk, bool(read))
    hits = []
    for lab, d in labs.items():
        has_pass = any(mk == "F0F0" for mk, _ in d.values())
        for k in (13, 15):
            if k in d and d[k][0] != "F0F0" and d[k][1]:
                hits.append(f"{lab}/LE{k}{' (LAB has pass elements)' if has_pass else ''}")
    return hits
def inverted(top):
    import subprocess, tempfile
    v = os.path.join(C, "out", f"{top}.v")
    if not os.path.exists(v): return None
    with tempfile.TemporaryDirectory() as td:
        p = os.path.join(td, "f.json")
        subprocess.run(["yosys", "-q", "-p", f"read_verilog {v}; hierarchy -top {top}; proc; flatten; opt_clean; write_json {p}"],
                       capture_output=True)
        if not os.path.exists(p): return None
        m = json.load(open(p))["modules"][top]; n = 0
        for w in m["netnames"].values():
            i = w.get("attributes", {}).get("init")
            if isinstance(i, str) and set(i) <= {"0", "1", "x"}: n += i.count("1")
        return n
for arg in sys.argv[3:]:
    top, ln = arg.split("=")
    lg = open(os.path.join(L, ln)).read()
    pe = re.search(r"carry chains: (\d+) LE\(s\) only pass", lg)
    src = re.findall(r"^decompile: (.*(?:SOURCE|source).*)$", lg, re.M)
    rd = re.findall(r"^round (\d+): (routed[^\n]*)", lg, re.M)
    stage = ("certified" if "STRICT: certified by construction" in lg and "REFUSED" not in lg else
             "refused: decompile proof" if "decompiled netlist not proven" in lg else
             "refused: source check" if "REFUSED" in lg and "source" in lg.split("REFUSED")[1][:200] else
             "refused: " + re.search(r"REFUSED \(([^)]*)\)", lg)[1] if "REFUSED" in lg else
             "placement" if "place-only run failed" in lg or ("FAILED: nextpnr" in lg and "Unable to find legal" in lg and not rd) else
             "routing" if "FAILED: nextpnr" in lg else "netlist / other: " + (re.findall(r"^(?:FAILED|.*SystemExit|.*refus).*$", lg, re.M) or ["?"])[-1][:120]
             if "FAILED" in lg or "Error" in lg else "running?")
    rec = {"top": top, "stage": stage, "certified by construction": "STRICT: certified by construction" in lg,
           "identical (RCF bit only)": "Quartus 1: []  ((47,197,4) is the RCF-mode bit)" in lg and "ours 1: [(47, 197, 4)]" in lg,
           "all checks PASS": "all checks PASS" in lg, "routed in round": int(rd[0][0]) if rd else None,
           "source check": ("proven" if src and "SOURCE EQUIVALENT" in src[-1] else "out of time" if src and "no proof in time" in src[-1]
                            else "refused" if src and ("NOT PROVEN" in src[-1] or "failed" in src[-1]) else src[-1][:80] if src else None),
           "pass elements": int(pe[1]) if pe else 0, "registers stored inverted": "stored inverted" in lg,
           "init-1 register bits": inverted(top), "sums at LE13/LE15": sums_at(top),
           "wall s": float(re.search(r"wall ([\d.]+) s", lg)[1]) if re.search(r"wall ([\d.]+) s", lg) else None}
    print(json.dumps(rec))
