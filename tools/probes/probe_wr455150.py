"""Who allocates and who writes (or fails to write) the zeroed vector
behind the persistent-machine RSUBR-ENTRY frontier.

LESSON (recorded the hard way): replay is deterministic only PER PROBE
VARIANT -- each probe's patches shift allocation order, so a fixed
address watched from another probe's run is the wrong address here.
Find it dynamically: journal all heap writes (addr -> last pc) and all
alloc ranges; trigger on the sick unmarshal; report the covering alloc
and the journal for its range."""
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
EV = []
ALLOCS = []
WRJ = {}
_wr = P.Machine.wr
def wr(self, a, v):
    a2 = a & P.W18
    if a2 >= 0o400000:
        WRJ[a2] = (self.pc, v & P.W36)
    _wr(self, a, v)
P.Machine.wr = wr
_al = P._Marshal.alloc
def alloc(self, n):
    r = _al(self, n)
    ALLOCS.append((r, n))
    return r
P._Marshal.alloc = alloc
from pymdl import types as T
_um = P._unmarshal
def um(m, tw, vw):
    r = _um(m, tw, vw)
    if (getattr(r, "type_name", "") in T._RSUBR_TYPES
            and getattr(r, "items", None)
            and getattr(r.items[0], "type_name", "") == "LOSE"
            and not getattr(um, "d", 0)):
        um.d = 1
        a = vw & P.W18
        print("=== sick at %o (tw=%012o) ===" % (a, tw & P.W36))
        cov = [(r0, n0) for r0, n0 in ALLOCS if r0 <= a < r0 + n0]
        print("covering allocs:", [(oct(r0), n0) for r0, n0 in cov[-3:]])
        for k in range(6):
            j = WRJ.get(a + k)
            print("  word %o: journal=%s" %
                  (a + k, ("pc=%o val=%012o" % j) if j else "NEVER WRITTEN"))
    return r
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
print("events at %o-%o:" % (LO, HI))
for row in EV:
    print("  ", row)
