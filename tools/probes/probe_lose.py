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
SEEN = []
_um = P._unmarshal
def um(m, tw, vw):
    code = (tw >> 18) & 0o17777
    if code == 0 and (vw & P.W18) == 0 and vw and len(SEEN) < 12:
        SEEN.append((tw & P.W36, vw & P.W36, m.pc,
                     [(m.rd(m.pc - k) & P.W36) for k in range(1, 4)]))
    return _um(m, tw, vw)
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
print("zero-typed pairs (tw, vw, pc, prev 3 words):")
for tw, vw, pc, prev in SEEN:
    print("  tw=%012o vw=%012o pc=%06o prev=%s" %
          (tw, vw, pc, " ".join("%012o" % w for w in prev)))
