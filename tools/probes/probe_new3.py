import sys, os, io, signal
sys.path.insert(0, os.path.expanduser("~/pymdl/src"))
sys.path.insert(0, os.path.expanduser("~/pymdl/tools"))
import era_compiler as EC, pymdl
from pymdl import eval as _ev
from pymdl.env import Interpreter
EC.stage("/tmp/pymdl-era-compiler")
ip, ev = EC.load("/tmp/pymdl-era-compiler")
def shallow(x):
    if x is None: return "<unbound>"
    tn = getattr(x, "type_name", type(x).__name__)
    if tn == "ATOM": return "ATOM %s!-%s" % (x.name, x.oblist)
    try:
        return "%s%s" % (tn, [getattr(e, "type_name", "?") for e in list(x.items)[:3]])
    except Exception:
        return tn
orig = Interpreter.lval
cap = []
def traced(self, name, *a, **k):
    try:
        return orig(self, name, *a, **k)
    except Exception:
        if name == "NEW" and not cap:
            cap.append(1)
            for v in ("NONO", "TEM"):
                st = self.lvals.get(v)
                print("  .%-5s = %s" % (v, shallow(st[-1] if st else None)))
            # the two DATUM slots each side compares
            for v in ("NONO", "TEM"):
                st = self.lvals.get(v)
                o = st[-1] if st else None
                try:
                    items = list(o.items)
                    print("     %s: DATTYP=%s  DATVAL=%s"
                          % (v, shallow(items[0]), shallow(items[1])))
                except Exception as e:
                    print("     %s: (not a 2-list) %s" % (v, e))
        raise
Interpreter.lval = traced
comp = None
for onm, ob in list(ip.oblists.items()):
    a = ob.table.get("COMPILE")
    if a is not None and ip.gassigned(a.name, a.oblist):
        comp = ip.gval(a.name, a.oblist)
for (nm, obl), v in list(ip.gvals.items()):
    if nm == "LP" and getattr(v, "type_name", None) == "FUNCTION":
        ip.out = io.StringIO()
        try:
            signal.alarm(180)
            _ev.apply_evaluated(ip, comp, [pymdl.types.Atom(nm, obl)])
        except Exception as e:
            print("  ERR:", str(e)[:44])
        finally:
            signal.alarm(0)
        break
