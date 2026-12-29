# r3-301b: the 19:07 "Done" push is not the end of the run

The 240-design batch was stopped by the driver's memory guard at 19:06, 0 designs in. A side job of mine on benny
(#77 checker, 60 GB peak) had taken the memory; the pilot's 20th design was stopped the same way. The 19:07 push
holds only the pilot's 19 identical designs. run2.sh continues the 240 on the same results file from 19:08 (same
worktree, strict db and tables 76ae60311f0d6bb5); its push is titled "r3-301b: Done, run2".
