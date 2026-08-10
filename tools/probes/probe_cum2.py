import sys, os, io, signal
sys.path.insert(0, os.path.expanduser("~/pymdl/src"))
sys.path.insert(0, os.path.expanduser("~/pymdl/tools"))
import era_compiler as EC, pymdl
from pymdl import eval as _ev
import pymdl.pdp10 as P
EC.stage("/tmp/pymdl-era-compiler")
ip, ev = EC.load("/tmp/pymdl-era-compiler")
ring = []
orig_step = P.Machine.step
def step(self):
    pc = self.pc & P.W18
    w = self.rd(pc)
    ring.append((pc, (w >> 27) & 0o777, (w >> 18) & 0o17, w & 0o777777,
                 self.ac[P.AC_TP] & P.W18, self.ac[P.AC_AB] & P.W36))
    if len(ring) > 12: ring.pop(0)
    return orig_step(self)
P.Machine.step = step
orig_unm = P._unmarshal
cap = []
def unm(mach, tw, vw):
    try:
        return orig_unm(mach, tw, vw)
    except Exception:
        if not cap:
            cap.append(1)
            print("  last instructions before the bad unmarshal:")
            for pc, op, idx, y, tp, ab in ring:
                print("    %06o op%03o idx=%o y=%06o TP=%06o AB=%012o"
                      % (pc, op, idx, y, tp, ab))
            tp = mach.ac[P.AC_TP] & P.W18
            print("  TP window:", " ".join("%012o" % mach.rd((tp-k) & P.W18)
                                           for k in range(5, -1, -1)))
        raise
P._unmarshal = unm
comp = None
for onm, ob in list(ip.oblists.items()):
    a = ob.table.get("COMPILE")
    if a is not None and ip.gassigned(a.name, a.oblist):
        comp = ip.gval(a.name, a.oblist)
cands = [(nm, obl, v) for (nm, obl), v in list(ip.gvals.items())
         if getattr(v, "type_name", None) == "FUNCTION"]
cands.sort(key=lambda t: len(pymdl.unparse(t[2])))
for nm, obl, v in cands[:60]:
    if cap: break
    ip.out = io.StringIO()
    try:
        signal.alarm(120)
        _ev.apply_evaluated(ip, comp, [pymdl.types.Atom(nm, obl)])
    except Exception:
        pass
    finally:
        signal.alarm(0)
