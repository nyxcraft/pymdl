import sys, os, io
sys.path.insert(0, os.path.expanduser("~/pymdl/src"))
sys.path.insert(0, os.path.expanduser("~/pymdl/tools"))
import era_compiler as EC, pymdl
from pymdl import eval as _ev, types as T
EC.stage("/tmp/pymdl-era-compiler")
ip, ev = EC.load("/tmp/pymdl-era-compiler")
def gv(nm, obname):
    ob = ip.oblists[obname]; a = ob.table[nm]
    return a, ip.gval(a.name, a.oblist)
def call(fn, args):
    ip.out = io.StringIO()
    try: return pymdl.unparse(_ev.apply_evaluated(ip, fn, args))
    except Exception as e: return "!! %s: %s" % (type(e).__name__, str(e)[:90])
a_sqz, sqz = gv("SQUOZE", "OP")
a_sqta, sqta = gv("SQUOTA", "ROOT")
print("OP SQUOZE type:", sqz.type_name)
r = call(sqz, [T.String("FINIS"), T.Fix(0), T.Atom("T")])
print('<SQUOZE!-OP "FINIS" 0 T>  ==>', r)
try:
    v = _ev.apply_evaluated(ip, sqz, [T.String("FINIS"), T.Fix(0), T.Atom("T")])
    print('<SQUOTA that>            ==>', call(sqta, [v]))
except Exception as e:
    print("squoze failed:", e)
