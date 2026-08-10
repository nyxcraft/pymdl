import sys, os, io, inspect
sys.path.insert(0, os.path.expanduser("~/pymdl/src"))
sys.path.insert(0, os.path.expanduser("~/pymdl/tools"))
import era_compiler as EC, pymdl
from pymdl.subrs import builtins2
EC.stage("/tmp/pymdl-era-compiler")
ip, ev = EC.load("/tmp/pymdl-era-compiler")
orig = builtins2.word_val
cap = []
def traced(o):
    try:
        return orig(o)
    except Exception:
        if not cap:
            cap.append(1)
            print("  word_val got: %s  TYPE=%s PRIMTYPE=%s" %
                  (pymdl.unparse(o)[:70], getattr(o, "type_name", "?"),
                   getattr(o, "primtype", "?")))
            forms = []
            for fr in inspect.stack()[1:60]:
                cf = fr.frame.f_locals.get("call_form")
                if cf is not None:
                    x = pymdl.unparse(cf)[:96]
                    if not forms or forms[-1] != x: forms.append(x)
            for f in forms[:5]: print("   ", f)
        raise
builtins2.word_val = traced
EC.compile_function(ip, ev, "READST",
                    '<DEFINE READST (BUF CHN) <READSTRING .BUF .CHN>>', verbose=False)
