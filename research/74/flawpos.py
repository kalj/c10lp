import re,sys
LABX=set(x for x in range(1,41) if x not in (13,18,25,34)); HOLE={(x,y) for x in range(1,10) for y in range(15,20)}
def lab(x,y): return x in LABX and 1<=y<=28 and (x,y) not in HOLE
P=re.compile(r'([A-Z_]+?\d?)_X(\d+)_Y(\d+)_N0_I(\d+)')
def info(t,x,y,i):
    if t=='R4':
        dcol = x-1 if i<17 else x+3
        span=[(c,y) for c in range(x,x+4)]
        drv=[(dcol,y)]
    elif t=='C4':
        span=[(x,r) for r in range(y,y+4)]
        drv=[(x,y-1),(x,y+4),(x+1,y-1),(x+1,y+4)]
    else: return ''
    off=[p for p in span if not lab(*p)]
    return f'drvcol {drv[0] if t=="R4" else "rows %d/%d"%(y-1,y+4)} drvLAB {lab(*drv[0]) if t=="R4" else [lab(*d) for d in drv]} span-off {off}'
for l in open(sys.argv[1]):
    if not l.startswith('| 2026'): continue
    m=re.search(r'`([A-Z_0-9]+)->([A-Z_0-9]+)`',l)
    if not m: continue
    a=P.match(m[1]).groups(); b=P.match(m[2]).groups()
    a=(a[0],int(a[1]),int(a[2]),int(a[3])); b=(b[0],int(b[1]),int(b[2]),int(b[3]))
    print(f'{m[1]:>30} -> {m[2]:<36} | dst {info(*b)} | src {info(*a)}')
