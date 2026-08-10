"""GFRMID extent: WHERE in the event stream do bind/unbind sit, and what
   runs between the unbind and the failing read?"""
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

LOG = []
_bind, _unbind = ip.bind, ip.unbind
def bind(name, value):
    LOG.append(("bind", name))
    return _bind(name, value)
def unbind(name):
    LOG.append(("unbind", name))
    return _unbind(name)
ip.bind, ip.unbind = bind, unbind
# also log each compiled execute: which rsubr/entry, to place VARS's run
_ex = P.execute_rsubr
def ex(interp, rsubr, args, code=None, entry=0, m_base=None):
    c = code if code is not None else rsubr.items[0]
    LOG.append(("exec", "entry=%o len=%o" % (entry, len(c.items))))
    try:
        return _ex(interp, rsubr, args, code=code, entry=entry, m_base=m_base)
    finally:
        LOG.append(("exit", "entry=%o" % entry))
P.execute_rsubr = ex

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
idx = [i for i, x in enumerate(LOG) if x[1] == "GFRMID"]
print("GFRMID at positions:", idx, "of", len(LOG))
if idx:
    lo = idx[-1]
    print("=== events after the GFRMID unbind ===")
    for k in range(lo, min(lo + 30, len(LOG))):
        print("  %4d %s %s" % (k, LOG[k][0], LOG[k][1]))
    print("=== events just before the bind ===")
    for k in range(max(0, idx[0] - 8), idx[0] + 2):
        print("  %4d %s %s" % (k, LOG[k][0], LOG[k][1]))
