import json,re,sys,collections
sys.path[:0]=['/home/kalle/claude-c10lp-workdir/c10lp-research74/lib']
import lutpos as L
d=json.load(open('/home/kalle/claude-c10lp-workdir/c10lp-r3-297/out/strict_switches_goald.json'))
idx=collections.defaultdict(set)
codes={}
for pip,cells in d.items():
    if pip.startswith('_') or not isinstance(cells,list): continue
    s=frozenset((f,b+L.PLANE_START[bit]) for f,b,bit in cells); codes[pip]=s
    for c in s: idx[c].add(pip)
far={}
for l in open('farsets.txt'):
    if l.startswith('=='): cur=l[3:].strip()
    m=re.search(r'all-builds-not-ctl (\[.*?\])',l)
    if m and eval(m[1]): far.setdefault(cur,eval(m[1]))
far['C4_X37_Y17_N0_I5->R4_X38_Y17_N0_I16']=[(1869,1121)]
far['LE_BUFFER_X5_Y10_N0_I22->LOCAL_INTERCONNECT_X4_Y10_N0_I11']=[(231,677)]
for k,cells in far.items():
    cand=set.union(*[idx.get(tuple(c),set()) for c in cells])
    exact=[p for p in cand if codes[p]==frozenset(map(tuple,cells))]
    full=[p for p in cand if frozenset(map(tuple,cells))<=codes[p]]
    print('==',k,'far',cells)
    print('   exact code match:',exact[:8])
    print('   codes containing all far cells:',len(full),full[:6])
    if not full: print('   codes containing any:',len(cand),sorted(cand)[:6])
