#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# #56: the solved long-wire keys re-solved per exact column of the target wire (AssassinK786: long-wire links need the
# exact column); a key holds if every column with a solution gives the pooled code
import sys, json, re, collections
sys.path[:0] = ["mapping", "lib", "flow"]
import classsolve as CS
CS._IX = CS._load()
BASE = CS._IX["keyed"]
class Over:
    """the index's keyed table with one key's specimens replaced (the table itself is read-only)"""
    def __init__(self): self.k, self.sub = None, None
    def __getitem__(self, key): return self.sub if key == self.k else BASE[key]
    def get(self, key, d=None): return self.sub if key == self.k else BASE.get(key, d)
    def __contains__(self, key): return key == self.k or key in BASE
    def __iter__(self): return iter(BASE)
    def __len__(self): return len(BASE)
OV = Over()
CS._IX = dict(CS._IX, keyed=OV)
pooled = json.load(open(sys.argv[1]))
N = re.compile(r"_X(\d+)_Y(\d+)_")
res = collections.Counter(); bad = []; percols = collections.Counter()
for ks, rec in pooled.items():
    f = ks.split("|")
    if f[0] not in ("R24", "C16"):
        continue
    k = tuple(int(x) if x.lstrip("-").isdigit() else x for x in f)
    inst = BASE.get(k)
    if not inst:
        res["key not in index"] += 1; continue
    bycol = collections.defaultdict(list)
    for b_, v_ in inst:
        bycol[int(N.search(v_ + "_")[1])].append((b_, v_))
    code0 = sorted(map(tuple, rec["code"])); ok_cols, diff_cols, uns = 0, [], 0
    for col, sub in bycol.items():
        OV.k, OV.sub = k, sub
        _k, r2, why = CS.solve_key(k, minpos=4)
        if r2:
            if sorted(map(tuple, r2["code"])) == code0: ok_cols += 1
            else: diff_cols.append((col, r2["code"]))
        else:
            uns += 1
    OV.k, OV.sub = None, None
    percols[len(bycol)] += 1
    if diff_cols: res["a column differs"] += 1; bad.append((ks, code0, diff_cols[:3]))
    elif ok_cols >= 2: res["same code in >= 2 columns"] += 1
    elif ok_cols == 1: res["only 1 column solvable (agrees)"] += 1
    else: res["no column solvable alone"] += 1
print("long-wire keys:", dict(res)); print("columns per key:", sorted(percols.items()))
for b in bad[:6]: print("DIFFERS", b)
