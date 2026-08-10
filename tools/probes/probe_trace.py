"""Trace ONE's death at PC=20046: ring buffer of the last PCs + AC dump."""
import sys, os, io, signal, time, collections
sys.path.insert(0, os.path.expanduser("~/pymdl/src"))
sys.path.insert(0, os.path.expanduser("~/pymdl/tools"))
import era_compiler as EC, pymdl
from pymdl import eval as _ev
from pymdl import pdp10 as P
from pymdl.reader import Reader

RING = collections.deque(maxlen=80)
_orig_step = P.Machine.step
def step(self):
    RING.append((self.pc, self.rd(self.pc)))
    _orig_step(self)
P.Machine.step = step
_orig_run = P.Machine.run
LAST = {}
def run(self):
    LAST["m"] = self
    return _orig_run(self)
P.Machine.run = run

CALLS = []
_orig_ex = P.execute_rsubr
def ex(interp, rsubr, args, code=None, entry=0, m_base=None):
    c = code if code is not None else rsubr.items[0]
    CALLS.append((getattr(rsubr, "name", "?"), len(c.items), entry, m_base))
    return _orig_ex(interp, rsubr, args, code=code, entry=entry, m_base=m_base)
P.execute_rsubr = ex

EC.stage("/tmp/pymdl-era-fbin")
EC.stage_fbins("/tmp/pymdl-era-fbin")
ip, ev = EC.load("/tmp/pymdl-era-fbin")
ip._deep_newtypes = True
ip._pdp10_budget = 100_000_000
comp = None
for onm, ob in list(ip.oblists.items()):
    x = ob.table.get("COMPILE")
    if x is not None and ip.gassigned(x.name, x.oblist):
        comp = ip.gval(x.name, x.oblist)
name, src2, call, want = EC.SAMPLES[0]        # ONE
atom = _ev.evaluate(ip, Reader(src2, ip).read())
ip.out = io.StringIO()
try:
    signal.alarm(1500)
    _ev.apply_evaluated(ip, comp, [atom])
    print("OK?!")
except Exception as e:
    print("ERR:", str(e)[:100])
finally:
    signal.alarm(0)

print("=== last 6 execute_rsubr calls (name, codelen, entry, m_base) ===")
for rec in CALLS[-6:]:
    print("  %s len=%o entry=%o m_base=%s" % (rec[0], rec[1], rec[2],
                                              oct(rec[3]) if rec[3] else rec[3]))
m = LAST.get("m")
if m is not None:
    print("=== words around 20046 ===")
    for a in range(0o20040, 0o20054):
        print("  %06o: %012o" % (a, m.rd(a) & P.W36))
print("=== last %d PCs before stop ===" % len(RING))
for pc, w in RING:
    print("  %06o  %012o" % (pc, w))
if m is not None:
    print("=== ACs ===")
    for k in range(16):
        print("  %02o: %012o" % (k, m.ac[k] & P.W36))
    print("TB frame area:")
    tb = m.ac[P.AC_TB] & P.W18
    for off in range(-7, 0):
        print("  TB%+d: %012o" % (off, m.rd(tb + off) & P.W36))
