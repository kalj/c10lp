import os
exec(open("results/cov-classes/leftover.py").read().split("def job2(k)")[0])
def code_at(k):
    """the model's code per position, relative; None when positions differ"""
    z=set()
    for u,v in {h for _,h in uses[k]}:
        c=cells(u,v)
        if not c: return None
        f0,l0=CS.vanchor(*CS.parse(v)[1:3],anc); z.add(frozenset((x//ROW-f0,x%ROW-l0) for x in c))
    return next(iter(z)) if len(z)==1 else None
O={x[0]:x for x in json.load(open("classread.json"))}
def j3(k):
    c=code_at(k)
    if c is None: return k,"positions differ in code",0
    I,n,d=common(k,c); return k,("left-over" if I else "clean"),d
if __name__=="__main__":
    ks=[]
    for k in uses:
        if k in gk and k not in tk:
            r=O.get("|".join(map(str,k)))
            if r and not(r[1].get("missing") or r[1].get("extra")) and r[1].get("equal",0)+r[1].get("equal, unpriced near",0): ks.append(k)
    with Pool(8) as P: Z=P.map(j3,ks,chunksize=16)
    C=collections.Counter(); N=collections.Counter()
    for k,q,d in Z:
        t=(q,"builds "+("<4" if d<4 else "4-7" if d<8 else "8+"),"positions "+("3+" if O["|".join(map(str,k))][2]>=3 else "1-2")); C[t]+=1; N[t]+=len(gk[k])
    for t in sorted(C): print(t,"classes",C[t],"gap PIPs",N[t])
    print("total",sum(N.values()))
