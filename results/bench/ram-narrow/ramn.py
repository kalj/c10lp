# Tycho 1 Jan 05:00 (#106, narrow / shallow RAM): ramp:sdpnWxD builds (research/106-ram 4f0299e, c10lp-rn106) through
# mapping/m9kcorpus.one, at the six positions, seeds SEED0..SEED1 (even = measure, odd = test), sizes from argv.
#   ramn.py SIZES(WxD,...) SITES(...) SEED0 SEED1      (NPAR parallel, default 8)
import os, sys, time, concurrent.futures as cf
C = "/home/kalle/claude-c10lp-workdir/c10lp-rn106"; os.chdir(C); sys.path[:0] = [C + "/mapping", C + "/lib", C + "/flow", C + "/hwtests"]
import xdev, m9kcorpus
sizes, sites = sys.argv[1].split(","), sys.argv[2].split(",")
s0, s1 = int(sys.argv[3]), int(sys.argv[4])
jobs = [xdev.Job("c10_016", f"ramp:sdpn{z}:{s}:{k}", (0, 0, 0)) for z in sizes for s in sites for k in range(s0, s1 + 1)]
st, t0 = {}, time.time()
with cf.ThreadPoolExecutor(int(os.environ.get("NPAR", "8"))) as ex:
    for i, (name, s) in enumerate(ex.map(m9kcorpus.one, jobs), 1):
        st[s] = st.get(s, 0) + 1
        if s not in ("ok", "cached"): print(name, s, flush=True)
        if i % 25 == 0: print(f"{i}/{len(jobs)} {st} {time.time() - t0:.0f} s", flush=True)
        if os.path.exists("/home/kalle/claude-c10lp-workdir/rn106-run/STOP"): print("STOP"); break
print(f"done {st} {time.time() - t0:.0f} s", flush=True)
