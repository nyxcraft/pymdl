import sys, os, io
sys.path.insert(0, os.path.expanduser("~/pymdl/src"))
sys.path.insert(0, os.path.expanduser("~/pymdl/tools"))
import era_compiler as EC, pymdl
import pymdl.pdp10 as P
from pymdl import eval as _ev
EC.stage("/tmp/pymdl-era-compiler")
ip, ev = EC.load("/tmp/pymdl-era-compiler")
# trace every instruction of the compiled PUT-FLUSH
orig_step = P.Machine.step
log = []
def step(self):
    pc = self.pc & P.W18
    if 0o10000 <= pc <= 0o10020:
        w = self.rd(pc)
        op = (w >> 27) & 0o777
        log.append("  %06o op%03o  TP=%06o  (TP)=%012o  -1(TP)=%012o"
                   % (pc, op, self.ac[P.AC_TP] & P.W18,
                      self.rd(self.ac[P.AC_TP] & P.W18),
                      self.rd((self.ac[P.AC_TP] - 1) & P.W18)))
    return orig_step(self)
P.Machine.step = step
fn = None
for onm, ob in list(ip.oblists.items()):
    a = ob.table.get("COMPILE")
    if a is not None and ip.gassigned(a.name, a.oblist):
        fn = ip.gval(a.name, a.oblist)
for (n2, obl), v in list(ip.gvals.items()):
    if n2 == "PUT-FLUSH" and getattr(v, "type_name", None) == "FUNCTION":
        ip.out = io.StringIO()
        _ev.apply_evaluated(ip, fn, [pymdl.types.Atom(n2, obl)])
        r = ip.gval(n2, obl)
        print("compiled:", r.type_name)
        log.clear()
        try:
            print("call ->", pymdl.unparse(
                _ev.apply_evaluated(ip, r, [pymdl.types.Atom("ALL")])))
        except Exception as e:
            print("ERR:", type(e).__name__, str(e)[:60])
        for l in log[:14]:
            print(l)
        break
