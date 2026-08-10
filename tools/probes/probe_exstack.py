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

OPEN = []
_pc = P.execute_pcode
def pc(interp, rsubr, args, pcode, entry=None):
    OPEN.append(("pcode", getattr(pcode, "_pcode_name", "?"),
                 getattr(pcode, "_pcode_offset", 0), entry))
    try:
        return _pc(interp, rsubr, args, pcode, entry=entry)
    finally:
        OPEN.pop()
P.execute_pcode = pc
_lval = ip.lval
def lval(name, *a, **k):
    try:
        return _lval(name, *a, **k)
    except Exception:
        if name == "GFRMID":
            print("=== open compiled executes at GFRMID miss ===")
            for fr in OPEN:
                print("  ", fr)
        raise
ip.lval = lval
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
