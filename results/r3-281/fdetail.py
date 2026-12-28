# r3-278 / r3-276 mid D-E: per finding AND per undecided hop, the builds-with-hop and control-build counts, recomputed as
# corpuscheck.check_one (63b3b2b) selects them (see r3-276ctl-run/findings/fdetail.py). Usage (in ../c10lp-r3-278):
#   python3 fdetail.py OUTDIR label=path.json.gz [label=path.json.gz ...]   -> OUTDIR/findings_<label>.json {"findings": [...], "undecided": [...]}
import sys, os, json, gzip, re, collections
sys.path[:0] = ['mapping', 'lib']
import corpuscheck as C
import classsolve as CS
outdir = sys.argv[1]; J = {}
for a in sys.argv[2:]:
    lab, p = a.split('=', 1); j = json.load(gzip.open(p, 'rt')); J[lab] = {'findings': j.get('findings', []), 'undecided': j.get('undecided', [])}
need_u = {f['hop'].split('->')[0] for d in J.values() for fs in d.values() for f in fs}
ix = CS.load_index(); C._EXPL['ix'] = ix
uses = collections.defaultdict(list)
for b, hs in enumerate(ix['hops']):
    for h in hs:
        if h[0] in need_u:
            uses[h].append(b)
xy = lambda n: re.search(r"_X(\d+)_Y(\d+)_", n + "_").groups()
def det(f):
    u, v = f['hop'].split('->'); raw = uses.get((u, v), []); with_ = raw
    if not u.startswith('LE_BUFFER'):
        with_ = [b for b in raw if any(h[1] == u for h in ix['hops'][b]) or any(h[1] == u for h in C.long_hops(b))]
    wb = set(with_); lab = xy(v)
    ctl = [x for (a, b2), bs in uses.items() if a == u and b2 != v and xy(b2) != lab for x in bs if x not in wb]
    return dict(f, **{'builds with the hop': len(raw), 'builds with the hop, u routed (not pin-sourced)': len(with_),
                      'with-hop builds used': min(len(with_), C.WCAP), 'control builds available': len(ctl),
                      'control builds used': min(len(ctl), C.CAP), 'distinct control builds': len(set(ctl))})
for lab, d in J.items():
    out = {k: [det(f) for f in fs] for k, fs in d.items()}
    json.dump(out, open(os.path.join(outdir, f'findings_{lab}.json'), 'w'), indent=1)
    print(lab, {k: len(v) for k, v in out.items()}, 'written', flush=True)
