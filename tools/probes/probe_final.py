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
for label, keep in (("independent (original restored)", False),
                    ("cumulative / self-hosting", True)):
    ok = 0; errs = {}
    for nm, obl, v in cands[:60]:
        ip.out = io.StringIO()
        try:
            signal.alarm(120)
            _ev.apply_evaluated(ip, comp, [pymdl.types.Atom(nm, obl)])
            if getattr(ip.gval(nm, obl), "type_name", None) == "RSUBR":
                ok += 1
            else:
                errs.setdefault("not an RSUBR", []).append(nm)
        except Exception as e:
            errs.setdefault("%s: %s" % (type(e).__name__, str(e)[:46]), []).append(nm)
        finally:
            signal.alarm(0)
            if not keep:
                ip.setg(nm, v, obl)
    print("%-34s %d/60" % (label, ok))
    for k, vs in sorted(errs.items(), key=lambda kv: -len(kv[1]))[:4]:
        print("     %-48s %2d  %s" % (k, len(vs), " ".join(vs[:3])))
    if keep: break
    # restore everything before the cumulative pass
    for nm, obl, v in cands[:60]:
        ip.setg(nm, v, obl)
