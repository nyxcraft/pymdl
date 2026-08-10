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
OPEN, SEEN = [], []
_pc = P.execute_pcode
def pc(interp, rsubr, args, pcode, entry=None):
    OPEN.append((getattr(pcode, "_pcode_name", "?"),
                 getattr(pcode, "_pcode_offset", 0), entry))
    try:
        return _pc(interp, rsubr, args, pcode, entry=entry)
    finally:
        OPEN.pop()
P.execute_pcode = pc
_um = P._unmarshal
def um(m, tw, vw):
    code = (tw >> 18) & 0o17777
    if code == 0 and (vw & P.W18) == 0 and vw and len(SEEN) < 10:
        SEEN.append((tw & P.W36, vw & P.W36, m.pc, list(OPEN[-2:])))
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
print("anomalous pairs (vw, pc, open executes):")
for tw, vw, mpc, op in SEEN:
    print("  vw=%012o pc=%06o open=%s" % (vw, mpc, op))
