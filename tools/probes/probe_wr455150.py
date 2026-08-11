"""Who allocates and who writes (or fails to write) heap 455150-455155 --
the zeroed vector behind the persistent-machine RSUBR-ENTRY frontier.
Deterministic replay keeps the address stable across runs."""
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
LO, HI = 0o455150, 0o455156
EV = []
_wr = P.Machine.wr
def wr(self, a, v):
    if LO <= (a & P.W18) < HI and len(EV) < 20:
        EV.append(("wr", oct(a & P.W18), "%012o" % (v & P.W36),
                   "pc=%o" % self.pc))
    _wr(self, a, v)
P.Machine.wr = wr
_al = P._Marshal.alloc
def alloc(self, n):
    r = _al(self, n)
    if LO - 8 <= r < HI and len(EV) < 20:
        import traceback
        EV.append(("alloc", oct(r), n,
                   [ln.strip().split("\n")[0][-60:]
                    for ln in traceback.format_stack()[-4:-1]]))
    return r
P._Marshal.alloc = alloc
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
print("events at %o-%o:" % (LO, HI))
for row in EV:
    print("  ", row)
