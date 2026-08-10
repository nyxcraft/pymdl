import sys, os, io, signal
sys.path.insert(0, os.path.expanduser("~/pymdl/src"))
sys.path.insert(0, os.path.expanduser("~/pymdl/tools"))
import era_compiler as EC, pymdl
from pymdl import eval as _ev
from pymdl import pdp10 as P
from pymdl.reader import Reader
EC.stage("/tmp/pymdl-era-fbin")
EC.stage_fbins("/tmp/pymdl-era-fbin")
ip, ev = EC.load("/tmp/pymdl-era-fbin")
ip._deep_newtypes = True
ip._pdp10_budget = 100_000_000
_ap = _ev.apply_evaluated
def ap(interp, fn, args, **k):
    if args and getattr(args[0], "name", "") == "INCONSISTANCY":
        m = ap.m
        if m is not None:
            print("=== BAD ADDRESS call state ===")
            print("pc=%o" % m.pc)
            for r in (1, 2, 3, 4, 5, 0o13):
                print("  ac%02o=%012o" % (r, m.ac[r] & P.W36))
            tp = m.ac[0o13] & P.W18
            for a in range(tp - 11, tp + 1):
                print("  tp[%o]=%012o" % (a, m.rd(a) & P.W36))
    return _ap(interp, fn, args, **k)
ap.m = None
_ev.apply_evaluated = ap
_run = P.Machine.run
def run(self):
    ap.m = self
    return _run(self)
P.Machine.run = run
comp = None
for onm, ob in list(ip.oblists.items()):
    x = ob.table.get("COMPILE")
    if x is not None and ip.gassigned(x.name, x.oblist):
        comp = ip.gval(x.name, x.oblist)
name, src2, call, want = EC.SAMPLES[0]
atom = _ev.evaluate(ip, Reader(src2, ip).read())
ip.out = io.StringIO()
try:
    signal.alarm(1500)
    _ev.apply_evaluated(ip, comp, [atom])
    print("ONE: OK?!")
except Exception as e:
    print("ONE:", str(e)[:100])
finally:
    signal.alarm(0)
