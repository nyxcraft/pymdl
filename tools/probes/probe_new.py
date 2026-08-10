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
hits = []
for d in (3, 9):
    start = (N * d) // 10
    for nm, obl, v, ln in cands[start:start + 12]:
        ip.out = io.StringIO()
        try:
            signal.alarm(180)
            _ev.apply_evaluated(ip, comp, [pymdl.types.Atom(nm, obl)])
        except Exception as e:
            if "unbound atom: NEW" in str(e):
                hits.append((nm, ln, v))
        finally:
            signal.alarm(0); ip.setg(nm, v, obl)
for nm, ln, v in hits[:3]:
    print("=== %s (%d chars)" % (nm, ln))
    src = pymdl.unparse(v)
    import re
    for m in re.finditer(r"\S*NEW\S*", src):
        print("    mentions:", m.group(0)[:60])
        break
    print("   ", src[:220])
