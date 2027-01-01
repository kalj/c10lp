# RAM builds (ramp:sdpold, research/106-ram build cache) -> the route.json format of m9kroutes2 (m9kcodes_in.py, inhold, pool3):
# {"design": "ramp:sdpold:SITE:SEED", "build": JOB, "paths": {net#k: [[node], ...]}}; even seeds -> routes/A (measurement),
# odd -> routes/B (test).   conv.py SITE[,SITE...]
import json, os, re, sys, glob
C = "/home/kalle/claude-c10lp-workdir/c10lp-ram106/out/builds"; R = "/home/kalle/claude-c10lp-workdir/ram106-run/routes"
n = 0; MODE = os.environ.get("RAMP_MODE", "sdpold")   # conv2: sdpoldq too
for site in sys.argv[1].split(","):
    for f in glob.glob(f"{C}/c10_016__ramp-{MODE}-{site}-s*__*.rcfroutes.json"):
        job = os.path.basename(f)[:-len(".rcfroutes.json")]
        if not os.path.exists(f"{C}/{job}.rbf"): continue
        seed = int(re.search(r"-s(\d+)__", job)[1]); half = "A" if seed % 2 == 0 else "B"
        d = json.load(open(f)); paths = {}
        for sig, bl in d["nets"].items():
            for k, b in enumerate(bl): paths[f"{sig}#{k}"] = [[x] for x in b["path"]]
        os.makedirs(f"{R}/{half}", exist_ok=True)
        json.dump({"design": f"ramp:{MODE}:{site}:{seed}", "build": job, "paths": paths}, open(f"{R}/{half}/{job}.route.json", "w"))
        n += 1
print(n, "builds converted")
