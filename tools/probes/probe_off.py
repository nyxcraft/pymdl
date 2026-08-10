import sys, os, io, signal, inspect
sys.path.insert(0, os.path.expanduser("~/pymdl/src"))
sys.path.insert(0, os.path.expanduser("~/pymdl/tools"))
import era_compiler as EC, pymdl
from pymdl import eval as _ev
EC.stage("/tmp/pymdl-era-compiler")
ip, ev = EC.load("/tmp/pymdl-era-compiler")
orig = _ev._apply_index
cap = []
def traced(interp, idx, args, decl=None):
    try:
        return orig(interp, idx, args, decl)
    except Exception as e:
        if "ARG-WRONG-TYPE" in str(e) and not cap:
            cap.append(1)
            st = args[0]
            print("  OFFSET %s applied to a %s" % (idx, getattr(st, "type_name", type(st).__name__)))
            print("  value : %s" % pymdl.unparse(st)[:140])
            print("  decl  : %s" % pymdl.unparse(decl)[:140])
            forms = []
            for fr in inspect.stack()[1:60]:
                cf = fr.frame.f_locals.get("call_form")
                if cf is not None:
                    t = pymdl.unparse(cf)[:100]
                    if not forms or forms[-1] != t: forms.append(t)
            for f in forms[:6]: print("   ", f)
        raise
_ev._apply_index = traced
EC.compile_function(ip, ev, "TC", '<DEFINE TC (A) <TYPE-C .A>>', verbose=False)
