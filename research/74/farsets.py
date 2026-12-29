import json,gzip,glob,re,sys
flaws=[]
for l in open('/home/kalle/claude-c10lp-workdir/research74/FLAWS_c8652be.md'):
    m=re.search(r'`([A-Z_0-9]+->[A-Z_0-9]+)`',l)
    if l.startswith('| 2026') and m: flaws.append(m[1])
files=sorted(glob.glob('results/r3-28*/**/*.json*',recursive=True)+glob.glob('results/r3-29[0-2]*/**/*.json*',recursive=True)+glob.glob('results/local-289/**/*.json*',recursive=True))
found={}
for f in files:
    try:
        raw=(gzip.open(f) if f.endswith('.gz') else open(f,'rb')).read()
    except Exception: continue
    if not any(k.encode() in raw for k in flaws): continue
    try: d=json.loads(raw)
    except Exception: continue
    if not isinstance(d,dict): continue
    items=list(d.items())
    for v in d.values():
        if isinstance(v,dict): items+= [(k2,v2) for k2,v2 in v.items() if isinstance(v2,dict)]
    for k,e in items:
        if k in flaws and isinstance(e,dict) and 'far set (builds)' in e:
            b=[set(map(tuple,s)) for s in e['far set (builds)']]
            ctl=set().union(*[set(map(tuple,s)) for s in e.get('far set (controls)',[])]) if e.get('far set (controls)') else set()
            if not b: continue
            core=set.intersection(*b)
            # cells in >= all-but-one honoured builds, not in controls
            cnt={}
            for s in b:
                for c in s: cnt[c]=cnt.get(c,0)+1
            maj={c for c,n in cnt.items() if n>=max(2,len(b)-1)}-ctl
            found.setdefault(k,[]).append((f,e.get('honoured'),len(e.get('controls',[])),sorted(core-ctl),sorted(maj)))
for k in flaws:
    print('==',k)
    for f,h,nc,core,maj in found.get(k,[]):
        print(f'   {f.split("results/")[1][:40]:40} honoured {h} ctl {nc}  all-builds-not-ctl {core}  majority {maj[:8]}')
    if k not in found: print('   (no far-set record found)')
