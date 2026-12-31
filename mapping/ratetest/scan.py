# SPDX-License-Identifier: GPL-3.0-or-later
"""step 2: per corpus build and routed hop w->v, which cells of v's codes are set.  scan.py N|all JOBS OUT.pkl -> {(w,v): [n, [set per cell of v]]}"""
import sys,os,json,pickle,collections,time,mmap
from concurrent.futures import ProcessPoolExecutor
L=os.environ["RT_DIR"]+"/"; C=os.environ["RT_CORPUS"].rstrip("/")+"/"
def init():
    global V
    V={v:[(32+f*255+b,p) for f,b,p in cs] for v,cs in pickle.load(open(os.environ.get("RT_CELLS",L+"cells.pkl"),"rb")).items()}
def part(names):
    out={}; bad=0
    for nm in names:
        try: d=json.load(open(C+nm+".route.json")); r=open(C+nm+".rbf","rb").read()
        except Exception: bad+=1; continue
        drv=collections.defaultdict(set)
        for p in (d.get("paths") or {}).values():
            ns=[x[0] for x in p if isinstance(x,list) and x and isinstance(x[0],str)]
            for a,b in zip(ns,ns[1:]):
                if b in V: drv[b].add(a)
        for v,us in drv.items():
            if len(us)!=1: bad+=0; k=("*two",v)
            else: k=(next(iter(us)),v)
            e=out.get(k)
            if e is None: e=out[k]=[0]+[0]*len(V[v])+[nm]
            e[0]+=1
            for i,(o,p) in enumerate(V[v]): e[i+1]+=r[o]>>p&1
    return out,bad,len(names)
if __name__=="__main__":
    t=time.time(); D=pickle.load(open(L+"codes.pkl","rb"))
    if not os.path.exists(L+"cells.pkl"): pickle.dump({v:sorted({c for cs,_ in d.values() for c in cs}) for v,d in D.items()},open(L+"cells.pkl","wb"),4)
    del D
    names=sorted(f[:-11] for f in os.listdir(C) if f.endswith(".route.json"))
    if sys.argv[1]!="all": k=int(sys.argv[1]); names=names[::max(1,len(names)//k)][:k]
    tot={}; bad=n=0; ch=[names[i:i+250] for i in range(0,len(names),250)]
    with ProcessPoolExecutor(int(sys.argv[2]),initializer=init) as ex:
        for o,b,k in ex.map(part,ch):
            bad+=b; n+=k
            for key,e in o.items():
                t0=tot.get(key)
                if t0 is None: tot[key]=e
                else:
                    for i in range(len(e)-1): t0[i]+=e[i]
    pickle.dump({"cells":pickle.load(open(os.environ.get("RT_CELLS",L+"cells.pkl"),"rb")),"hops":tot,"builds":n-bad},open(sys.argv[3],"wb"),4)
    print(n,"builds",bad,"unreadable",len(tot),"hops",round(time.time()-t),"s")
