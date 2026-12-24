import json, sys, collections
old = json.load(open(sys.argv[1])); new = json.load(open(sys.argv[2]))
for t in ("col", "row"):
    o, n = old[t], new[t]
    ko, kn = set(o), set(n)
    add = {k: sorted(set(n[k]) - set(o.get(k, []))) for k in kn}; add = {k: v for k, v in add.items() if v}
    lost = {k: sorted(set(o[k]) - set(n.get(k, []))) for k in ko}; lost = {k: v for k, v in lost.items() if v}
    na = sum(len(v) for v in add.values()); nl = sum(len(v) for v in lost.values())
    print(f"{t}: committed {len(ko)} keys / {sum(len(v) for v in o.values())} indices; rebuilt {len(kn)} keys / {sum(len(v) for v in n.values())} indices")
    print(f"  new keys {len(kn-ko)}, keys gone {len(ko-kn)}; indices added ('never' entries gone) {na} in {len(add)} keys; indices lost {nl} in {len(lost)} keys")
    by = collections.Counter(); [by.update({k.rsplit('|', 1)[0]: len(v)}) for k, v in add.items()]
    print("  added by source|target:", dict(by.most_common()))
    for k, v in sorted(add.items(), key=lambda kv: -len(kv[1]))[:8]: print(f"    {k}: +{v}")
