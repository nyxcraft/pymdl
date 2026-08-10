import sys, os, io, signal
sys.path.insert(0, os.path.expanduser("~/pymdl/src"))
sys.path.insert(0, os.path.expanduser("~/pymdl/tools"))
import era_compiler as EC, pymdl
from pymdl import eval as _ev
EC.stage("/tmp/pymdl-era-compiler")
ip, ev = EC.load("/tmp/pymdl-era-compiler")
# EXPERIMENT ONLY: make every FUNNY-STACK the same ATOM and see what changes
homes = [(onm, ob) for onm, ob in ip.oblists.items()
         if "FUNNY-STACK" in getattr(ob, "table", {})]
print("  FUNNY-STACK interned on:", [h[0] for h in homes])
if homes:
    shared = homes[0][1].table["FUNNY-STACK"]
    for onm, ob in homes:
        ob.table["FUNNY-STACK"] = shared
comp = None
for onm, ob in list(ip.oblists.items()):
    a = ob.table.get("COMPILE")
    if a is not None and ip.gassigned(a.name, a.oblist):
        comp = ip.gval(a.name, a.oblist)
cands = [(nm, obl, v, len(pymdl.unparse(v))) for (nm, obl), v in list(ip.gvals.items())
         if getattr(v, "type_name", None) == "FUNCTION"]
cands.sort(key=lambda t: t[3])
N = len(cands)
for label, d in (("decile 3", 3), ("median", 5), ("decile 7", 7)):
    start = (N * d) // 10
    ok = 0; errs = {}
    for nm, obl, v, ln in cands[start:start + 12]:
        ip.out = io.StringIO()
        try:
            signal.alarm(180)
            _ev.apply_evaluated(ip, comp, [pymdl.types.Atom(nm, obl)])
            if getattr(ip.gval(nm, obl), "type_name", None) == "RSUBR":
                ok += 1
            else:
                errs["not an RSUBR"] = errs.get("not an RSUBR", 0) + 1
        except Exception as e:
            k = str(e)[:32]; errs[k] = errs.get(k, 0) + 1
        finally:
            signal.alarm(0); ip.setg(nm, v, obl)
    top = sorted(errs.items(), key=lambda kv: -kv[1])[:2]
    print("  %-10s %2d/12   %s" % (label, ok,
          "; ".join("%s x%d" % (k, c) for k, c in top)))
