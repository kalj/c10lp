Issue 84, 1 January 2027. Both run from the root of a master checkout with C10LP_GOALD=1.

- gap.py: the uncertified PIPs Quartus is seen to use, grouped by position class (classsolve.key_of).
- purity.py FILE: are the probed positions of a class all right or all wrong? FILE is a JSON object {chunk: contents of
  results/r3-288/r3288_chunkNN.json.gz} for the chunks 1 to 7. A position counts as right if every honoured build (4 or more)
  sets all cells of the tested code.
- classread.py FILE (same FILE): judges a class from builds that already exist. In up to 24 uses of the class it compares the set cells at
  the multiplexer with the code, after taking away what the build's other routes explain. One use that disagrees rejects the class. Needs
  a corpus index (C10LP_INDEX) and out/; writes classread.json. classread_local.json.gz: the result on 40,055 builds (index of 11 December):
  [class, {outcome: uses}, positions equal, designs, uncertified PIPs in the class].
  Known hole: it looks only at cells of the multiplexer's own inputs, so a code that lacks a far cell passes (#102).
