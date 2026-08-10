import sys, os, io
sys.path.insert(0, os.path.expanduser("~/pymdl/src"))
sys.path.insert(0, os.path.expanduser("~/pymdl/tools"))
import era_compiler as EC, pymdl
from pymdl import eval as _ev, types as T
from pymdl.reader import Reader
EC.stage("/tmp/pymdl-era-compiler")
ip, ev = EC.load("/tmp/pymdl-era-compiler")
def shallow(x, d=0):
    if isinstance(x, T.Atom):
        return "ATOM %r!-%s" % (x.name, x.oblist)
    if isinstance(x, T._Seq) and d == 0:
        return "%s[%d]{%s}" % (x.type_name, x.length(),
                               ", ".join(shallow(e, 1) for e in list(x.items)[:8]))
    return "%s" % getattr(x, "type_name", type(x).__name__)
memq = ip.gval("MEMQ", None); orig = memq.fn; seen = []
def traced(interp, args):
    r = orig(interp, args)
    if (len(args) == 2 and getattr(args[1], "length", lambda: 0)() == 6
            and getattr(list(args[1].items)[0], "name", None) == "MAX" and not seen):
        seen.append(1)
        st = interp.lvals.get("NOD")
        v = st[-1] if st else None
        print("  NOD:", shallow(v))
        if isinstance(v, T._Seq):
            e4 = list(v.items)[3]
            print("  elem4 (NODE-NAME):", shallow(e4), "| repr:", repr(getattr(e4, "name", e4)))
    return r
memq.fn = traced
atom = _ev.evaluate(ip, Reader('<DEFINE ADD1 (X) #DECL ((VALUE) FIX (X) FIX) <+ .X 1>>', ip).read())
fn = _ev.evaluate(ip, Reader(',COMPILE', ip).read())
ip.out = io.StringIO()
try: _ev.apply_evaluated(ip, fn, [atom])
except Exception as e: print("ERR:", type(e).__name__, e)
