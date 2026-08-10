import sys, os, io, traceback
sys.path.insert(0, os.path.expanduser("~/pymdl/src"))
sys.path.insert(0, os.path.expanduser("~/pymdl/tools"))
import era_compiler as EC, pymdl
from pymdl import eval as _ev
from pymdl.reader import Reader
EC.stage("/tmp/pymdl-era-compiler")
ip, ev = EC.load("/tmp/pymdl-era-compiler")
atom = _ev.evaluate(ip, Reader('<DEFINE ADD1 (X) #DECL ((VALUE) FIX (X) FIX) <+ .X 1>>', ip).read())
fn = _ev.evaluate(ip, Reader(',COMPILE', ip).read())
ip.out = io.StringIO()
try:
    _ev.apply_evaluated(ip, fn, [atom])
except Exception as e:
    print("ERR:", type(e).__name__, e)
    tb = traceback.format_exc().splitlines()
    print("\n".join(tb[-25:]))
print("--- compiler output ---")
print(" ".join(ip.out.getvalue().split())[:400])
