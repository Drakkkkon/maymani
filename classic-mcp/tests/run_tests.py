"""Program tests. Only temporary folders with synthetic projects are used. Skipped tests are listed, not counted as passed."""
import sys,unittest
from pathlib import Path
H=Path(__file__).absolute().parent;sys.path[:0]=[str(H),str(H.parent)]
if __name__=="__main__":
    try:sys.stdout.reconfigure(encoding="utf-8",errors="replace");sys.stderr.reconfigure(encoding="utf-8",errors="replace")
    except AttributeError:pass
    r=unittest.TextTestRunner(verbosity=2 if "-v" in sys.argv else 1).run(unittest.defaultTestLoader.discover(str(H),"test_*.py",str(H)))
    print("Проведено: %d, пройдено: %d, ошибок: %d, не проведено: %d"%(r.testsRun,r.testsRun-len(r.failures)-len(r.errors)-len(r.skipped),len(r.failures)+len(r.errors),len(r.skipped)))
    for t,why in r.skipped:print("НЕ ПРОВЕДЁН",t.id(),"—",why)
    sys.exit(0 if r.wasSuccessful() else 1)
