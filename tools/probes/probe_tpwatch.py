import sys, os, io, signal, collections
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

RING = collections.deque(maxlen=30)
TRIPPED = []
_step = P.Machine.step
def step(self):
    RING.append((self.pc, self.rd(self.pc), self.ac[0o13] & P.W36))
    _step(self)
    tp = self.ac[0o13]
    r = tp & P.W18
    if not TRIPPED and (r < 0o5000 or r > 0o7000):
        TRIPPED.append(True)
        print("=== TP left sane range: TP=%012o after ===" % (tp & P.W36))
        for pc2, w, tpv in list(RING):
            print("  %06o %012o  tp=%012o" % (pc2, w, tpv))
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
