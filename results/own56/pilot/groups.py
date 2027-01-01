"""own56-run/groups.py: a switch's group for the own56 summary: hole (either end in indegree.pclass's "hole"), rim (else lib/rim.py's
at_rim: X <= 2, X >= 37, Y1, Y28), next (else either end in pclass's "next to M9K / mult" columns), interior (the rest)."""
import re
from indegree import pclass
import rim
_N = re.compile(r"_X(\d+)_Y(\d+)_")
def group(u, v):
    xy = [tuple(map(int, _N.search(n + "_").groups())) for n in (u, v) if _N.search(n + "_")]
    cl = [pclass(x, y).split()[0] for x, y in xy]
    if "hole" in cl: return "hole"
    if rim.at_rim(u, v): return "rim"
    if "next" in cl: return "next"
    return "interior"
