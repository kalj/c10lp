import os,sys
exec(open("results/cov-classes/classread.py").read().split("# uses of every wanted class")[0])
def cells(u,v):
    b=M.bits(u,v); return None if b is None else frozenset(f*ROW+i+lutpos.PLANE_START[p] for f,i,p in b)
U=collections.defaultdict(list)
for b,hs in enumerate(ix["hops"]):
    for h in hs:
        if len(U[h])<12: U[h].append(b)
def j(h):
    c=cells(*h)
    if not c: return h,None,0
    bs=[b for b in U[h] if sum(g[1]==h[1] for g in ix["hops"][b])==1]
    ok=sum(c<=ix_set(b) for b in bs); return h,ok,len(bs)
import functools
@functools.lru_cache(400)
def ix_set(b): return frozenset(ix["cells"][b].tolist())
if __name__=="__main__":
    L=sorted((h for h in U if h in obs and key(h)),key=lambda h:U[h][0]); print(len(L),"hops used",flush=True)
    with Pool(5) as P: Z=P.map(j,L,chunksize=500)
    print("certified: hops",sum(1 for h,a,n in Z if h in st and n),"with a use lacking a code cell:",[h for h,a,n in Z if h in st and n and a<n][:10])
    K=collections.defaultdict(lambda:[[],[]])
    for h,a,n in Z:
        if a is None or not n: continue
        u,v=h; p,q=CS.parse(u),CS.parse(v); turn=(p[0],p[3],p[1]-q[1],p[2]-q[2],q[0],q[3])
        if a==n: K[turn][0].append(h)
        elif a==0: K[turn][1].append(h)
    # turns that are right nearly everywhere and wrong at very few positions
    odd=[(t,x) for t,x in K.items() if x[1] and len(x[0])>=10*len(x[1])]
    print("turns right at >= 10x as many positions as wrong:",len(odd),"wrong hops in them",sum(len(x[1]) for _,x in odd),"certified among the wrong:",sum(h in st for _,x in odd for h in x[1]))
    C=collections.Counter(CS.parse(h[1])[1:3] for _,x in odd for h in x[1]); print("target positions:",C.most_common(25)); print("columns",collections.Counter(a for (a,_),n in C.items() for _ in range(n)).most_common(12),"rows",collections.Counter(b for (_,b),n in C.items() for _ in range(n)).most_common(12))
    print("kinds",collections.Counter((t[0],t[4]) for t,x in odd for h in x[1]))
    # same position class?
    good=collections.Counter(key(h) for _,x in odd for h in x[0]); mixed=[h for _,x in odd for h in x[1] if good[key(h)]]; print("wrong hops whose class also has right positions:",len(mixed),mixed[:8])
    json.dump([[list(h),good[key(h)],h in st] for _,x in odd for h in x[1]],open("oddpos.json","w"))
