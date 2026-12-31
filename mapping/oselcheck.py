#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""#74: are the stray source-column cells of the LE_BUFFER -> C4 class codes the LE's own output-select cells?  (31 Dec: yes, about 1,020)

  oselcheck.py entry_candidates.json.gz [...]"""
import collections
import gzip
import json
import re
import sys

sys.path[:0]=["lib","flow","mapping","nextpnr"]
import lutpos
osel=json.load(open("data/le_output_select.json")); print("frames",osel["frames"])
def own(x,y,n):
    g0,glo,gbit=lutpos.le_base(lutpos._predict_phys(x,y,n)); odd=(n//2)%2
    out={}
    for w,fr in osel["frames"].items(): out[(g0+fr,glo+odd,gbit)]="osel "+w
    for b in (0,1): out.setdefault((g0+8,glo+(odd^b),gbit),"osel2")
    return out
c=collections.Counter(); left=[]; ctl=collections.Counter()
for f in sys.argv[1:]:
  for h,e in json.load(gzip.open(f,"rt"))["hops"].items():
    m=re.match(r"LE_BUFFER_X(\d+)_Y(\d+)_N0_I(\d+)->C4",h)
    if not m or not e.get("class code"): continue
    x,y,b=map(int,m.groups()); cc=[tuple(q) for q in e["class code"]]
    try: o=own(x,y,(b//2)*2); o2=own(x,y,((b//2+3)%16)*2)      # control: another LE of the same LAB
    except (KeyError,ValueError): c["no LE position"]+=1; continue
    hit=[q for q in cc if q in o]; ctl["other LE's cells hit"]+=any(q in o2 for q in cc)
    rest=[q for q in cc if q not in o]
    ok=rest and max(q[0] for q in rest)-min(q[0] for q in rest)<=3
    c[(f,e["verdict"],"osel: "+(o[hit[0]] if hit else "none"),b%2,"rest fits" if ok else "rest wide")]+=1
    if not ok: left.append((h,cc,e["verdict"]))
for k,v in sorted(c.items(),key=str): print(v,k)
print(dict(ctl)); print("still wide:",len(left)); [print("  ",l) for l in left[:12]]
