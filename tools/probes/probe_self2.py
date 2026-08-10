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
cands = [(nm, obl, v) for (nm, obl), v in list(ip.gvals.items())
         if getattr(v, "type_name", None) == "FUNCTION"]
cands.sort(key=lambda t: len(pymdl.unparse(t[2])))
sample = cands[:60]
ok = 0; errs = {}
for nm, obl, v in sample:
    ip.out = io.StringIO()
    try:
        signal.alarm(120)
        _ev.apply_evaluated(ip, comp, [pymdl.types.Atom(nm, obl)])
        got = ip.gval(nm, obl)
        if getattr(got, "type_name", None) == "RSUBR":
            ok += 1
        else:
            errs.setdefault("not an RSUBR", []).append(nm)
    except Exception as e:
        errs.setdefault("%s: %s" % (type(e).__name__, str(e)[:48]), []).append(nm)
    finally:
        signal.alarm(0)
        ip.setg(nm, v, obl)          # restore the FUNCTION: each compile independent
print("INDEPENDENT compiles (original restored each time): %d/%d" % (ok, len(sample)))
for k, vs in sorted(errs.items(), key=lambda kv: -len(kv[1])):
    print("  %-50s %2d  %s" % (k, len(vs), " ".join(vs[:4])))
