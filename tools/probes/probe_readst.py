import sys, os, io, signal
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
for want in ("READST", "PTYPE-C"):
    for (nm, obl), v in list(ip.gvals.items()):
        if nm == want and getattr(v, "type_name", None) == "FUNCTION":
            print("=== %s : %s" % (nm, pymdl.unparse(v)[:150]))
            ip.out = io.StringIO()
            try:
                signal.alarm(120)
                _ev.apply_evaluated(ip, comp, [pymdl.types.Atom(nm, obl)])
            except Exception as e:
                print("   ERR:", type(e).__name__, str(e)[:150])
            finally:
                signal.alarm(0)
            break
