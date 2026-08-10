import sys, os, io, inspect
sys.path.insert(0, os.path.expanduser("~/pymdl/src"))
sys.path.insert(0, os.path.expanduser("~/pymdl/tools"))
import era_compiler as EC, pymdl
from pymdl import eval as _ev, types as T
from pymdl.reader import Reader
from pymdl.subrs import struc
from pymdl.env import MDLError

EC.stage("/tmp/pymdl-era-compiler")
ip, ev = EC.load("/tmp/pymdl-era-compiler")

orig = struc.s_nth
captured = []
def traced(interp, args):
    try:
        return orig(interp, args)
    except MDLError as e:
        if not captured:
            forms = []
            for fr in inspect.stack()[1:80]:
                cf = fr.frame.f_locals.get("call_form")
                if cf is not None:
                    try: forms.append(pymdl.unparse(cf)[:110])
                    except Exception: pass
            captured.append((args, forms))
        raise
struc.s_nth = traced
# the registry holds the bound function; re-register
for key, v in list(ip.subrs.items() if hasattr(ip, "subrs") else []):
    pass
try:
    a = ip.gval("NTH", None)
    a.fn = traced
except Exception as ex:
    print("rebind:", ex)

atom = _ev.evaluate(ip, Reader('<DEFINE ADD1 (X) #DECL ((VALUE) FIX (X) FIX) <+ .X 1>>', ip).read())
fn = _ev.evaluate(ip, Reader(',COMPILE', ip).read())
ip.out = io.StringIO()
try:
    _ev.apply_evaluated(ip, fn, [atom])
except Exception as e:
    print("ERR:", type(e).__name__, e)
if captured:
    args, forms = captured[0]
    print("NTH args:", [pymdl.unparse(x)[:60] for x in args])
    print("--- innermost MDL forms ---")
    for f in forms[:18]:
        print("   ", f)
