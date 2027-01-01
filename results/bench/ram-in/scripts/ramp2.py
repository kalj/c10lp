# Tycho 31 Dec (#106, RAM inputs, step A): rebuild his ramp:sdpold builds here, same generator (research/106-ram ae005aa,
# c10lp-ram106) and seeds 200-499, through mapping/m9kcorpus.one (Quartus build + routing back-annotation -> .rcfroutes.json in the
# build cache out/builds/).   ramp.py SITE[,SITE...] [SEED0 SEED1]   (NPAR parallel, default 16)
import os, sys, json, time, concurrent.futures as cf
C = "/home/kalle/claude-c10lp-workdir/c10lp-ram106"; os.chdir(C); sys.path[:0] = [C + "/mapping", C + "/lib", C + "/flow", C + "/hwtests"]
import xdev, m9kcorpus
MODE = os.environ.get("RAMP_MODE", "sdpold")   # ramp2: sdpoldq (Tycho 1 Jan, 0294b86)
sites = sys.argv[1].split(","); s0, s1 = (int(sys.argv[2]), int(sys.argv[3])) if len(sys.argv) > 3 else (200, 499)
jobs = [xdev.Job("c10_016", f"ramp:{MODE}:{s}:{k}", (0, 0, 0)) for s in sites for k in range(s0, s1 + 1)]
st, t0 = {}, time.time()
with cf.ThreadPoolExecutor(int(os.environ.get("NPAR", "16"))) as ex:
    for i, (name, s) in enumerate(ex.map(m9kcorpus.one, jobs), 1):
        st[s] = st.get(s, 0) + 1
        if s not in ("ok", "cached"): print(name, s, flush=True)
        if i % 50 == 0: print(f"{i}/{len(jobs)} {st} {time.time() - t0:.0f} s", flush=True)
        if os.path.exists("/home/kalle/claude-c10lp-workdir/ram106-run/STOP"): print("STOP"); break
print(f"done {st} {time.time() - t0:.0f} s", flush=True)
