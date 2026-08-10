import sys, os, io, signal
sys.path.insert(0, os.path.expanduser("~/pymdl/src"))
sys.path.insert(0, os.path.expanduser("~/pymdl/tools"))
import era_compiler as EC, pymdl
import pymdl.pdp10 as P
from pymdl import eval as _ev
EC.stage("/tmp/pymdl-era-compiler")
ip, ev = EC.load("/tmp/pymdl-era-compiler")
seen = []
orig_run = P.Machine.run
# hook the ATOSQ service by wrapping services after each machine build
orig_ex = P.execute_rsubr
def traced(interp, rsubr, args, code=None, entry=0):
    return orig_ex(interp, rsubr, args, code, entry)
# simpler: wrap the squoze table lookup inside atosq by tracing _objects misses
orig_sq = P._symbol_addresses
comp = None
for onm, ob in list(ip.oblists.items()):
    a = ob.table.get("COMPILE")
    if a is not None and ip.gassigned(a.name, a.oblist):
        comp = ip.gval(a.name, a.oblist)
# instrument: report every ATOSQ call's E and what is at that address
import pymdl.types as T
orig_step = P.Machine.step
def step(self):
    pc = self.pc & P.W18
    svc = self.services.get(pc)
    if svc is not None and len(seen) < 4:
        nm = None
        for k, v in self.services.items():
            pass
        if pc == 0o756137:                     # ATOSQ
            e = self.ac[0o05] & P.W18
            o = getattr(self, "_objects", {}).get(e)
            seen.append(1)
            print("  ATOSQ E=%06o  object there: %s (%s)  word=%s"
                  % (e, getattr(o, "name", o), getattr(o, "type_name", "-"),
                     getattr(o, "word", None)))
    return orig_step(self)
P.Machine.step = step
for (nm, obl), v in list(ip.gvals.items()):
    if nm == "RPACKAGE" and getattr(v, "type_name", None) == "FUNCTION":
        ip.out = io.StringIO()
        try:
            signal.alarm(180)
            _ev.apply_evaluated(ip, comp, [pymdl.types.Atom(nm, obl)])
        except Exception as e:
            print("  ERR:", str(e)[:44])
        finally:
            signal.alarm(0)
        break
