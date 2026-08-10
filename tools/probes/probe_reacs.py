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
for nm in ("REACS", "GFRMID", "ACS", "RET-TMP-AC"):
    print("%-10s %s" % (nm, EC.assigned(ip, nm)))
print("ambient ,REACS:", ev("<TYPE ,REACS>")[:60])
# log every era-error with its args
errs = []
import pymdl.env as env
_orig = env.Unbound.__init__
def init(self, *a, **k):
    _orig(self, *a, **k)
    errs.append(str(a[:1]))
env.Unbound.__init__ = init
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
print("Unbound errors raised, in order:", errs[:12])
