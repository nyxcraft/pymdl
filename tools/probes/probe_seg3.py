import sys, os, io, signal, inspect
sys.path.insert(0, os.path.expanduser("~/pymdl/src"))
sys.path.insert(0, os.path.expanduser("~/pymdl/tools"))
import era_compiler as EC, pymdl
from pymdl import eval as _ev
EC.stage("/tmp/pymdl-era-compiler")
ip, ev = EC.load("/tmp/pymdl-era-compiler")
orig = _ev._as_items
cap = []
def traced(obj):
    try:
        return orig(obj)
    except Exception:
        if not cap:
            cap.append(1)
            print("  spliced value was: %s  (TYPE=%s)" %
                  (pymdl.unparse(obj)[:60], getattr(obj, "type_name", "?")))
            forms = []
            for fr in inspect.stack()[1:70]:
                cf = fr.frame.f_locals.get("call_form")
                sg = fr.frame.f_locals.get("seg")
                x = cf if cf is not None else sg
                if x is not None:
                    t = pymdl.unparse(x)[:100]
                    if not forms or forms[-1] != t: forms.append(t)
            for f in forms[:7]: print("   ", f)
        raise
_ev._as_items = traced
comp = None
for onm, ob in list(ip.oblists.items()):
    a = ob.table.get("COMPILE")
    if a is not None and ip.gassigned(a.name, a.oblist):
        comp = ip.gval(a.name, a.oblist)
for (nm, obl), v in list(ip.gvals.items()):
    if nm == "PUSH:ATB" and getattr(v, "type_name", None) == "FUNCTION":
        ip.out = io.StringIO()
        try:
            signal.alarm(120)
            _ev.apply_evaluated(ip, comp, [pymdl.types.Atom(nm, obl)])
        except Exception as e:
            print("  ERR:", str(e)[:60])
        finally:
            signal.alarm(0)
        break
