import json,re,sys
sys.path[:0]=['/home/kalle/claude-c10lp-workdir/c10lp-research74/lib']
import lutpos as L, routemap as R
O='/home/kalle/claude-c10lp-workdir/c10lp-r3-297/out/'
tabs={}
for f in ('measured_classsolve_accepted.json','classsolve_accepted_worker.json','classsolve_accepted_coordinator.json','classsolve_accepted_long.json','classsolve_accepted_pooled.json'):
    try: tabs[f]=json.load(open(O+f))
    except Exception as e: print('skip',f,e)
for f in ('entry56_keys.json','entry78_keys.json'):
    tabs[f]=json.load(open(O+f))['keys']
P=re.compile(r'([A-Z_]+?\d?)_X(\d+)_Y(\d+)_N0_I(\d+)')
FB=L.FRAME_BASE
for l in open('FLAWS_c8652be.md'):
    if not l.startswith('| 2026'): continue
    m=re.search(r'`([A-Z_0-9]+)->([A-Z_0-9]+)`',l); c=l.split('|')[2]
    cells=[(int(a),int(b)) for a,b in re.findall(r'\((-?\d+), (-?\d+)\)',c)]
    u=P.match(m[1]).groups(); v=P.match(m[2]).groups()
    ut,ux,uy,ui=u[0],int(u[1]),int(u[2]),int(u[3]); vt,vx,vy,vi=v[0],int(v[1]),int(v[2]),int(v[3])
    pre=f'{ut}|{ui}|{vx-ux}|{vy-uy}|{vt}|{vi}|'
    ax,ay=(ux,uy) if ut=='LE_BUFFER' else (vx,vy)
    print(f'== {m[1]}->{m[2]}  anchor X{ax}Y{ay} ({FB.get(ax)},{R._row_index(ay)})  far {cells}')
    if FB.get(ax) is None or R._row_index(ay) is None: print('   anchor off grid'); 
    for f,t in tabs.items():
        for k,e in t.items():
            if k.startswith(pre):
                code=e.get('code') if isinstance(e,dict) else None
                dp=e.get('die_positions') or e.get('die_positions_routed') or ''
                rel=[(a-FB[ax], b-R._row_index(ay)) for a,b in cells] if FB.get(ax) and R._row_index(ay) else []
                print(f'   {f[:28]:28} {k:45} code {code}  far-rel {rel}  pos {str(dp)[:60]}')
