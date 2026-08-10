import sys, os, io, signal, time
sys.path.insert(0, os.path.expanduser("~/pymdl/src"))
sys.path.insert(0, os.path.expanduser("~/pymdl/tools"))
import era_compiler as EC, pymdl
from pymdl import eval as _ev
from pymdl.reader import Reader
EC.stage("/tmp/pymdl-era-fbin")
n = EC.stage_fbins("/tmp/pymdl-era-fbin")
print("wrapped fbins:", n)
ip, ev = EC.load("/tmp/pymdl-era-fbin")
ip._deep_newtypes = True
ip._pdp10_budget = 100_000_000
for q in ("ALLACS", "LVARTBL", "ANALYZERS", "GENERATORS"):
    print("  %-11s %s" % (q, EC.assigned(ip, q)))
comp = None
for onm, ob in list(ip.oblists.items()):
    x = ob.table.get("COMPILE")
    if x is not None and ip.gassigned(x.name, x.oblist):
        comp = ip.gval(x.name, x.oblist)
for name, src2, call, want in EC.SAMPLES[:1]:
    atom = _ev.evaluate(ip, Reader(src2, ip).read())
    ip.out = io.StringIO()
    t0 = time.time()
    try:
        signal.alarm(1200)
        _ev.apply_evaluated(ip, comp, [atom])
        st = getattr(ip.gval(atom.name, atom.oblist), "type_name", "?")
    except Exception as e:
        st = "ERR %s" % str(e)[:60]
    finally:
        signal.alarm(0)
    print("  %-7s -> %-50s %.0fs" % (name, st, time.time() - t0))
