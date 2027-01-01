# conv3.py (1 Jan, X13_Y11 top-up): conv.py for the top-up builds in c10lp-rn106 (seeds >= 5000) -> routes/tA, tB
# RAM builds (ramp:sdpold, research/106-ram build cache) -> the route.json format of m9kroutes2 (m9kcodes_in.py, inhold, pool3):
# {"design": "ramp:sdpold:SITE:SEED", "build": JOB, "paths": {net#k: [[node], ...]}}; even seeds -> routes/A (measurement),
# odd -> routes/B (test).   conv.py SITE[,SITE...]
import json, os, re, sys, glob
C = "/home/kalle/claude-c10lp-workdir/c10lp-rn106/out/builds"; R = "/home/kalle/claude-c10lp-workdir/ram106-run/routes"
n = 0
for site in sys.argv[1].split(","):
    for f in glob.glob(f"{C}/c10_016__ramp-sdpold-{site}-s*__*.rcfroutes.json"):
        job = os.path.basename(f)[:-len(".rcfroutes.json")]
        if not os.path.exists(f"{C}/{job}.rbf"): continue
        seed = int(re.search(r"-s(\d+)__", job)[1]); half = "tA" if seed % 2 == 0 else "tB"
        if seed < 5000: continue
        d = json.load(open(f)); paths = {}
        for sig, bl in d["nets"].items():
            for k, b in enumerate(bl): paths[f"{sig}#{k}"] = [[x] for x in b["path"]]
        os.makedirs(f"{R}/{half}", exist_ok=True)
        json.dump({"design": f"ramp:sdpold:{site}:{seed}", "build": job, "paths": paths}, open(f"{R}/{half}/{job}.route.json", "w"))
        n += 1
print(n, "builds converted")
