import json,glob,sys,collections,gzip,subprocess
sys.path[:0]=["lib","flow","mapping"]
import switchmodel as S, lutpos, basegen as B, classsolve as CS
anc={(x,y):(f0,l0) for (x,y),f0,l0 in B.labs()}
st=set(k for k in json.load(open("out/strict_switches_goald.json")) if "->" in k)
fnd=[]
for c in sys.argv[1:]:
    fnd+=json.loads(subprocess.run(["git","show",f"origin/results:results/r3-276/ctlall/findings_chunk{c}.json"],capture_output=True,text=True).stdout)
# designs that used each switch (identical certified)
use=collections.defaultdict(list); dsw={}
for f in sorted(glob.glob("out/strictval_goald*.json")):
    try: d=json.load(open(f))
    except Exception: continue
    if not isinstance(d,dict): continue
    for t,v in d.items():
        if isinstance(v,dict) and v.get("certified") and v.get("identical"):
            sw=[h for h in v.get("switches",{}) if "->" in h]; dsw[(f,t)]=sw
            for h in sw: use[h].append((f,t))
m=S.Model(); memo={}
def cells(h):
    if h not in memo:
        u,v=h.split("->")
        try: b=m.bits(u,v) or []
        except Exception: b=[]
        memo[h]={(f,i+lutpos.PLANE_START[p]) for f,i,p in b}
    return memo[h]
cls=collections.Counter(); out=[]
for x in fnd:
    h=x["hop"]; u,v=h.split("->")
    if h not in st: cls["candidate"]+=1; continue
    ds=use.get(h,[])
    if not ds: cls["certified, not validated"]+=1; out.append(("NOTVAL",h)); continue
    pv=CS.parse(v); an=CS.vanchor(pv[1],pv[2],anc)
    cs={(f+an[0],l+an[1]) for f,l in x["always set, not explained"]}
    # designs where no other switch writes ANY flagged cell
    clean=sum(1 for d in ds if not any(cs & cells(w) for w in dsw[d] if w!=h))
    cls["certified, validated"]+=1
    out.append(("VAL",h,len(ds),clean))
print(dict(cls))
for o in out: print(o)
print("--- writers where clean < designs")
for x in fnd:
    h=x["hop"]
    if h not in st or not use.get(h): continue
    u,v=h.split("->"); pv=CS.parse(v); an=CS.vanchor(pv[1],pv[2],anc)
    cs={(f+an[0],l+an[1]) for f,l in x["always set, not explained"]}
    wr=collections.Counter()
    for d in use[h]:
        for w in dsw[d]:
            if w!=h and cs & cells(w): wr[w]+=1
    if wr: print(h, "designs",len(use[h]), "writers:", wr.most_common(3))
print("--- is the flagged cell some driver-into-u's cell? (all flags)")
into=collections.defaultdict(list)
for k in st:
    a,b=k.split("->"); into[b].append(k)
kinds=collections.Counter()
for x in fnd:
    h=x["hop"]; u,v=h.split("->"); pv=CS.parse(v); an=CS.vanchor(pv[1],pv[2],anc)
    cs={(f+an[0],l+an[1]) for f,l in x["always set, not explained"]}
    drv=[d for d in into.get(u,[]) if cs & cells(d)]
    full=all(any(c in cells(d) for d in into.get(u,[])) for c in cs)
    k=("certified" if h in st else "candidate")+(" / validated" if use.get(h) else "")
    kinds[(k, "every flagged cell is a driver-into-u cell" if full else "some flagged cell is not")]+=1
for k,n in sorted(kinds.items()): print(n,k)
