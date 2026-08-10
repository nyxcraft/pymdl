import sys, os, io, signal, inspect
sys.path.insert(0, os.path.expanduser("~/pymdl/src"))
sys.path.insert(0, os.path.expanduser("~/pymdl/tools"))
import era_compiler as EC, pymdl
from pymdl import eval as _ev
EC.stage("/tmp/pymdl-era-compiler")
ip, ev = EC.load("/tmp/pymdl-era-compiler")
comp = None
for onm, ob in list(ip.oblists.items()):
    a = ob.table.get("COMPILE")
    if a is not None and ip.gassigned(a.name, a.oblist):
        comp = ip.gval(a.name, a.oblist)
cands = [(nm, obl, v, len(pymdl.unparse(v))) for (nm, obl), v in list(ip.gvals.items())
         if getattr(v, "type_name", None) == "FUNCTION"]
cands.sort(key=lambda t: t[3])
N = len(cands)
orig = _ev._as_items
cap = []
def traced(obj):
    try:
        return orig(obj)
    except Exception:
        if not cap:
            cap.append(1)
            print("  spliced: %s (TYPE=%s)" % (pymdl.unparse(obj)[:56],
                                               getattr(obj, "type_name", "?")))
            forms = []
            for fr in inspect.stack()[1:70]:
                x = fr.frame.f_locals.get("call_form") or fr.frame.f_locals.get("seg")
                if x is not None:
                    t = pymdl.unparse(x)[:96]
                    if not forms or forms[-1] != t: forms.append(t)
            for f in forms[:6]: print("   ", f)
        raise
_ev._as_items = traced
for d in (3, 5):
    start = (N * d) // 10
    for nm, obl, v, ln in cands[start:start + 12]:
        if cap: break
        ip.out = io.StringIO()
        try:
            signal.alarm(180)
            _ev.apply_evaluated(ip, comp, [pymdl.types.Atom(nm, obl)])
        except Exception as e:
            if "SEGMENT did not" in str(e):
                print("  === while compiling %s (%d chars)" % (nm, ln))
        finally:
            signal.alarm(0); ip.setg(nm, v, obl)
    if cap: break
