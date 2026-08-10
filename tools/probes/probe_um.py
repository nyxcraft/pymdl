import sys, os, io, signal, traceback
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
import collections
RING = collections.deque(maxlen=60)
_step = P.Machine.step
def step(self):
    RING.append((self.pc, self.rd(self.pc)))
    _step(self)
P.Machine.step = step
_um = P._unmarshal
def um(m, tw, vw):
    try:
        return _um(m, tw, vw)
    except Exception as e:
        if "8174" in str(e) or "type code" in str(e):
            print("unmarshal fail tw=%012o vw=%012o pc=%o" %
                  (tw & P.W36, vw & P.W36, m.pc))
            print("A=%o TP=%012o" % (m.ac[1] & P.W18, m.ac[0o13] & P.W36))
            tp = m.ac[0o13] & P.W18
            for a in range(tp - 20, tp + 1):
                print("  tp[%o]=%012o" % (a, m.rd(a) & P.W36))
            print("last PCs:")
            for pc2, w in list(RING)[-40:]:
                print("  %06o %012o" % (pc2, w))
        raise
P._unmarshal = um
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
