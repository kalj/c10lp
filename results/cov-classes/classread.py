import sys,json,os,collections,time,random,glob,gzip,re
from multiprocessing import Pool
sys.path[:0]=["lib","flow","mapping"]
import classsolve as CS, basegen as B, switchmodel as S, muxanalyse as MA, lutpos
t0=time.time(); ix=CS.load_index(); anc={(x,y):(f0,l0) for (x,y),f0,l0 in B.labs()}; M=S.Model(); ROW=CS.ROW
NMAX=int(os.environ.get("NMAX","24")); random.seed(5)
R=json.load(open(sys.argv[1])); truth={}
for d in R.values():
    for h,v in d.items():
        o=[set(map(tuple,x)) for x in v.get("observations",[])]
        if len(o)>=4: truth[tuple(h.split("->"))]=(all(set(map(tuple,v["code"]))<=x for x in o),frozenset(tuple(c) for c in v["code"]))
obs=set(); ins=collections.defaultdict(set)
for f in glob.glob("docs/goal_d/existence*.json*"):
    for h in json.load(gzip.open(f) if f.endswith(".gz") else open(f)).get("exists",[]):
        u,v=h.split("->"); ins[v].add(u); obs.add((u,v))
st={tuple(h.split("->")) for h in json.load(open("out/strict_switches_goald.json"))}; gap=obs-st
key=lambda h: CS.key_of(h[0],h[1],anc,MA)
gk=collections.defaultdict(list)
for h in gap: 
    k=key(h)
    if k: gk[k].append(h)
tk=collections.defaultdict(list)
for h in truth: tk[key(h)].append(h)
# uses of every wanted class: (build, hop)
uses=collections.defaultdict(list); kc={}
for b,hs in enumerate(ix["hops"]):
    for h in hs:
        k=kc.get(h,0)
        if k==0: k=kc[h]=key(h)
        if k in gk or k in tk: uses[k].append((b,h))
print("classes wanted",len(gk),"gap,",len(tk),"probed; with uses here",sum(k in uses for k in gk),sum(k in uses for k in tk),round(time.time()-t0),"s",flush=True)
def cells(u,v):
    b=M.bits(u,v); return None if b is None else frozenset(f*ROW+i+lutpos.PLANE_START[p] for f,i,p in b)
_pool={}
def pool(v):
    if v not in _pool:
        s=set()
        for u in ins[v]: s|=cells(u,v) or set()
        _pool[v]=frozenset(s)
    return _pool[v]
def one(k):
    us=uses[k]
    # spread over positions and over different designs
    by=collections.defaultdict(list)
    for x in us: by[x[1]].append(x)
    for x in by.values(): random.Random(1).shuffle(x)
    pick=[]; i=0
    while len(pick)<min(NMAX,len(us)):
        for x in by.values():
            if i<len(x) and len(pick)<NMAX: pick.append(x[i])
        i+=1
    res=collections.Counter(); good=set(); gb=set()
    for b,(u,v) in pick:
        code=None
        if k in tk:
            f0,l0=CS.vanchor(*CS.parse(v)[1:3],anc); code=frozenset((f0+a)*ROW+l0+c for a,c in truth[tk[k][0]][1])
        else: code=cells(u,v)
        if not code: res["no code"]+=1; continue
        hs=ix["hops"][b]
        if sum(h[1]==v for h in hs)!=1: res["skip"]+=1; continue
        s=set(ix["cells"][b].tolist()); rd=(pool(v)|code)&s
        if not code<=s: res["missing"]+=1; continue
        claim=set(); near=0; f0,l0=CS.vanchor(*CS.parse(v)[1:3],anc); x0,y0=CS.parse(v)[1:3]
        for h in hs:
            if h[1]==v: continue
            p=CS.parse(h[1]); 
            if abs(p[1]-x0)>6 or abs(p[2]-y0)>6: continue
            c=cells(*h)
            if c is None: near+=1
            else: claim|=c
        if code&claim: res["shared"]+=1; continue
        if (rd-claim)-code: res["extra"]+=1; continue
        res["equal, unpriced near" if near else "equal"]+=1; good.add((u,v)); gb.add(ix["names"][b].split("__")[0])
    return k,dict(res),len(good),len(gb)
if __name__=="__main__":
    ks=[k for k in uses if k in tk]; gs=[k for k in uses if k in gk and k not in tk]
    lim=int(os.environ.get("LIMIT","0")); 
    if lim: gs=random.sample(sorted(gs,key=str),min(lim,len(gs)))
    with Pool(14) as P: out=P.map(one,ks+gs,chunksize=32)
    print("read",round(time.time()-t0),"s"); O={k:(r,p,b) for k,r,p,b in out}
    def verdict(r,p,b):
        if r.get("missing") or r.get("extra"): return "rejected"
        e=r.get("equal",0)+r.get("equal, unpriced near",0)
        return "no reading" if not e else f"equal at {min(p,3)}{'+' if p>=3 else ''} positions"
    T=collections.Counter(); W=[]
    for k in ks:
        o=truth[tk[k][0]][0]; T[("right" if o else "WRONG"),verdict(*O[k])]+=1
        if not o: W.append((k,verdict(*O[k]),O[k]))
    print("PROBED CLASSES (truth known):"); [print("  ",a,c) for a,c in sorted(T.items())]
    for w in W: print("   wrong:",w)
    G=collections.Counter(); N=collections.Counter()
    for k in gs: q=verdict(*O[k]); q="model has no code" if set(O[k][0])=={"no code"} else q; G[q]+=1; N[q]+=len(gk[k])
    print("GAP CLASSES:",len(gs),"of",len(gk),"| gap PIPs in them",sum(len(gk[k]) for k in gs)); [print("  ",a,"classes",G[a],"PIPs",N[a]) for a in sorted(G)]
    X=collections.defaultdict(collections.Counter)
    for k in gs: q="no code" if set(O[k][0])=={"no code"} else verdict(*O[k]); X[k[0]+"->"+k[4]][q.split(" at")[0]]+=len(gk[k])
    for a,c in sorted(X.items(),key=lambda z:-sum(z[1].values()))[:10]: print("  ",a,dict(c))
    json.dump([["|".join(map(str,k)),*O[k],len(gk.get(k,()))] for k in O],open("classread.json","w"))
