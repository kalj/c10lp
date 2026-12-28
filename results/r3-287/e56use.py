# r3-287: how many certified designs use at least one entry56 switch: a switch in the flag-on strict table
# (out/strict_switches_goald.json, C10LP_ENTRY56=1) but not in the default one (out/strict_switches_goald_default.json),
# read from each design's 'switches' record in the strictval results. Usage: e56use.py RES.json [RES2.json ...]
import json, sys, collections
def keys(p):
    t = json.load(open(p))
    return set(t) if isinstance(t, dict) else {x if isinstance(x, str) else "->".join(x[:2]) for x in t}
on, off = keys("out/strict_switches_goald.json"), keys("out/strict_switches_goald_default.json")
new = on - off
print(f"tables: flag-on {len(on)}, default {len(off)}, entry56-only {len(new)} (default-only {len(off - on)})")
for p in sys.argv[1:]:
    r = json.load(open(p)); cert = [k for k in r if r[k].get("certified")]
    use = {k: sorted(s for s in r[k].get("switches", {}) if s in new) for k in cert}
    n = [k for k in cert if use[k]]; tot = collections.Counter(s for k in n for s in use[k])
    print(f"{p}: {len(r)} designs, {len(cert)} certified, {len(n)} use >= 1 entry56 switch "
          f"({sum(len(use[k]) for k in n)} uses, {len(tot)} distinct switches)")
    print("  identical among them:", sum(1 for k in n if r[k].get("identical")), " false certificates among them:",
          sum(1 for k in n if r[k].get("false_certificate")))
