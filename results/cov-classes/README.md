Issue 84, 1 January 2027. Both run from the root of a master checkout with C10LP_GOALD=1.

- gap.py: the uncertified PIPs Quartus is seen to use, grouped by position class (classsolve.key_of).
- purity.py FILE: are the probed positions of a class all right or all wrong? FILE is a JSON object {chunk: contents of
  results/r3-288/r3288_chunkNN.json.gz} for the chunks 1 to 7. A position counts as right if every honoured build (4 or more)
  sets all cells of the tested code.
- classread.py FILE (same FILE): judges a class from builds that already exist. In up to 24 uses of the class it compares the set cells at
  the multiplexer with the code, after taking away what the build's other routes explain. One use that disagrees rejects the class. Needs
  a corpus index (C10LP_INDEX) and out/; writes classread.json. classread_local.json.gz: the result on 40,055 builds (index of 11 December):
  [class, {outcome: uses}, positions equal, (ignore: was meant as designs, always 1 or 0), uncertified PIPs in the class]. The file also lists
  the 617 probed classes (the first 617 entries, 8,421 gap PIPs); the summary on #84 leaves them out.
  Known hole: it looks only at cells of the multiplexer's own inputs, so a code that lacks a far cell passes (#102).
- plant.py FILE: spoils the codes of the right classes (a cell missing, added, moved) and asks the reader. leftover.py FILE: a cell that is set and
  unexplained at the same relative place in every use of a class means that its code is incomplete. gapstrict.py FILE: gap PIPs by that rule, by
  builds and positions read (needs classread.json). Run all from the c10lp folder's checkout with results/ beside it, as classread.py.
- oddpos.py FILE: switches whose code is right at 10 times as many positions as it is wrong, and those wrong positions. oddpos_local.json: the 95 found
  on 40,055 builds: [[from, to], right switches in the same class, certified]. It also checks every certified switch used there (159,718, none lacks a cell).
