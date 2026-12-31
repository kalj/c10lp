# SPDX-License-Identifier: GPL-3.0-or-later
"""step 1: every released switch's code and tier -> codes.pkl {v: {u: (cells, tier)}}"""
import sys,os,json,pickle,collections
os.chdir(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))); sys.path[:0]=["lib","flow","mapping","nextpnr"]; os.environ["C10LP_GOALD"]="1"
import certify as C, switchmodel as S
m=S.Model(); st=C.Strict(m); D={}; n=collections.Counter()
for h in json.load(open("out/strict_switches_goald.json")):
    if "->" not in h: continue
    u,v=h.split("->"); b=m.bits(u,v)
    if not b: n["no cells"]+=1; continue
    t=st.status(u,v); D.setdefault(v,{})[u]=(tuple(sorted(map(tuple,b))),t); n[t[:60]]+=1
pickle.dump(D,open(os.environ["RT_DIR"]+"/codes.pkl","wb"),4); [print(k,x) for x,k in n.most_common()]
