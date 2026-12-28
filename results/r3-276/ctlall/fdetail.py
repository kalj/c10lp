# r3-276 ctlall (coordinator 03:00): per finding, the builds-with-hop and control-build counts, recomputed the way
# corpuscheck.check_one (9b95c51) selects them: with_ = builds with (u,v) [minus pin-sourced builds for non-LE_BUFFER u],
# used = min(with_, WCAP); controls = builds where u feeds a target in another LAB and not in with_, used = min(n, CAP).
# Usage (in ../c10lp-r3-276ctl, same env as the run): python3 fdetail.py OUTDIR chunkNN [chunkNN ...]
import sys, os, json, gzip, re, collections
sys.path[:0] = ['mapping', 'lib']
import corpuscheck as C
import classsolve as CS
outdir = sys.argv[1]; chunks = sys.argv[2:]
F = {}
for ch in chunks:
    F[ch] = json.load(gzip.open(f'/home/kalle/claude-c10lp-workdir/r3-276ctl-run/ccall_{ch}.json.gz', 'rt'))['findings']
need_u = {f['hop'].split('->')[0] for fs in F.values() for f in fs}
ix = CS.load_index(); C._EXPL['ix'] = ix
uses = collections.defaultdict(list)
for b, hs in enumerate(ix['hops']):
    for h in hs:
        if h[0] in need_u:
            uses[h].append(b)
xy = lambda n: re.search(r"_X(\d+)_Y(\d+)_", n + "_").groups()
for ch, fs in F.items():
    out = []
    for f in fs:
        u, v = f['hop'].split('->')
        raw = uses.get((u, v), [])
        with_ = raw
        if not u.startswith('LE_BUFFER'):
            with_ = [b for b in raw if any(h[1] == u for h in ix['hops'][b]) or any(h[1] == u for h in C.long_hops(b))]
        wb = set(with_); lab = xy(v)
        ctl = [x for (a, b2), bs in uses.items() if a == u and b2 != v and xy(b2) != lab for x in bs if x not in wb]
        out.append(dict(f, **{'builds with the hop': len(raw), 'builds with the hop, u routed (not pin-sourced)': len(with_),
                              'with-hop builds used': min(len(with_), C.WCAP), 'control builds available': len(ctl),
                              'control builds used': min(len(ctl), C.CAP), 'distinct control builds': len(set(ctl))}))
    json.dump(out, open(os.path.join(outdir, f'findings_{ch}.json'), 'w'), indent=1)
    print(ch, len(out), 'findings written', flush=True)
