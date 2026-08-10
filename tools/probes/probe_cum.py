import sys, os, io, signal
sys.path.insert(0, os.path.expanduser("~/pymdl/src"))
sys.path.insert(0, os.path.expanduser("~/pymdl/tools"))
import era_compiler as EC, pymdl
from pymdl import eval as _ev
import pymdl.pdp10 as P
EC.stage("/tmp/pymdl-era-compiler")
ip, ev = EC.load("/tmp/pymdl-era-compiler")
orig = P.execute_rsubr
depth = []
cap = []
def traced(interp, rsubr, args, code=None, entry=0):
    nm = "?"
    try:
        for el in rsubr.items:
            if getattr(el, "type_name", None) == "ATOM":
                nm = el.name; break
    except Exception:
        pass
    depth.append(nm)
    try:
        return orig(interp, rsubr, args, code, entry)
    except Exception as e:
        if "type code 0" in str(e) and not cap:
            cap.append(1)
            print("  failing RSUBR: %s   (call chain: %s)" % (nm, " > ".join(depth[-6:])))
            print("  args: %s" % [pymdl.unparse(a)[:40] for a in args][:4])
        raise
    finally:
        depth.pop()
P.execute_rsubr = traced
comp = None
for onm, ob in list(ip.oblists.items()):
    a = ob.table.get("COMPILE")
    if a is not None and ip.gassigned(a.name, a.oblist):
        comp = ip.gval(a.name, a.oblist)
cands = [(nm, obl, v) for (nm, obl), v in list(ip.gvals.items())
         if getattr(v, "type_name", None) == "FUNCTION"]
cands.sort(key=lambda t: len(pymdl.unparse(t[2])))
for nm, obl, v in cands[:60]:
    if cap: break
    ip.out = io.StringIO()
    try:
        signal.alarm(120)
        _ev.apply_evaluated(ip, comp, [pymdl.types.Atom(nm, obl)])
    except Exception as e:
        if "type code 0" in str(e):
            print("  while compiling:", nm)
            break
    finally:
        signal.alarm(0)
