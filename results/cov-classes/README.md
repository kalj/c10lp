Issue 84, 1 January 2027. Both run from the root of a master checkout with C10LP_GOALD=1.

- gap.py: the uncertified PIPs Quartus is seen to use, grouped by position class (classsolve.key_of).
- purity.py FILE: are the probed positions of a class all right or all wrong? FILE is a JSON object {chunk: contents of
  results/r3-288/r3288_chunkNN.json.gz} for the chunks 1 to 7. A position counts as right if every honoured build (4 or more)
  sets all cells of the tested code.
