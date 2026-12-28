# Kepler #95 point 4 (r3-276): (a) per-hop build counts for chunk02's candidate hops on the FULL index;
# (b) write a slice of the index: the first 2,695 builds (every per-build list cut), nodes kept.
import pickle, json, sys, time, numpy as np, statistics
IDX='/home/kalle/claude-c10lp-workdir/c10lp/out/corpus_index.pkl'
W='/home/kalle/claude-c10lp-workdir'
t=time.time(); ix=pickle.load(open(IDX,'rb')); nb=len(ix['hops'])
print(f"loaded fmt={ix.get('fmt')} builds={nb} keys={sorted(ix)} in {time.time()-t:.0f}s", flush=True)
nid={n:i for i,n in enumerate(ix['nodes'])}
ch=json.load(open(W+'/c10lp-r3-275cc/out/entry56_chunks/chunk02.json'))
pairs=sorted({(u,v) for v,us in ch.items() for u in us})
key={}; miss=0
for u,v in pairs:
    if u in nid and v in nid: key[(nid[u]<<32)|nid[v]]=(u,v)
    else: miss+=1
keys=np.array(sorted(key),dtype=np.int64); cnt=np.zeros(len(keys),dtype=np.int64)
for a in ix['hops']:
    if len(a)==0: continue
    k=(a[:,0].astype(np.int64)<<32)|a[:,1].astype(np.int64)
    k=np.unique(k); m=np.isin(keys,k,assume_unique=True); cnt+=m
c=sorted(cnt.tolist()); allc=c+[0]*miss
print(f"chunk02 hops: {len(pairs)} (u,v) pairs, {miss} with a node never in the index (0 builds)")
print(f"builds per hop: min {min(allc)}, median {statistics.median(allc)}, max {max(allc)}; <4 builds: {sum(1 for x in allc if x<4)}; 0 builds: {sum(1 for x in allc if x==0)}")
qs=[int(np.percentile(allc,p)) for p in (10,25,75,90)]; print(f"p10/p25/p75/p90: {qs}", flush=True)
N=2695; sl={}
for k,v in ix.items():
    if k=='nodes' or k=='fmt': sl[k]=v
    elif hasattr(v,'__len__') and not isinstance(v,(str,dict)) and len(v)==nb: sl[k]=v[:N]
    elif isinstance(v,dict) and len(v)==nb: sl[k]=dict(list(v.items())[:N])
    else: sl[k]=v; print(f"kept whole: {k} ({type(v).__name__}, len {len(v) if hasattr(v,'__len__') else '-'})")
pickle.dump(sl,open(W+'/r3-275cc-run/kepler/corpus_index_first2695.pkl','wb'),protocol=pickle.HIGHEST_PROTOCOL)
print(f"slice written: {N} builds, keys {sorted(sl)}", flush=True)
