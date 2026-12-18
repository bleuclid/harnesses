import sys, os, glob
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import core
d = os.path.dirname(os.path.abspath(__file__))
try:
    tot = core.run_all(sys.argv[1], sorted(glob.glob(d + "/hidden/h*.txt")))
except Exception as e:
    print("INVALID:", e); sys.exit(1)
print("SCORE: %d" % tot)
