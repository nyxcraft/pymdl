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
WATCH = 0o6026
WRITES = []
_wr = P.Machine.wr
def wr(self, a, v):
    if (a & P.W18) == WATCH:
        WRITES.append((self.pc, v & P.W36))
    _wr(self, a, v)
P.Machine.wr = wr
_step = P.Machine.step
def step(self):
    _step(self)
    tp = self.ac[0o13] & P.W18
    if (tp < 0o5000 or tp > 0o7000) and WRITES is not None:
        print("TP dead at pc=%o; last writers of %o:" % (self.pc, WATCH))
        for pc2, v in WRITES[-8:]:
            print("  pc=%06o wrote %012o" % (pc2, v))
        raise P.Halt("WATCH")
P.Machine.step = step
comp = None
for onm, ob in list(ip.oblists.items()):
    x = ob.table.get("COMPILE")
    if x is not None and ip.gassigned(x.name, x.oblist):
        comp = ip.gval(x.name, x.oblist)
name, src2, call, want = EC.SAMPLES[0]
atom = _ev.evaluate(ip, Reader(src2, ip).read())
ip.out = io.StringIO()
try:
    signal.alarm(1800)
    _ev.apply_evaluated(ip, comp, [atom])
    print("ONE: OK?!")
except Exception as e:
    print("ONE:", str(e)[:100])
finally:
    signal.alarm(0)
