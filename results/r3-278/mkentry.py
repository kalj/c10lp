# r3-278: --entry input {v: {u: code}} from the switches already entered by #71 and #78 (out/entry71_codes.json,
# out/entry78_codes.json: {"u->v": [[frame, index, plane], ...]} absolute). Code relative to the target's anchor, as
# corpuscheck.fixed_members does: (f - f0, i + lutpos.PLANE_START[p] - l0), anchor CS.vanchor(x, y) (row 0: the LAB row above).
# Then chunks of ~472 targets, sorted, -> out/entry278_chunks/chunkNN.json. Usage (in the worktree): python3 mkentry.py
import sys, os, json, collections
sys.path[:0] = ['mapping', 'lib']
import classsolve as CS, basegen as B, lutpos
anc = {(x, y): (f0, l0) for (x, y), f0, l0 in B.labs()}
M = collections.defaultdict(dict); src = collections.Counter(); skip = collections.Counter(); dup = 0
for tag in ('71', '78'):
    for k, cells in json.load(open(f'out/entry{tag}_codes.json')).items():
        if k.startswith('_'): continue
        u, v = k.split('->'); pv = CS.parse(v)
        an = (CS.vanchor(pv[1], pv[2], anc) or (CS.vanchor(pv[1], 1, anc) if pv[2] == 0 else None)) if pv else None
        if not an: skip[(tag, 'no anchor')] += 1; continue
        f0, l0 = an
        code = sorted((f - f0, i + lutpos.PLANE_START[p] - l0) for f, i, p in cells)
        if u in M[v]:
            dup += 1
            if M[v][u] != code: skip[(tag, 'conflicting duplicate (kept #71)')] += 1
            continue
        M[v][u] = code; src[tag] += 1
kinds = collections.Counter(v.split('_X')[0] for v in M)
print(f'switches: {dict(src)}; duplicates {dup}; skipped {dict(skip)}; targets {len(M)} by kind {dict(kinds)}')
json.dump(M, open('out/entry278_all.json', 'w'))
vs = sorted(M); n = max(1, round(len(vs) / 472)); size = -(-len(vs) // n)
os.makedirs('out/entry278_chunks', exist_ok=True)
for i in range(n):
    part = {v: M[v] for v in vs[i*size:(i+1)*size]}
    json.dump(part, open(f'out/entry278_chunks/chunk{i+1:02d}.json', 'w'))
print(f'{n} chunks of <= {size} targets; switches per chunk', [sum(len(M[v]) for v in vs[i*size:(i+1)*size]) for i in range(n)])
