import sys,json,gzip,glob,collections,os
sys.path[:0]=["lib","flow","mapping"]
import basegen as B, classsolve as CS, muxanalyse as MA
anc={(x,y):(f0,l0) for (x,y),f0,l0 in B.labs()}; obs=set()
for f in glob.glob("docs/goal_d/existence*.json*"): obs|=set(json.load(gzip.open(f) if f.endswith(".gz") else open(f)).get("exists",[]))
st=set(json.load(open("out/strict_switches_goald.json"))); ex=set()
for f in ("out/d1_excluded.json","out/d1_not_drivable.json","out/d1_unsupported.json"):
    if os.path.exists(f):
        d=json.load(open(f)); ex|=set(d.get("switches",d) if isinstance(d,dict) else d)
print("seen used",len(obs),"certified of them",len(obs&st),round(100*len(obs&st)/len(obs),1),"%"); gap=obs-st-ex; print("gap",len(gap))
acc=json.load(open("out/measured_classsolve_accepted.json")); C=collections.Counter(); A=collections.Counter(); nk=0; T=collections.Counter(); dst=collections.Counter()
for h in gap:
    u,v=h.split("->"); dst[v.split("_X")[0]]+=1; k=CS.key_of(u,v,anc,MA)
    if k is None: nk+=1; continue
    ks="|".join(map(str,k)); (A if ks in acc else C)[ks]+=1
tot=len(gap); print("into",dst.most_common(5)); print("no class",nk,"| class has an accepted code:",len(A),"classes",sum(A.values()),"PIPs | class without:",len(C),"classes",sum(C.values()),"PIPs")
L=sorted((A+C).values(),reverse=True); t=0
for i,c in enumerate(L,1):
    t+=c
    if i in(1000,5000,10000,20000,40000,80000) or i==len(L): print(f"{i:7} classes -> {t:7} PIPs = {100*t/len(obs):5.1f} points; smallest class {c}")
for m in(1,2,3,5): print(f"up to {m} probes per class: {sum(min(c,m) for c in L)} probes")
for n,name in((1,"1"),(2,"2"),(3,"3-5"),(6,"6+")):
    hi={1:1,2:2,3:5,6:10**9}[n]; x=[c for c in L if n<=c<=hi]; print("class size",name,":",len(x),"classes",sum(x),"PIPs")
