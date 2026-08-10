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
cands = [(nm, obl, v, len(pymdl.unparse(v))) for (nm, obl), v in list(ip.gvals.items())
         if getattr(v, "type_name", None) == "FUNCTION"]
cands.sort(key=lambda t: t[3])
hits = []
for nm, obl, v, ln in cands[:400]:
    ip.out = io.StringIO()
    try:
        signal.alarm(120)
        _ev.apply_evaluated(ip, comp, [pymdl.types.Atom(nm, obl)])
    except Exception as e:
        if "SEGMENT did not evaluate" in str(e):
            hits.append((nm, obl, v, ln))
            if len(hits) >= 3:
                break
    finally:
        signal.alarm(0)
        ip.setg(nm, v, obl)
for nm, obl, v, ln in hits:
    print("=== %s (%d chars)" % (nm, ln))
    print(pymdl.unparse(v)[:400])
    print()
