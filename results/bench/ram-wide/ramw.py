#!/usr/bin/env python3
"""rw106-run/ramw.py (#96 / #106, Tycho 1 Jan 10:10, part 1): how Quartus builds RAMs wider than 9 bits.

Builds in c10lp-rw106 (81493d5) through xdev.build_one with designs added here (lib/xdev.py unchanged):
  ramw:{W}x{D}_{V}:SITE:SEED
    V = "p": simple dual port, dual old (altsyncram DUAL_PORT, OLD_DATA), one clock; write address w, data d (W bits), write enable we and
      read address a in a shift register from pin A (as xdev's ramp), d[0..8], a, w, we placed from SEED exactly as ramp:sdpn9x256 (xdev.qsf);
      contents xdev.rom_words("r7", W, D).
    V = "f{w}.{b}": as "p" with logical bit b of word w of the contents flipped (the contents control).
    V = "2r": the same memory inferred from Verilog (reg [W-1:0] mem [0:D-1], ram_init_file), written at w, read at a AND at a second
      address c (another 9-bit register in the chain), both reads registered: does Quartus make two blocks, and how does it name them.
  The 256x9 partner of each size is ramw:9x256_p with the same SEED (same placement, same registers a/w/d[0..8]/we).
Keeps per build (locally, out/builds/): RBF, rcfroutes.json, fit/map reports.

  ramw.py plan | run [N]          (NPAR parallel, default 16; STOP file in rw106-run = stop)
"""
import os, sys, re, json, shutil, time, random, concurrent.futures as cf
C = "/home/kalle/claude-c10lp-workdir/c10lp-rw106"; R = "/home/kalle/claude-c10lp-workdir/rw106-run"
os.chdir(C); sys.path[:0] = [C + "/mapping", C + "/lib", C + "/flow", C + "/hwtests"]
import xdev, m9kcorpus
import rcfforce as F

OUT = m9kcorpus.OUT
SIZES = [(10, 256), (16, 256), (18, 256), (18, 32), (20, 256), (32, 256), (36, 256), (32, 32), (36, 32), (32, 16)]
SITES = ["X13_Y9", "X25_Y10"]; SEEDS = [9200, 9201, 9202]
FLIPS = 20; FLIP_SITE, FLIP_SEED = "X13_Y9", 9200
_verilog, _extra, _qsf = xdev.verilog, xdev.extra_files, xdev.qsf


def parse(design):
    _, mode, site, seed = design.split(":")
    wd, v = mode.split("_", 1)
    w, d = (int(x) for x in wd.split("x"))
    return w, d, v, site, int(seed)


def words(job):
    w, d, v, site, seed = parse(job.design)
    ws = xdev.rom_words("r7", w, d)
    if v.startswith("f"):
        a, b = (int(x) for x in v[1:].split("."))
        ws[a] ^= 1 << b
    return ws


def verilog(job):
    if not job.design.startswith("ramw:"):
        return _verilog(job)
    w, d, v, site, seed = parse(job.design)
    na = d.bit_length() - 1
    fam = xdev.DEVICES[job.dev][0]
    head = f"""module fuzz_top(input wire A, B, C, D, output wire Q);
  (* keep *) reg [8:0] a = 0;
  (* keep *) reg [8:0] w = 0;
  (* keep *) reg [{w - 1}:0] d = 0;
  (* keep *) reg we = 0;
"""
    if v == "2r":
        return head + f"""  (* keep *) reg [8:0] c = 0;
  always @(posedge B) {{c, we, d, w, a}} <= {{we, d, w, a, A}};
  (* ram_init_file = "rom.mif" *) reg [{w - 1}:0] mem [0:{d - 1}];
  reg [{w - 1}:0] q1, q2;
  always @(posedge B) begin
    if (we) mem[w[{na - 1}:0]] <= d;
    q1 <= mem[a[{na - 1}:0]];
    q2 <= mem[c[{na - 1}:0]];
  end
  assign Q = ^q1 ^ ^q2 ^ we;
endmodule
"""
    return head + f"""  always @(posedge B) {{we, d, w, a}} <= {{d, w, a, A}};
  wire [{w - 1}:0] q;
  altsyncram #(.operation_mode("DUAL_PORT"), .read_during_write_mode_mixed_ports("OLD_DATA"), .width_b({w}), .widthad_b({na}), .numwords_b({d}),
    .outdata_reg_b("UNREGISTERED"), .address_reg_b("CLOCK0"), .width_a({w}), .widthad_a({na}), .numwords_a({d}), .lpm_type("altsyncram"),
    .ram_block_type("M9K"), .outdata_reg_a("UNREGISTERED"), .init_file("rom.mif"), .intended_device_family("{fam}")) u (
    .clock0(B), .address_a(w[{na - 1}:0]), .wren_a(we), .data_a(d), .address_b(a[{na - 1}:0]), .q_b(q));
  assign Q = ^q ^ we;
endmodule
"""


def extra_files(job):
    if not job.design.startswith("ramw:"):
        return _extra(job)
    w = parse(job.design)[0]
    return {"rom.mif": xdev.rom_mif(words(job), w)}


def qsf(job):
    if not job.design.startswith("ramw:"):
        return _qsf(job)
    w, d, v, site, seed = parse(job.design)
    q = _qsf(xdev.Job(job.dev, f"ramp:sdpn9x256:{site}:{seed}", job.loc, job.pins))
    if v == "2r":           # xdev turns inference off (AUTO_RAM_RECOGNITION OFF): with it the memory came out as 1,144 registers
        assert "AUTO_RAM_RECOGNITION OFF" in q
        q = q.replace("AUTO_RAM_RECOGNITION OFF", "AUTO_RAM_RECOGNITION ON")
    return q


xdev.verilog, xdev.extra_files, xdev.qsf = verilog, extra_files, qsf


def flips(w, d):
    """20 distinct (word, bit) of the logical memory, from a fixed seed per size"""
    r, out = random.Random(f"flip:{w}x{d}"), []
    while len(out) < FLIPS:
        x = (r.randrange(d), r.randrange(w))
        if x not in out:
            out.append(x)
    return out


def jobs():
    out = []
    for site in SITES:
        for seed in SEEDS:
            out += [f"ramw:9x256_p:{site}:{seed}"] + [f"ramw:{w}x{d}_p:{site}:{seed}" for w, d in SIZES] + [f"ramw:32x32_2r:{site}:{seed}"]
    for w, d in SIZES:
        out += [f"ramw:{w}x{d}_f{a}.{b}:{FLIP_SITE}:{FLIP_SEED}" for a, b in flips(w, d)]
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
        if os.path.exists(os.path.join(work, "failed.log")):
            shutil.copy2(os.path.join(work, "failed.log"), xdev.bfile(OUT, job.name, ".failed.log"))
        shutil.rmtree(work, ignore_errors=True)
        return job.name, "build failed: " + str(m.get("error", ""))[:200], time.time() - t0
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
    with cf.ThreadPoolExecutor(int(os.environ.get("NPAR", "16"))) as ex:
        for i, (name, s, dt) in enumerate(ex.map(one, js), 1):
            st[s[:20]] = st.get(s[:20], 0) + 1
            print(f"{name} {s} {dt:.0f} s", flush=True)
            if os.path.exists(R + "/STOP"):
                print("STOP"); break
    print(f"done {st} {time.time() - t0:.0f} s", flush=True)
