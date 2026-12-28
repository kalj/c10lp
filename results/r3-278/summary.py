import gzip, json, glob, collections, re, sys, os
D = '/home/kalle/claude-c10lp-workdir/r3-278-run'; W = '/home/kalle/claude-c10lp-workdir'
kind = lambda h: re.sub(r'_X\d+_Y\d+_N0_I\d+', '', h)
def show(name, j, b36=None):
    s = j['seeded']; c = sum(v for k, v in s.items() if k.endswith('|caught')); m = sum(v for k, v in s.items() if k.endswith('|missed'))
    print(f"## {name}\ncertified codes: {j['certified']}\nseeded drops: caught {c} / missed {m} ({100*c/max(1,c+m):.1f}%) {s}")
    fh = {f['hop'] for f in j['findings']}; uh = {f['hop'] for f in j.get('undecided', [])}
    print(f"findings {len(fh)}, undecided {len(uh)}")
    if b36 is not None: print(f"of CTL=all chunk02's 36 flags: still flagged {len(fh & b36)}, now undecided {len(uh & b36)}, cleared {len(b36 - fh - uh)}; new flags {len(fh - b36)}")
if sys.argv[1:] == ['mid']:
    b36 = {f['hop'] for f in json.load(gzip.open(W + '/r3-276ctl-run/ccall_chunk02.json.gz', 'rt'))['findings']}
    print('# r3-276 mid D/E: chunk02 at 63b3b2b (strict table 581,289 / 1e6d88bfe1022d47), full index, TRACE=1; compare summary_mid.txt (A-C, 59775e7)')
    for k in ('mid_D', 'mid_E'):
        p = f'{D}/{k}.json.gz'
        show(k, json.load(gzip.open(p, 'rt')), b36) if os.path.exists(p) else print(f'## {k}: no output')
else:
    tot = collections.Counter(); seed = collections.Counter(); F = []; U = []
    print('# r3-278: corpus check of the #71 + #78 entered switches (42,421 on 11,420 targets) at 63b3b2b (strict 581,289; a07d0df 5 further holds (581,284) do not change the entry inputs: coordinator 06:12), CTL=three TRACE=1 (no UPSTREAM: coordinator 06:12), full index')
    for p in sorted(glob.glob(f'{D}/cc278_chunk*.json.gz')):
        j = json.load(gzip.open(p, 'rt')); show(os.path.basename(p), j)
        tot.update(j['certified']); seed.update(j['seeded']); F += j['findings']; U += j.get('undecided', [])
    print(f"\n## TOTALS: certified codes {dict(tot)}\n## seeded {dict(seed)}\n## findings {len(F)} by kind {collections.Counter(kind(f['hop']) for f in F).most_common()}"
          f"\n## undecided {len(U)} by kind {collections.Counter(kind(f['hop']) for f in U).most_common()}")
