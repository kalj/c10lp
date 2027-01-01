#!/usr/bin/env python3
"""hold-run/test/holdtest.py CASES.json OUT.jsonl [workers]: direct hold test (Tycho 1 Jan ~14:40, step 3), lib/rcfforce's method by hand.
Each case {name, src (a ycheck work dir), signal (the WE register), route [RCF resources, LE_BUFFER .. M4K_LEFT_CONTROL_INPUT],
move [old FF loc, new FF loc] or null}: copy src to test/work/NAME; in the back-annotated fuzz.rcf replace the signal's PORTAWE branch
resources by route (if moved: the register's location in fuzz.qsf changes, its other branches and the branches into it are dropped for
Quartus to route); ROUTING_BACK_ANNOTATION on; quartus_fit (no asm: no bitstream); 170086 in the fit output?; fresh back-annotation
(the written RCF moved aside first): is the branch exactly the route?; quartus_sta (we.tcl): hold slack and ic of signal -> porta_we_reg,
3 corners. One JSON line per case. Work dirs kept (no bitstreams in them)."""
import json, os, re, shutil, subprocess, sys, concurrent.futures as cf
Q = "/home/kalle/intelFPGA_lite/21.1/quartus/bin"; H = "/home/kalle/claude-c10lp-workdir/hold-run"
def run(w, tool, *a):
    r = subprocess.run([f"{Q}/{tool}", *a], cwd=w, capture_output=True, text=True, timeout=1800); return r.returncode, r.stdout + r.stderr
def weblock(body):  # the PORTAWE branch: (start, end) offsets of its resource lines within body
    for m in re.finditer(r"((?:\t\w+:X\d+Y\d+S0I\d+;\n)+)\tdest = \([^)]*, PORTAWE \);", body): return m.start(1), m.end(1)
def one(c):
    w = f"{H}/test/work/{c['name']}"
    if os.path.exists(w): shutil.rmtree(w)
    shutil.copytree(c["src"], w, symlinks=True)
    for f in ("fuzz.rcf.written", "sta.out", "we.out", "twin.out"):
        if os.path.exists(f"{w}/{f}"): os.remove(f"{w}/{f}")
    rcf = open(f"{w}/fuzz.rcf").read(); s = c["signal"]
    i0 = rcf.index(f"signal_name = {s} {{\n"); i1 = rcf.index("\n}", i0) + 2; blk = rcf[i0:i1]
    a, b = weblock(blk); new = "".join(f"\t{x};\n" for x in c["route"])
    if c.get("move") or c.get("solo"):
        blk = f"signal_name = {s} {{\n" + new + blk[b:blk.index("\n", b) + 1] + "}\n"   # only the WE branch kept
        rcf = rcf[:i0] + blk + rcf[i1:]
        rcf = re.sub(r"\n\n(?:\t\w+:X\d+Y\d+S0I\d+;\n)+\tdest = \( " + re.escape(s) + r", [^\n]*", "", rcf)     # branches into the register
        rcf = re.sub(r"signal_name = \S+ \{\n(?:\t\w+:X\d+Y\d+S0I\d+;\n)+\tdest = \( " + re.escape(s) + r", [^\n]*\n\}\n", "", rcf)
    if c.get("move"):
        q = open(f"{w}/fuzz.qsf").read(); old, nl = c["move"]
        assert f"set_location_assignment {old} -to \"{s}\"" in q or f"set_location_assignment {old} -to {s}\n" in q, "register location"
        lcn = "LCCOMB_" + nl[3:].rsplit("_N", 1)[0] + "_N" + str(int(nl.rsplit("_N", 1)[1]) - 1)
        assert f"{nl} -to" not in q and f"{lcn} -to" not in q, "target slot used"
        open(f"{w}/fuzz.qsf", "w").write(q.replace(f"{old} -to", f"{nl} -to", 1) if f"{old} -to \"{s}\"" in q else q.replace(f"{old} -to {s}", f"{nl} -to {s}"))
    if not (c.get("move") or c.get("solo")):
        rcf = rcf[:i0] + blk[:a] + new + blk[b:] + rcf[i1:]
    open(f"{w}/fuzz.rcf", "w").write(rcf)
    q = [l for l in open(f"{w}/fuzz.qsf") if "ROUTING_BACK_ANNOTATION" not in l]
    q += ["set_global_assignment -name ROUTING_BACK_ANNOTATION_FILE fuzz.rcf\n", "set_global_assignment -name ROUTING_BACK_ANNOTATION_MODE NORMAL\n"]
    open(f"{w}/fuzz.qsf", "w").writelines(q)
    r = {k: c.get(k) for k in ("name", "signal", "route", "move", "group", "solo")}
    rc, out = run(w, "quartus_fit", "fuzz", "-c", "fuzz"); open(f"{w}/fit.out", "w").write(out)
    r["fit_rc"] = rc; r["rcf_errors"] = len(re.findall(r"Error on line number \d+ in Routing Constraints File", out))
    r["w170086"] = [l.strip()[:220] for l in out.splitlines() if "170086" in l]
    if rc: return r
    os.replace(f"{w}/fuzz.rcf", f"{w}/fuzz.rcf.written")
    rc, out = run(w, "quartus_cdb", "fuzz", "-c", "fuzz", "--back_annotate=routing")
    if rc or not os.path.exists(f"{w}/fuzz.rcf"): r["ba"] = "failed"; return r
    got = open(f"{w}/fuzz.rcf").read(); j0 = got.find(f"signal_name = {s} {{\n"); gb = got[j0:got.index("\n}", j0) + 2] if j0 >= 0 else ""
    wb = weblock(gb); r["got"] = re.findall(r"\w+:X\d+Y\d+S0I\d+", gb[wb[0]:wb[1]]) if wb else None
    r["honoured"] = r["got"] == c["route"]
    shutil.copy(f"{H}/sta/we.tcl", w); rc, out = run(w, "quartus_sta", "-t", "we.tcl")
    r["sta"] = {}
    for l in out.splitlines():
        if l.startswith("W\t"):
            _, cor, sl, fr, to, th = (l.split("\t") + [""])[:6]
            if fr != s: continue
            ic = [float(x.split("/")[-1]) for x in th.split() if "/ic/" in x]
            k = cor.split(" Model")[0]
            if k not in r["sta"] or float(sl) < r["sta"][k][0]: r["sta"][k] = (float(sl), ic[0] if ic else None)
    return r
if __name__ == "__main__":
    cases = json.load(open(sys.argv[1])); done = set()
    if os.path.exists(sys.argv[2]): done = {json.loads(l)["name"] for l in open(sys.argv[2])}
    with cf.ThreadPoolExecutor(int(sys.argv[3]) if len(sys.argv) > 3 else 4) as ex:
        def safe(c):
            try: return one(c)
            except Exception as e: return {"name": c["name"], "group": c.get("group"), "route": c["route"], "error": repr(e)[:200]}
        for r in ex.map(lambda c: safe(c) if c["name"] not in done else None, cases):
            if r: open(sys.argv[2], "a").write(json.dumps(r) + "\n"); print(r["name"], r.get("honoured"), len(r.get("w170086", [])), r.get("sta", {}).get("Fast 1200mV 0C"), flush=True)
