import sys, os, io, signal, inspect
sys.path.insert(0, os.path.expanduser("~/pymdl/src"))
sys.path.insert(0, os.path.expanduser("~/pymdl/tools"))
import era_compiler as EC, pymdl
from pymdl.subrs import type_ops
EC.stage("/tmp/pymdl-era-compiler")
ip, ev = EC.load("/tmp/pymdl-era-compiler")
orig = type_ops.s_chtype
cap = []
def traced(interp, args):
    try:
        return orig(interp, args)
    except Exception as e:
        if "PRIMTYPE" in str(e) and not cap:
            cap.append(1)
            o, t = args[0], args[1]
            print("  CHTYPE %s (TYPE=%s PRIMTYPE=%s) -> %s"
                  % (pymdl.unparse(o)[:70], getattr(o, "type_name", "?"),
                     getattr(o, "primtype", "?"), pymdl.unparse(t)))
            forms = []
            for fr in inspect.stack()[1:60]:
                cf = fr.frame.f_locals.get("call_form")
                if cf is not None:
                    x = pymdl.unparse(cf)[:96]
                    if not forms or forms[-1] != x: forms.append(x)
            for f in forms[:5]: print("   ", f)
        raise
type_ops.s_chtype = traced
ip.gval("CHTYPE").fn = traced
EC.compile_function(ip, ev, "READST",
                    '<DEFINE READST (BUF CHN) <READSTRING .BUF .CHN>>', verbose=False)
