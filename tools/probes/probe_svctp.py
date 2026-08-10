"""Audit every bridged service's net TP effect near the failure."""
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

LOG = collections.deque(maxlen=80)
_run = P.Machine.run
def run(self):
    services = self.services
    wrapped = {}
    for addr, fn in list(services.items()):
        def mk(a, f):
            def g(mach):
                t0 = mach.ac[0o13] & P.W18
                p0 = mach.pc
                f(mach)
                LOG.append((a, p0, t0, mach.ac[0o13] & P.W18))
            return g
        wrapped[addr] = mk(addr, fn)
    self.services = wrapped
    return _run(self)
P.Machine.run = run

_um = P._unmarshal
def um(m, tw, vw):
    try:
        return _um(m, tw, vw)
    except Exception:
        if "8174" in "%s" % ((tw >> 18) & 0o17777,) or True:
            pass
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
print("last %d service calls (addr, pc, tp_in, tp_out, net):" % len(LOG))
for a, p0, t0, t1 in list(LOG):
    print("  svc %06o at pc %06o  tp %o -> %o  net %+d" %
          (a, p0, t0, t1, t1 - t0))
signal.alarm(0)
