import sys, os, io, signal
sys.path.insert(0, os.path.expanduser("~/pymdl/src"))
sys.path.insert(0, os.path.expanduser("~/pymdl/tools"))
import era_compiler as EC, pymdl
from pymdl import eval as _ev, types as T
from pymdl.env import Interpreter
EC.stage("/tmp/pymdl-era-compiler")
ip, ev = EC.load("/tmp/pymdl-era-compiler")
log = []
def find(nm):
    for onm, ob in list(ip.oblists.items()):
        a = ob.table.get(nm)
        if a is not None and ip.gassigned(a.name, a.oblist):
            return a, ip.gval(a.name, a.oblist)
    return None, None
def acid(x):
    """A short identity for an AC object."""
    if getattr(x, "type_name", None) != "AC":
        return getattr(x, "name", getattr(x, "type_name", "?"))
    try:
        return "AC@%d" % (id(x.store) % 10000)
    except Exception:
        return "AC?"
def wrap(nm, label):
    a, fn = find(nm)
    if fn is None:
        print("  (%s not found)" % nm); return
    def hooked(interp, args, _f=fn, _l=label):
        r = _ev.apply_evaluated(interp, _f, list(args))
        if len(log) < 40:
            log.append("  %-13s args=%s -> %s" % (_l, [acid(x) for x in args][:2], acid(r)))
        return r
    ip.setg(a.name, T.Subr(nm, hooked), a.oblist)
wrap("PREFER-DATUM", "PREFER-DATUM")
wrap("GETREG", "GETREG")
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
for l in log[-14:]:
    print(l)
