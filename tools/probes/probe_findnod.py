import sys, os, io, signal
sys.path.insert(0, os.path.expanduser("~/pymdl/src"))
sys.path.insert(0, os.path.expanduser("~/pymdl/tools"))
import era_compiler as EC, pymdl
from pymdl import eval as _ev, types as T
EC.stage("/tmp/pymdl-era-compiler")
ip, ev = EC.load("/tmp/pymdl-era-compiler")
def find(nm):
    for onm, ob in list(ip.oblists.items()):
        a = ob.table.get(nm)
        if a is not None and ip.gassigned(a.name, a.oblist):
            return a, ip.gval(a.name, a.oblist)
    return None, None
def shallow(x):
    tn = getattr(x, "type_name", type(x).__name__)
    if tn == "ATOM": return "ATOM %s" % x.name
    if tn == "AC":
        try: return "AC#%d" % (id(x.store) % 1000)
        except Exception: return "AC"
    if tn == "DATUM":
        try: return "DATUM(%s, %s)" % tuple(shallow(e) for e in list(x.items)[:2])
        except Exception: return "DATUM"
    return tn
log = []
a, fn = find("PUSH-STRUCS")
def hooked(interp, args, _f=fn):
    if len(log) < 4:
        acs = args[2] if len(args) > 2 else None
        nono = args[4] if len(args) > 4 else None
        log.append("  ACS(GMF)=%s   NONO=%s"
                   % (pymdl.unparse(acs)[:12] if acs is not None else "-", shallow(nono)))
    return _ev.apply_evaluated(interp, _f, list(args))
ip.setg(a.name, T.Subr("PUSH-STRUCS", hooked), a.oblist)
comp = None
for onm, ob in list(ip.oblists.items()):
    x = ob.table.get("COMPILE")
    if x is not None and ip.gassigned(x.name, x.oblist):
        comp = ip.gval(x.name, x.oblist)
for (nm, obl), v in list(ip.gvals.items()):
    if nm == "FIND-NOD" and getattr(v, "type_name", None) == "FUNCTION":
        ip.out = io.StringIO()
        try:
            signal.alarm(180)
            _ev.apply_evaluated(ip, comp, [pymdl.types.Atom(nm, obl)])
            print("  compiled ->", getattr(ip.gval(nm, obl), "type_name", "?"))
        except Exception as e:
            print("  ERR:", str(e)[:46])
        finally:
            signal.alarm(0)
        break
for l in log: print(l)
