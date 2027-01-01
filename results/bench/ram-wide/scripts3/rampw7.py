#!/usr/bin/env python3
"""rw106-run/rampw7.py (X13 Y9, Y13, Y17, seeds 20500-20699, routes wG / wH: o36e left bit 17 thin (7 holdout uses at Y9))
(rw106-run/rampw6.py (rampw5 with seeds 20300-20499, same routes wG / wH: Y13/Y17 gave bit 17 classes 5-6 measurement uses per 50 builds)
(rw106-run/rampw5.py (X13_Y9 bit 17: rampw4 at X13 Y13, Y17, seeds 20200-20299, routes wG / wH; Y1/Y5 cannot give bit 17 a third site)
(rw106-run/rampw4.py (X13 output top-up for bits 17/14/13, Tycho 1 Jan ~13:30: rampw3 at X13 Y1,Y2,Y5,Y6,Y7, seeds 20100-20199, routes wE (even, measurement) / wF (odd, held out).)
(rw106-run/rampw3.py (output top-up, Tycho 1 Jan ~12:20: rampw.py at 18 new positions, every read bit read; the output class key has y mod 4,
and rampw's Y9-Y11 gave each new read pin's class 1 site. Rows Y1-Y8 + Y12 in both columns: with Y9-Y11, 3 rows per y mod 4 value per column.
Seeds 20000-20099, routes/wC (even, measurement) and routes/wD (odd, held out). Otherwise unchanged.)
(rampw.py: #96 / #106, Tycho 1 Jan, ram-wide part 2): 36x256 RAM builds for the routes of the new data pins D9-D35 and read buffers
I0-I17, in c10lp-rw106 (81493d5) through xdev.build_one with a design added here (lib/xdev.py unchanged).

  ramp:sdpw36:SITE:SEED   simple dual port 36 x 256, dual old (as ramp:sdpold, 9 -> 36 bits). Registers a[7:0] (read address), w[7:0] (write
    address), d[35:0], we in one shift register from pin A, each in a slot of a real LAB drawn from SEED within +-6 columns / +-8 rows of the
    site (xdev's ramp rule; 53 registers). Each read bit q[k] taken by a register s[k] of its own, placed from SEED as xdev's sdpoldq (half in
    the block's row, the others to 4 rows away, to 12 columns away), so every buffer's onward path varies (Tycho: the "third cell").
    In a fifth of the builds (drawn from SEED) a random third of the read bits (12) is left unread: no s[k]. Contents xdev.rom_words("r<SEED>").
  Positions: the six ready sites. Seeds 10000-10399 per position, interleaved by seed over the positions.
  Per build (locally): RBF, rcfroutes.json, and a route.json for the c5 chain (conv3.py's form) in routes/wA (even seeds, measurement) or
  routes/wB (odd, held out); "unread" list in rampw_meta.json.

  rampw.py run FIRST COUNT   (jobs FIRST..FIRST+COUNT-1 of the interleaved list; NPAR parallel; STOP file in rw106-run = stop)
"""
import os, sys, re, json, shutil, time, random, concurrent.futures as cf
C = "/home/kalle/claude-c10lp-workdir/c10lp-rw106"; R = "/home/kalle/claude-c10lp-workdir/rw106-run"
os.chdir(C); sys.path[:0] = [C + "/mapping", C + "/lib", C + "/flow", C + "/hwtests"]
import xdev, m9kcorpus
import rcfforce as F

OUT = m9kcorpus.OUT
SITES = [f"X13_Y{y}" for y in (9, 13, 17)]   # rampw7: bit 17 holdout uses at Y9 (C4_X12_Y5_N0_I18: 7 of 10) + Y13/Y17 for the C4 I6 class
SEEDS = range(20500, 20700)
W, D, NA = 36, 256, 8
_verilog, _extra, _qsf = xdev.verilog, xdev.extra_files, xdev.qsf


def parse(design):
    _, mode, site, seed = design.split(":")
    return site, int(seed)


def unread(site, seed):
    return []                                          # rampw3: every read bit read


def verilog(job):
    if not job.design.startswith("ramp:sdpw36:"):
        return _verilog(job)
    site, seed = parse(job.design)
    fam = xdev.DEVICES[job.dev][0]
    read = [k for k in range(W) if k not in unread(site, seed)]
    sregs = "".join(f"  (* keep *) reg s{k} = 0;\n  always @(posedge B) s{k} <= q[{k}];\n" for k in read)
    return f"""module fuzz_top(input wire A, B, C, D, output wire Q);
  (* keep *) reg [{NA - 1}:0] a = 0;
  (* keep *) reg [{NA - 1}:0] w = 0;
  (* keep *) reg [{W - 1}:0] d = 0;
  (* keep *) reg we = 0;
  always @(posedge B) {{we, d, w, a}} <= {{d, w, a, A}};
  wire [{W - 1}:0] q;
  altsyncram #(.operation_mode("DUAL_PORT"), .read_during_write_mode_mixed_ports("OLD_DATA"), .width_b({W}), .widthad_b({NA}), .numwords_b({D}),
    .outdata_reg_b("UNREGISTERED"), .address_reg_b("CLOCK0"), .width_a({W}), .widthad_a({NA}), .numwords_a({D}), .lpm_type("altsyncram"),
    .ram_block_type("M9K"), .outdata_reg_a("UNREGISTERED"), .init_file("rom.mif"), .intended_device_family("{fam}")) u (
    .clock0(B), .address_a(w), .wren_a(we), .data_a(d), .address_b(a), .q_b(q));
{sregs}  assign Q = {' ^ '.join(f's{k}' for k in read)} ^ we;
endmodule
"""


def extra_files(job):
    if not job.design.startswith("ramp:sdpw36:"):
        return _extra(job)
    site, seed = parse(job.design)
    return {"rom.mif": xdev.rom_mif(xdev.rom_words(f"r{seed}", W, D), W)}


def qsf(job):
    if not job.design.startswith("ramp:sdpw36:"):
        return _qsf(job)
    site, seed = parse(job.design)
    # the common part (device, pins, settings) from xdev's ramp qsf, without its register and block placement
    base = _qsf(xdev.Job(job.dev, f"ramp:sdpold:{site}:{seed}", job.loc, job.pins))
    L = [x for x in base.splitlines() if not x.startswith("set_location_assignment FF_") and "M9K_" not in x]
    sx, sy = (int(v) for v in site[1:].split("_Y"))
    near = sorted(xy for xy in xdev._real_labs() if abs(xy[0] - sx) <= 6 and abs(xy[1] - sy) <= 8)
    regs = [f"a[{i}]" for i in range(NA)] + [f"w[{i}]" for i in range(NA)] + [f"d[{i}]" for i in range(W)] + ["we"]
    slots = random.Random(f"rampw:{site}:{seed}").sample([(x, y, n) for x, y in near for n in range(16)], len(regs))
    L.append(f'set_location_assignment M9K_{site}_N0 -to "u"')
    for r, (x, y, n) in zip(regs, slots):
        L.append(f'set_location_assignment FF_X{x}_Y{y}_N{2 * n + 1} -to "{r}"')
    pick, taken = random.Random(f"rampw:q:{site}:{seed}"), set(slots)
    labs = sorted(xy for xy in xdev._real_labs() if abs(xy[0] - sx) <= 12 and abs(xy[1] - sy) <= 4)
    row = [xy for xy in labs if xy[1] == sy]
    gone = unread(site, seed)
    for k in range(W):
        while (at := (*pick.choice(row if row and pick.random() < .5 else labs), pick.randrange(16))) in taken:
            pass
        taken.add(at)
        if k not in gone:
            L.append(f'set_location_assignment FF_X{at[0]}_Y{at[1]}_N{2 * at[2] + 1} -to "s{k}"')
    return "\n".join(L) + "\n"


xdev.verilog, xdev.extra_files, xdev.qsf = verilog, extra_files, qsf


def jobs():
    return [xdev.Job("c10_016", f"ramp:sdpw36:{site}:{seed}", (0, 0, 0)) for seed in SEEDS for site in SITES]


def one(job):
    rp = xdev.bfile(OUT, job.name, ".rcfroutes.json")
    os.makedirs(os.path.dirname(rp), exist_ok=True)
    site, seed = parse(job.design)
    half = R + "/routes/" + ("wG" if seed % 2 == 0 else "wH")
    if not os.path.exists(rp):
        t0 = time.time()
        m = xdev.build_one(job, OUT, True)
        work = os.path.join(OUT, "work", job.name)
        if not m.get("ok"):
            if os.path.exists(os.path.join(work, "failed.log")):
                shutil.copy2(os.path.join(work, "failed.log"), xdev.bfile(OUT, job.name, ".failed.log"))
            shutil.rmtree(work, ignore_errors=True)
            return job.name, "build failed: " + str(m.get("error", ""))[:200], time.time() - t0
        rc, o = F.run(work, "--back_annotate=routing")
        if rc:
            shutil.rmtree(work, ignore_errors=True)
            return job.name, "back-annotation failed", time.time() - t0
        nets = {sig: [{"path": p, "dest": list(dd)} for p, dd in bl]
                for sig, bl in F.branches(open(os.path.join(work, "fuzz.rcf")).read()).items()}
        json.dump({"job": job.name, "nets": nets}, open(rp, "w"), indent=0)
        shutil.rmtree(work, ignore_errors=True)
        st = "ok"
    else:
        st, t0 = "cached", time.time()
    d = json.load(open(rp)); paths = {}
    for sig, bl in d["nets"].items():
        for k, b in enumerate(bl):
            paths[f"{sig}#{k}"] = [[x] for x in b["path"]]
    os.makedirs(half, exist_ok=True)
    json.dump({"design": job.design, "build": job.name, "paths": paths, "unread": unread(site, seed)},
              open(f"{half}/{job.name}.route.json", "w"))
    return job.name, st, time.time() - t0


if __name__ == "__main__":
    js = jobs()
    if sys.argv[1] == "plan":
        for j in js[:20]:
            print(j.name, unread(*parse(j.design)))
        print(len(js), "jobs;", sum(bool(unread(*parse(j.design))) for j in js), "with unread bits", file=sys.stderr)
        sys.exit(0)
    a, n = int(sys.argv[2]), int(sys.argv[3])
    js = js[a:a + n]
    st, t0 = {}, time.time()
    with cf.ThreadPoolExecutor(int(os.environ.get("NPAR", "12"))) as ex:
        for i, (name, s, dt) in enumerate(ex.map(one, js), 1):
            st[s[:20]] = st.get(s[:20], 0) + 1
            print(f"{i} {name} {s} {dt:.0f} s", flush=True)
            if os.path.exists(R + "/STOP"):
                print("STOP"); break
    print(f"done {st} {time.time() - t0:.0f} s", flush=True)
