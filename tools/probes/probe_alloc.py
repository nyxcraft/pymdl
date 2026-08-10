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
counts = {}
for nm in ("GETREG", "MUNG-AC", "RET-TMP-AC", "RELREG", "SAVE-STATE", "MERGE-STATE"):
    a, fn = find(nm)
    if fn is None:
        continue
    def mk(nm=nm, fn=fn):
        def h(interp, args, _f=fn, _n=nm):
            counts[_n] = counts.get(_n, 0) + 1
            return _ev.apply_evaluated(interp, _f, list(args))
        return h
    ip.setg(a.name, T.Subr(nm, mk()), a.oblist)
comp = None
for onm, ob in list(ip.oblists.items()):
    x = ob.table.get("COMPILE")
    if x is not None and ip.gassigned(x.name, x.oblist):
        comp = ip.gval(x.name, x.oblist)
for want in ("NFIND-LAB", "FIND-NOD"):
    counts.clear()
    for (nm, obl), v in list(ip.gvals.items()):
        if nm == want and getattr(v, "type_name", None) == "FUNCTION":
            ip.out = io.StringIO()
            try:
                signal.alarm(180)
                _ev.apply_evaluated(ip, comp, [pymdl.types.Atom(nm, obl)])
                st = getattr(ip.gval(nm, obl), "type_name", "?")
            except Exception as e:
                st = "ERR " + str(e)[:26]
            finally:
                signal.alarm(0); ip.setg(nm, v, obl)
            print("  %-10s %-32s %s" % (want, st, dict(sorted(counts.items()))))
            break
