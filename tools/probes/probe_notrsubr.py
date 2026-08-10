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
N = len(cands)
found = 0
for d in (7, 9):
    start = (N * d) // 10
    for nm, obl, v, ln in cands[start:start + 12]:
        if found >= 3: break
        ip.out = io.StringIO()
        try:
            signal.alarm(180)
            r = _ev.apply_evaluated(ip, comp, [pymdl.types.Atom(nm, obl)])
            got = ip.gval(nm, obl)
            if getattr(got, "type_name", None) != "RSUBR":
                found += 1
                print("=== %s (%d chars) -> stayed %s; COMPILE returned %s"
                      % (nm, ln, getattr(got, "type_name", "?"),
                         pymdl.unparse(r)[:40]))
                out = " ".join(ip.out.getvalue().split())
                print("    compiler said: %s" % out[:260])
        except Exception:
            pass
        finally:
            signal.alarm(0); ip.setg(nm, v, obl)
