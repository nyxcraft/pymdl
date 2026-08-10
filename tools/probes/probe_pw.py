import sys, os, io, signal, inspect
sys.path.insert(0, os.path.expanduser("~/pymdl/src"))
sys.path.insert(0, os.path.expanduser("~/pymdl/tools"))
import era_compiler as EC, pymdl
from pymdl import eval as _ev
from pymdl.subrs import type_ops
EC.stage("/tmp/pymdl-era-compiler")
ip, ev = EC.load("/tmp/pymdl-era-compiler")
orig = type_ops.s_chtype
cap = []
def traced(interp2, args):
    try:
        return orig(interp2, args)
    except Exception:
        if not cap:
            cap.append(1)
            o, t = args[0], args[1]
            print("  CHTYPE %s (TYPE=%s PRIMTYPE=%s) -> %s" %
                  (pymdl.unparse(o)[:48], getattr(o, "type_name", "?"),
                   getattr(o, "primtype", "?"), pymdl.unparse(t)))
            forms = []
            for fr in inspect.stack()[1:70]:
                cf = fr.frame.f_locals.get("call_form")
                if cf is not None:
                    t = pymdl.unparse(cf)[:100]
                    if not forms or forms[-1] != t: forms.append(t)
            for f in forms[:6]: print("   ", f)
        raise
type_ops.s_chtype = traced
ip.gval('CHTYPE').fn = traced
comp = None
for onm, ob in list(ip.oblists.items()):
    a = ob.table.get("COMPILE")
    if a is not None and ip.gassigned(a.name, a.oblist):
        comp = ip.gval(a.name, a.oblist)
for (nm, obl), v in list(ip.gvals.items()):
    if nm == "RPACKAGE" and getattr(v, "type_name", None) == "FUNCTION":
        print("  source:", pymdl.unparse(v)[:200])
        ip.out = io.StringIO()
        try:
            signal.alarm(180)
            _ev.apply_evaluated(ip, comp, [pymdl.types.Atom(nm, obl)])
        except Exception as e:
            print("  ERR:", str(e)[:50])
        finally:
            signal.alarm(0)
        break
