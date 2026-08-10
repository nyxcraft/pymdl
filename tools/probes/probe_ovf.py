import sys, os, io, inspect
sys.path.insert(0, os.path.expanduser("~/pymdl/src"))
sys.path.insert(0, os.path.expanduser("~/pymdl/tools"))
import era_compiler as EC, pymdl
from pymdl import eval as _ev
from pymdl.reader import Reader
from pymdl.subrs import arith
from pymdl.env import MDLError
EC.stage("/tmp/pymdl-era-compiler")
ip, ev = EC.load("/tmp/pymdl-era-compiler")
orig = arith._checked
cap = []
def traced(interp, val, is_float):
    try:
        return orig(interp, val, is_float)
    except MDLError:
        if not cap:
            forms = []
            for fr in inspect.stack()[1:90]:
                cf = fr.frame.f_locals.get("call_form")
                if cf is not None:
                    try: forms.append(pymdl.unparse(cf)[:105])
                    except Exception: pass
            cap.append((val, forms))
        raise
arith._checked = traced
a = _ev.evaluate(ip, Reader('<DEFINE STRLEN (S) #DECL ((VALUE) FIX (S) STRING) <LENGTH .S>>', ip).read())
fn = _ev.evaluate(ip, Reader(',COMPILE', ip).read())
ip.out = io.StringIO()
try: _ev.apply_evaluated(ip, fn, [a])
except Exception as e: print("ERR:", type(e).__name__, e)
if cap:
    val, forms = cap[0]
    print("overflowing value:", val)
    seen = []
    for f in forms:
        if not seen or f != seen[-1]: seen.append(f)
    for f in seen[:12]: print("   ", f)
