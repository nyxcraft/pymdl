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
RING = collections.deque(maxlen=25)
_ap = _ev.apply_evaluated
def ap(interp, fn, args, **k):
    try:
        nm = getattr(fn, "name", None) or getattr(fn, "type_name", "?")
    except Exception:
        nm = "?"
    def safe(a):
        try:
            t = getattr(a, "type_name", "")
            if t in ("NODE", "SYMTAB", "DATUM", "TEMP", "AC"):
                return "#%s<opaque>" % t
            return pymdl.unparse(a)[:40]
        except Exception:
            return "<unprintable>"
    RING.append((nm, "; ".join(safe(a) for a in args[:5])))
    return _ap(interp, fn, args, **k)
_ev.apply_evaluated = ap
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
    ap(ip, comp, [atom])
    print("ONE: OK?!")
except Exception as e:
    print("ONE:", str(e)[:100])
finally:
    signal.alarm(0)
print("last applies (innermost last):")
for nm, a in RING:
    print("  %-14s %s" % (nm, a[:110]))
