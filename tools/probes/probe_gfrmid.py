import sys, os, io, signal
sys.path.insert(0, os.path.expanduser("~/pymdl/src"))
sys.path.insert(0, os.path.expanduser("~/pymdl/tools"))
import era_compiler as EC, pymdl
from pymdl import eval as _ev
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

comp = None
for onm, ob in list(ip.oblists.items()):
    x = ob.table.get("COMPILE")
    if x is not None and ip.gassigned(x.name, x.oblist):
        comp = ip.gval(x.name, x.oblist)
name, src2, call, want = EC.SAMPLES[0]
atom = _ev.evaluate(ip, Reader(src2, ip).read())
ip.out = io.StringIO()
try:
    signal.alarm(900)
    _ev.apply_evaluated(ip, comp, [atom])
    print("ONE: OK?!")
except Exception as e:
    print("ONE:", str(e)[:100])
finally:
    signal.alarm(0)
gf = [x for x in LOG if x[1] == "GFRMID"]
print("GFRMID events:", gf[:10])
print("last 25 events:", LOG[-25:])
print("total events:", len(LOG))
