import sys, os, io, signal
sys.path.insert(0, os.path.expanduser("~/pymdl/src"))
sys.path.insert(0, os.path.expanduser("~/pymdl/tools"))
import era_compiler as EC, pymdl
from pymdl import eval as _ev
from pymdl.env import Interpreter
EC.stage("/tmp/pymdl-era-compiler")
ip, ev = EC.load("/tmp/pymdl-era-compiler")
def gv(nm):
    for onm, ob in list(ip.oblists.items()):
        a = ob.table.get(nm)
        if a is not None and ip.gassigned(a.name, a.oblist):
            return onm, ip.gval(a.name, a.oblist)
    return None, None
for nm in ("NOT-PREF", "LINKED", "NO-RESIDUE", "STORED-RESIDUE",
           "NOT-STORED-RESIDUE", "P-N-CLEAN", "ACPREF"):
    onm, v = gv(nm)
    print("  %-20s %-10s %s" % (nm, onm or "-", pymdl.unparse(v)[:30] if v is not None else "UNASSIGNED"))
# was PREFER-DATUM reached at all, and did ACPREF get set?
pref = []
for onm, ob in list(ip.oblists.items()):
    a = ob.table.get("PREFER-DATUM")
    if a is not None and ip.gassigned(a.name, a.oblist):
        fn = ip.gval(a.name, a.oblist)
        orig = fn
        break
print("  PREFER-DATUM type:", getattr(fn, "type_name", "?"))
