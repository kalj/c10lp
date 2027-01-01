import os,sys
exec(open("results/cov-classes/classread.py").read().split('if __name__=="__main__":')[0])
def verdict(r,p,b):
    if r.get("missing") or r.get("extra"): return "rejected"
    return "accepted" if r.get("equal",0)+r.get("equal, unpriced near",0) else "no reading"
ks=[k for k in uses if k in tk and truth[tk[k][0]][0]]
def job(a):
    k,kind,seed=a; h=tk[k][0]; o,code=truth[h]; rnd=random.Random(seed); c=set(code)
    u,v=h; f0,l0=CS.vanchor(*CS.parse(v)[1:3],anc); near=[(z//ROW-f0,z%ROW-l0) for z in pool(v)]
    if kind=="missing":
        if len(c)<2: return None
        c.discard(rnd.choice(sorted(c)))
    elif kind=="extra, mux cell":
        z=[x for x in near if x not in c]
        if not z: return None
        c.add(rnd.choice(sorted(z)))
    elif kind=="extra, neighbour":
        a_,b_=rnd.choice(sorted(c)); c.add(rnd.choice([(a_+1,b_),(a_-1,b_),(a_,b_+1),(a_,b_-1)]))
    elif kind=="moved":
        a_,b_=rnd.choice(sorted(c)); c.discard((a_,b_)); c.add(rnd.choice([(a_+1,b_),(a_-1,b_),(a_,b_+1),(a_,b_-1)]))
    if c==set(code) and kind!="none": return None
    truth[h]=(o,frozenset(c)); r=one(k); truth[h]=(o,code)
    return kind,verdict(*r[1:]),min(3,r[2] if verdict(*r[1:])=="accepted" else len({x[1] for x in uses[k]})),k
if __name__=="__main__":
    J=[(k,t,i) for i,k in enumerate(ks) for t in ("none","missing","extra, mux cell","extra, neighbour","moved")]
    with Pool(8) as P: R_=[x for x in P.map(job,J,chunksize=16) if x]
    T=collections.Counter((a,b,c) for a,b,c,_ in R_)
    for x in sorted(T): print(x,T[x])
    print("examples accepted:",[x for x in R_ if x[0]!="none" and x[1]=="accepted"][:8])
