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
tot = {"rsubr": 0, "declined": 0, "pymdl": 0}
for d in (0, 3, 5, 7, 9):
    start = (N * d) // 10
    row = {"rsubr": 0, "declined": 0, "pymdl": 0}
    for nm, obl, v, ln in cands[start:start + 12]:
        ip.out = io.StringIO()
        try:
            signal.alarm(180)
            _ev.apply_evaluated(ip, comp, [pymdl.types.Atom(nm, obl)])
            if getattr(ip.gval(nm, obl), "type_name", None) == "RSUBR":
                row["rsubr"] += 1
            else:
                # the compiler declined: its own MESSAGE ERROR diagnostic
                row["declined"] += 1
        except Exception:
            row["pymdl"] += 1
        finally:
            signal.alarm(0); ip.setg(nm, v, obl)
    for k in row: tot[k] += row[k]
    print("  decile %d:  RSUBR %2d   compiler declined %d   pymdl error %d"
          % (d, row["rsubr"], row["declined"], row["pymdl"]))
print("  ------------------------------------------------------------")
print("  total  :  RSUBR %2d/60   compiler declined %d   pymdl error %d"
      % (tot["rsubr"], tot["declined"], tot["pymdl"]))
