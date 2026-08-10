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
def try_compile(nm):
    for onm, ob in list(ip.oblists.items()):
        a = ob.table.get(nm)
        if a is not None and ip.gassigned(a.name, a.oblist):
            v = ip.gval(a.name, a.oblist)
            if getattr(v, "type_name", None) != "FUNCTION":
                continue
            ip.out = io.StringIO()
            try:
                signal.alarm(180)
                _ev.apply_evaluated(ip, comp, [a])
                r = ip.gval(a.name, a.oblist)
                out = " ".join(ip.out.getvalue().split())
                ip.setg(a.name, v, a.oblist)
                return getattr(r, "type_name", "?"), out[:120]
            except Exception as e:
                ip.setg(a.name, v, a.oblist)
                return "ERR", str(e)[:60]
            finally:
                signal.alarm(0)
    return "?", "not found"
print("  before:", try_compile("SAVE:RES"))
# replace the SEGMENT pattern with the plain one and retry
allacs = None
for onm, ob in list(ip.oblists.items()):
    a = ob.table.get("ALLACS")
    if a is not None and ip.gassigned(a.name, a.oblist):
        allacs = a; break
pat = _ev.evaluate(ip, Reader("'<UVECTOR [8 AC!-COMPDEC]>", ip).read())
putdecl = ip.gval("PUT-DECL")
_ev.apply_evaluated(ip, putdecl, [allacs, pat])
getdecl = ip.gval("GET-DECL")
print("  ALLACS DECL now:", pymdl.unparse(_ev.apply_evaluated(ip, getdecl, [allacs])))
print("  after :", try_compile("SAVE:RES"))
