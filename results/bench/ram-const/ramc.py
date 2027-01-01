#!/usr/bin/env python3
"""rk106-run/ramc.py (#106, Tycho 1 Jan 10:00): how Quartus builds a RAM whose data input has a constant bit.

Builds in c10lp-rk106 (81493d5) through xdev.build_one, with a design added here (lib/xdev.py unchanged):
  ramp:cst{W}x{D}_{PINS}_{C}:SITE:SEED
    = xdev's ramp:sdpn{W}x{D}:SITE:SEED (dual old, all inputs from the 28 placed registers, placement from SEED),
      with data pin k tied:  PINS = "k3c0" (D3 = 1'b0), "k3c1" (D3 = 1'b1), "k0c0k8c1" (two pins), or "k3r0" (D3 from its register,
      as in the partner, with contents forced as below).
    C = "n": contents xdev's r7 (random; the column of a tied pin not constant) | "f": contents r7 with the tied column(s) set to the
      constant (for "k3r0": column 3 set to 0), so that Quartus could drop the column.
  The partner of a build with C = "n" is the plain ramp:sdpn{W}x{D}:SITE:SEED; of C = "f" the "r" build with the same forced contents.
Per build it keeps (locally, out/builds/): the RBF, rcfroutes.json (as m9kcorpus.one), and the fitter / analysis reports (.fit.rpt,
.map.rpt) for the port / width / block counts.  Prints one line per build; STOP file = stop.

  ramc.py plan                       -> the job list (names) only
  ramc.py run [N]                    -> build (NPAR parallel, default 12); N = only the first N jobs of the list
"""
import os, sys, re, json, shutil, time, concurrent.futures as cf
C = "/home/kalle/claude-c10lp-workdir/c10lp-rk106"; R = "/home/kalle/claude-c10lp-workdir/rk106-run"
os.chdir(C); sys.path[:0] = [C + "/mapping", C + "/lib", C + "/flow", C + "/hwtests"]
import xdev, m9kcorpus
import rcfforce as F

OUT = m9kcorpus.OUT
SITES = ["X13_Y9", "X25_Y10"]; SEEDS = [9100, 9101, 9102]; SIZES = [(9, 512), (9, 32)]
KS = [0, 2, 3, 8]
_verilog, _extra, _qsf, _name = xdev.verilog, xdev.extra_files, xdev.qsf, xdev.Job.name


def parse(design):
    _, mode, site, seed = design.split(":")
    wd, pins, c = mode[3:].split("_")
    w, d = (int(v) for v in wd.split("x"))
    tie = {int(k): v for k, v in re.findall(r"k(\d)([cr][01])", pins)}
    return w, d, tie, c, site, seed


def base(job):
    w, d, tie, c, site, seed = parse(job.design)
    return xdev.Job(job.dev, f"ramp:sdpn{w}x{d}:{site}:{seed}", job.loc, job.pins)


def verilog(job):
    if not job.design.startswith("ramp:cst"):
        return _verilog(job)
    w, d, tie, c, site, seed = parse(job.design)
    v = _verilog(base(job))
    old = f".data_a(d[{w - 1}:0])"
    assert old in v, "data port not as expected"
    bits = [f"1'b{tie[k][1]}" if k in tie and tie[k][0] == "c" else f"d[{k}]" for k in range(w - 1, -1, -1)]
    return v.replace(old, ".data_a({" + ", ".join(bits) + "})")


def extra_files(job):
    if not job.design.startswith("ramp:cst"):
        return _extra(job)
    w, d, tie, c, site, seed = parse(job.design)
    words = xdev.rom_words("r7", w, d)
    if c == "f":
        for k, (kind, val) in tie.items():
            words = [(x | 1 << k) if val == "1" else (x & ~(1 << k)) for x in words]
    return {"rom.mif": xdev.rom_mif(words, w)}


def qsf(job):
    return _qsf(base(job) if job.design.startswith("ramp:cst") else job)


xdev.verilog, xdev.extra_files, xdev.qsf = verilog, extra_files, qsf


def jobs():
    out = []
    for w, d in SIZES:
        for site in SITES:
            for seed in SEEDS:
                js = [f"ramp:sdpn{w}x{d}:{site}:{seed}"]
                js += [f"ramp:cst{w}x{d}_k{k}c{v}_n:{site}:{seed}" for k in KS for v in (0, 1)]
                js += [f"ramp:cst{w}x{d}_k0c0k8c1_n:{site}:{seed}"]
                js += [f"ramp:cst{w}x{d}_k{k}{t}{v}_f:{site}:{seed}" for k in KS for v in (0, 1) for t in "cr"]
                out += js
    return [xdev.Job("c10_016", j, (0, 0, 0)) for j in out]


def one(job):
    rp = xdev.bfile(OUT, job.name, ".rcfroutes.json")
    os.makedirs(os.path.dirname(rp), exist_ok=True)
    if os.path.exists(rp):
        return job.name, "cached", 0
    t0 = time.time()
    m = xdev.build_one(job, OUT, True)
    work = os.path.join(OUT, "work", job.name)
    if not m.get("ok"):
        for f in ("failed.log",):
            if os.path.exists(os.path.join(work, f)):
                shutil.copy2(os.path.join(work, f), xdev.bfile(OUT, job.name, ".failed.log"))
        shutil.rmtree(work, ignore_errors=True)
        return job.name, "build failed", time.time() - t0
    for ext in ("fit.rpt", "map.rpt"):
        p = os.path.join(work, "output_files", "fuzz." + ext)
        if os.path.exists(p):
            shutil.copy2(p, xdev.bfile(OUT, job.name, "." + ext))
    rc, o = F.run(work, "--back_annotate=routing")
    if rc:
        shutil.rmtree(work, ignore_errors=True)
        return job.name, "back-annotation failed", time.time() - t0
    nets = {sig: [{"path": p, "dest": list(dd)} for p, dd in bl]
            for sig, bl in F.branches(open(os.path.join(work, "fuzz.rcf")).read()).items()}
    json.dump({"job": job.name, "nets": nets}, open(rp, "w"), indent=0)
    shutil.rmtree(work, ignore_errors=True)
    return job.name, "ok", time.time() - t0


if __name__ == "__main__":
    js = jobs()
    if sys.argv[1] == "plan":
        for j in js:
            print(j.name)
        print(len(js), "jobs", file=sys.stderr)
        sys.exit(0)
    if len(sys.argv) > 2:
        js = js[:int(sys.argv[2])]
    st, t0 = {}, time.time()
    with cf.ThreadPoolExecutor(int(os.environ.get("NPAR", "12"))) as ex:
        for i, (name, s, dt) in enumerate(ex.map(one, js), 1):
            st[s] = st.get(s, 0) + 1
            print(f"{name} {s} {dt:.0f} s", flush=True)
            if i % 20 == 0:
                print(f"{i}/{len(js)} {st} {time.time() - t0:.0f} s", flush=True)
            if os.path.exists(R + "/STOP"):
                print("STOP"); break
    print(f"done {st} {time.time() - t0:.0f} s", flush=True)
