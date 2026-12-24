import sys, os
wt = sys.argv[1]; scratch = sys.argv[2]
sys.path.insert(0, os.path.join(wt, "mapping"))
import lewire
lewire.OUT = scratch
sys.exit(lewire.main())
