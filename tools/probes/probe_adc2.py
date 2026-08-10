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
tgt = None
for (nm, obl), v in list(ip.gvals.items()):
    if nm == "ADDRESS:C" and getattr(v, "type_name", None) == "FUNCTION":
        tgt = (nm, obl, v); break
nm, obl, fnc = tgt
def call(what, args):
    ip.out = io.StringIO()
    try:
        signal.alarm(60)
        return pymdl.unparse(_ev.apply_evaluated(ip, what, args))
    except Exception as e:
        return "!! %s: %s" % (type(e).__name__, str(e)[:44])
    finally:
        signal.alarm(0)
A = [pymdl.types.Fix(7), pymdl.types.Fix(8)]
print("  interpreted <ADDRESS:C 7 8>  ->", call(fnc, list(A)))
print("  interpreted <ADDRESS:C 7>    ->", call(fnc, [pymdl.types.Fix(7)]))
ip.out = io.StringIO()
_ev.apply_evaluated(ip, comp, [pymdl.types.Atom(nm, obl)])
r = ip.gval(nm, obl)
print("  compiled to:", getattr(r, "type_name", "?"))
print("  compiled   <ADDRESS:C 7 8>  ->", call(r, list(A)))
print("  compiled   <ADDRESS:C 7>    ->", call(r, [pymdl.types.Fix(7)]))
print("  compiled   <ADDRESS:C>      ->", call(r, []))
