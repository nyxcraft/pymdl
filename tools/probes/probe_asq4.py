import sys, os, io, signal
sys.path.insert(0, os.path.expanduser("~/pymdl/src"))
sys.path.insert(0, os.path.expanduser("~/pymdl/tools"))
import era_compiler as EC, pymdl
import pymdl.pdp10 as P
from pymdl import eval as _ev
EC.stage("/tmp/pymdl-era-compiler")
ip, ev = EC.load("/tmp/pymdl-era-compiler")
orig_run = P.Machine.run
seen = []
def run(self):
    svcs = self.services
    tgt = 0o756137
    if tgt in svcs and not getattr(self, "_asqhook", False):
        self._asqhook = True
        base = svcs[tgt]
        def hooked(mach, _b=base):
            if len(seen) < 4:
                e = mach.ac[0o05] & P.W18
                o = getattr(mach, "_objects", {}).get(e)
                seen.append(1)
                print("  ATOSQ E=%06o  _objects[E]=%s (%s)  word=%s"
                      % (e, getattr(o, "name", o), getattr(o, "type_name", "-"),
                         getattr(o, "word", None)))
            return _b(mach)
        svcs[tgt] = hooked
    return orig_run(self)
P.Machine.run = run
comp = None
for onm, ob in list(ip.oblists.items()):
    a = ob.table.get("COMPILE")
    if a is not None and ip.gassigned(a.name, a.oblist):
        comp = ip.gval(a.name, a.oblist)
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
