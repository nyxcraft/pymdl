import sys, os, io, signal
sys.path.insert(0, os.path.expanduser("~/pymdl/src"))
sys.path.insert(0, os.path.expanduser("~/pymdl/tools"))
import era_compiler as EC, pymdl
from pymdl import eval as _ev
from pymdl.reader import Reader
EC.stage("/tmp/pymdl-era-compiler")
ip, ev = EC.load("/tmp/pymdl-era-compiler")
comp = None
for onm, ob in list(ip.oblists.items()):
    a = ob.table.get("COMPILE")
    if a is not None and ip.gassigned(a.name, a.oblist):
        comp = ip.gval(a.name, a.oblist)
# every FUNCTION the compiler defined for itself
cands = []
for (nm, obl), v in list(ip.gvals.items()):
    if getattr(v, "type_name", None) == "FUNCTION":
        cands.append((nm, obl, v))
print("FUNCTIONs loaded in the compiler environment:", len(cands))
import random
cands.sort(key=lambda t: len(pymdl.unparse(t[2])))
sample = cands[:40]          # the 40 smallest, to keep the run bounded
ok = fail = 0
errs = {}
for nm, obl, v in sample:
    atom = pymdl.types.Atom(nm, obl)
    ip.out = io.StringIO()
    try:
        signal.alarm(120)
        _ev.apply_evaluated(ip, comp, [atom])
        got = ip.gval(nm, obl)
        if getattr(got, "type_name", None) == "RSUBR":
            ok += 1
        else:
            fail += 1; errs.setdefault("not an RSUBR", []).append(nm)
    except Exception as e:
        fail += 1
        errs.setdefault("%s: %s" % (type(e).__name__, str(e)[:46]), []).append(nm)
    finally:
        signal.alarm(0)
print("compiled to RSUBR: %d/%d" % (ok, len(sample)))
for k, v in sorted(errs.items(), key=lambda kv: -len(kv[1])):
    print("  %-52s %d  %s" % (k, len(v), " ".join(v[:4])))
