import sys, os, io, signal
sys.path.insert(0, os.path.expanduser("~/pymdl/src"))
sys.path.insert(0, os.path.expanduser("~/pymdl/tools"))
import era_compiler as EC, pymdl
from pymdl import eval as _ev
import pymdl.pdp10 as P
from pymdl.reader import Reader
from pymdl.pdp10 import _symbol_addresses
EC.stage("/tmp/pymdl-era-fbin")
EC.stage_fbins("/tmp/pymdl-era-fbin")
ip, ev = EC.load("/tmp/pymdl-era-fbin")
ip._deep_newtypes = True
ip._pdp10_budget = 20_000_000
rev = {v: k for k, v in _symbol_addresses(ip).items()}
prof = {}
count = [0]
orig_step = P.Machine.step
def step(self):
    count[0] += 1
    if count[0] % 64 == 0:                    # sample every 64th
        pc = self.pc & P.W18
        prof[pc] = prof.get(pc, 0) + 1
    return orig_step(self)
P.Machine.step = step
comp = None
for onm, ob in list(ip.oblists.items()):
    x = ob.table.get("COMPILE")
    if x is not None and ip.gassigned(x.name, x.oblist):
        comp = ip.gval(x.name, x.oblist)
atom = _ev.evaluate(ip, Reader(EC.SAMPLES[1][1], ip).read())   # IDFIX
ip.out = io.StringIO()
try:
    signal.alarm(900); _ev.apply_evaluated(ip, comp, [atom])
    print("-> completed?!")
except Exception as e:
    print("stopped:", str(e)[:50])
finally:
    signal.alarm(0)
print("steps: %dM   distinct sampled PCs: %d" % (count[0] // 1_000_000, len(prof)))
top = sorted(prof.items(), key=lambda kv: -kv[1])[:14]
tot = sum(prof.values())
for pc, c in top:
    print("  %06o  %5.1f%%  %s" % (pc, 100.0 * c / tot, rev.get(pc, "")))
