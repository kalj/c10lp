import sys,json,collections,re,os
sys.path[:0]=["mapping","lib","flow","."]
import classsolve as cs
import basegen as B, muxanalyse as MA
anc = {(x, y): (f0, l0) for (x, y), f0, l0 in B.labs()}
R=json.load(open(sys.argv[1])); K=collections.defaultdict(collections.Counter); P=collections.defaultdict(list)
for d in R.values():
    for h,v in d.items():
        o=[set(map(tuple,x)) for x in v.get("observations",[])]
        if len(o)<4: continue
        c=set(map(tuple,v["code"])); s="ok" if all(c<=x for x in o) else "wrong"
        u,w=h.split("->"); k=cs.key_of(u,w,anc,MA); K[k][s]+=1; P[k].append((s,w))
tot=sum(sum(x.values()) for x in K.values()); print(len(K),"keys,",tot,"positions; keys with an error",sum(x["wrong"]>0 for x in K.values()))
print("entirely wrong:",sum(x["wrong"]>0 and not x["ok"] for x in K.values())," mixed:",[(k,dict(x)) for k,x in K.items() if x["wrong"] and x["ok"]])
print("positions per key:",sorted(collections.Counter(min(sum(x.values()),10) for x in K.values()).items()))
for k,x in K.items():
    if x["wrong"]: print(k,dict(x),sorted({w.split("_N0")[0] for _,w in P[k]})[:8])
