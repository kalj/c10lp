# timed-out designs: which nextpnr log hit the safety timeout, router progress in it, and whether the other seed routed
import json, re, sys, os
W = "/home/kalle/claude-c10lp-workdir"
for side, wt in (("old", "c10lp-rom"), ("new", "c10lp-rom2")):
    d = json.load(open(f"{W}/rompair-run/res_m_{side}.json"))
    for k, r in sorted(d.items()):
        if r["certified"] or "safety timeout" not in r.get("why", ""): continue
        lg = re.search(r"\((npnr_\S+?)\)", r["why"])[1]
        o = f"{W}/{wt}/out/"
        t = open(o + lg).read()
        rows = re.findall(r"^Info:\s+(\d+) \|\s+(\d+)\s+(\d+) \|.*\|\s+(\d+)\|\s+([\d.]+)\s+([\d.]+)\|", t, re.M)
        router = "router2" if "Running router2" in t or "router2" in t[:2000] else "router1"
        others = sorted(f for f in os.listdir(o) if f.startswith(f"npnr_{k}.log.") and f != lg)
        oth = {f.rsplit(".", 1)[1]: ("routed" if "Routing complete" in open(o + f).read() else "failed" if "ERROR" in open(o + f).read() else "?") for f in others}
        last = rows[-1] if rows else None
        print(side, k, r["site"], lg.rsplit(".", 1)[1], f"arcs={re.search(r'Routing (\d+) arcs', t)[1] if 'Routing ' in t else '?'}",
              f"iter={last[0]} remaining={last[3]} total_s={last[5]}" if last else "no router rows", "others:", oth)
