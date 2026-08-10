import sys, os, io
sys.path.insert(0, os.path.expanduser("~/pymdl/src"))
sys.path.insert(0, os.path.expanduser("~/pymdl/tools"))
import era_compiler as EC, pymdl
from pymdl import eval as _ev, types as T
from pymdl.reader import Reader
EC.stage("/tmp/pymdl-era-compiler")
ip, ev = EC.load("/tmp/pymdl-era-compiler")
memq = ip.gval("MEMQ", None)
orig = memq.fn
seen = []
def traced(interp, args):
    r = orig(interp, args)
    if len(args) == 2 and getattr(args[1], "length", lambda: 0)() == 6:
        try:
            el = list(args[1].items)
            if getattr(el[0], "name", None) == "MAX" and not seen:
                a = args[0]
                seen.append(1)
                print("MEMQ item : %r  type=%s oblist=%r"
                      % (getattr(a, "name", a), a.type_name, getattr(a, "oblist", None)))
                print("  uvector : %s" % [(getattr(x, "name", x), getattr(x, "oblist", None)) for x in el])
                print("  result  : %s" % pymdl.unparse(r))
        except Exception as ex:
            print("trace err", ex)
    return r
memq.fn = traced
atom = _ev.evaluate(ip, Reader('<DEFINE ADD1 (X) #DECL ((VALUE) FIX (X) FIX) <+ .X 1>>', ip).read())
fn = _ev.evaluate(ip, Reader(',COMPILE', ip).read())
ip.out = io.StringIO()
try: _ev.apply_evaluated(ip, fn, [atom])
except Exception as e: print("ERR:", type(e).__name__, e)
