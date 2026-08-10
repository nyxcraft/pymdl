import sys, os, io, signal, inspect
sys.path.insert(0, os.path.expanduser("~/pymdl/src"))
sys.path.insert(0, os.path.expanduser("~/pymdl/tools"))
import era_compiler as EC, pymdl
from pymdl import eval as _ev
from pymdl.env import Interpreter
EC.stage("/tmp/pymdl-era-compiler")
ip, ev = EC.load("/tmp/pymdl-era-compiler")
orig = Interpreter.lval
cap = []
def traced(self, name, *a, **k):
    try:
        return orig(self, name, *a, **k)
    except Exception:
        if name == "D" and not cap:
            cap.append(1)
            forms = []
            for fr in inspect.stack()[1:70]:
                cf = fr.frame.f_locals.get("call_form")
                if cf is not None:
                    t = pymdl.unparse(cf)[:100]
                    if not forms or forms[-1] != t: forms.append(t)
            print("  .D read here:")
            for f in forms[:6]: print("   ", f)
        raise
Interpreter.lval = traced
comp = None
for onm, ob in list(ip.oblists.items()):
    x = ob.table.get("COMPILE")
    if x is not None and ip.gassigned(x.name, x.oblist):
        comp = ip.gval(x.name, x.oblist)
for (nm, obl), v in list(ip.gvals.items()):
    if nm == "MERGE-STATE" and getattr(v, "type_name", None) == "FUNCTION":
        ip.out = io.StringIO()
        try:
            signal.alarm(300)
            _ev.apply_evaluated(ip, comp, [pymdl.types.Atom(nm, obl)])
            print("  ->", getattr(ip.gval(nm, obl), "type_name", "?"))
        except Exception as e:
            print("  ERR:", str(e)[:44])
        finally:
            signal.alarm(0)
        break
