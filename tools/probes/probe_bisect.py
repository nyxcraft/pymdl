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
CANARY = '<DEFINE CANARY (X) #DECL ((VALUE) FIX (X) FIX) <+ .X 1>>'
def canary_ok():
    atom = _ev.evaluate(ip, Reader(CANARY, ip).read())
    ip.out = io.StringIO()
    try:
        signal.alarm(120)
        _ev.apply_evaluated(ip, comp, [atom])
        r = ip.gval(atom.name, atom.oblist)
        if getattr(r, "type_name", None) != "RSUBR":
            return "not an RSUBR"
        w = r.items[0].items[0]
        w = w.value if hasattr(w, "value") else 0
        return "ok" if ((w >> 18) & 0o17) == 0o11 else "idx=%o" % ((w >> 18) & 0o17)
    except Exception as e:
        return "%s" % str(e)[:34]
    finally:
        signal.alarm(0)
print("  canary before anything:", canary_ok())
cands = [(nm, obl, v) for (nm, obl), v in list(ip.gvals.items())
         if getattr(v, "type_name", None) == "FUNCTION"]
cands.sort(key=lambda t: len(pymdl.unparse(t[2])))
for nm, obl, v in cands[:60]:
    if nm == "CANARY":
        continue
    ip.out = io.StringIO()
    try:
        signal.alarm(120)
        _ev.apply_evaluated(ip, comp, [pymdl.types.Atom(nm, obl)])
    except Exception:
        pass
    finally:
        signal.alarm(0)
    st = canary_ok()
    if st != "ok":
        print("  canary broke right after compiling: %s   (%s)" % (nm, st))
        print("     source: %s" % pymdl.unparse(v)[:110])
        break
