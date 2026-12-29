import json,gzip,re,sys
sys.path[:0]=['/home/kalle/claude-c10lp-workdir/c10lp-research74/lib']
import lutpos as L, routemap as R
src={}
for l in open('/home/kalle/claude-c10lp-workdir/research74/farsets.txt'):
    if l.startswith('=='): cur=l[3:].strip()
    m=re.search(r'^\s+(\S+)\s+honoured',l)
    if m and cur not in src: src[cur]='results/'+m[1]
P=re.compile(r'([A-Z_]+?\d?)_X(\d+)_Y(\d+)_N0_I(\d+)')
for k,f in src.items():
    d=json.load(gzip.open(f) if f.endswith('.gz') else open(f))
    e=d.get(k) or next((v[k] for v in d.values() if isinstance(v,dict) and k in v),None)
    u,v=k.split('->'); U=P.match(u).groups(); V=P.match(v).groups()
    ax,ay=(int(U[1]),int(U[2])) if U[0]=='LE_BUFFER' else (int(V[1]),int(V[2]))
    fb,rb=L.FRAME_BASE.get(ax),R._row_index(ay)
    code=[(fb+a,rb+b) for a,b in e['code']] if fb and rb else None
    b=[set(map(tuple,s)) for s in e['far set (builds)']]; ctl=set().union(*[set(map(tuple,s)) for s in e['far set (controls)']]) if e['far set (controls)'] else set()
    far=sorted(set.intersection(*b)-ctl) if b else []
    diffs=[(fc[0]-cc[0],fc[1]-cc[1]) for fc in far for cc in (code or [])]
    print(f'{k}\n   code(abs) {code}  far {far}\n   far-code diffs {diffs}')
