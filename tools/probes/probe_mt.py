import sys, os, io, signal
sys.path.insert(0, os.path.expanduser("~/pymdl/src"))
sys.path.insert(0, os.path.expanduser("~/pymdl/tools"))
import era_compiler as EC, pymdl
from pymdl import eval as _ev, pdp10
from pymdl.reader import Reader
EC.stage("/tmp/pymdl-era-compiler")
ip, ev = EC.load("/tmp/pymdl-era-compiler")
# instrument: report MAKTU2's view before it unmarshals
import pymdl.pdp10 as P
orig_unmarshal = P._unmarshal
seen = []
def traced(mach, tw, vw):
    try:
        return orig_unmarshal(mach, tw, vw)
    except Exception:
        if len(seen) < 3:
            tp = mach.ac[P.AC_TP] & P.W18
            p = mach.ac[P.AC_P] & P.W18
            seen.append(1)
            print("  unmarshal fail tw=%012o vw=%012o" % (tw, vw))
            print("    TP=%o  P=%o  -1(P)=%012o" % (tp, p, mach.rd((p-1) & P.W18)))
            print("    TP window:", " ".join("%012o" % mach.rd((tp-k) & P.W18)
                                             for k in range(7, -1, -1)))
        raise
P._unmarshal = traced
src = '<DEFINE FF (A "TUPLE" T) #DECL ((VALUE) FIX) <LENGTH .T>>'
a = _ev.evaluate(ip, Reader(src, ip).read())
fn = _ev.evaluate(ip, Reader(',COMPILE', ip).read())
ip.out = io.StringIO()
try:
    signal.alarm(120); _ev.apply_evaluated(ip, fn, [a])
except Exception as e:
    print("ERR:", type(e).__name__, str(e)[:70])
finally:
    signal.alarm(0)
